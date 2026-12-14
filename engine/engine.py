"""Engine facade: wires settings, knowledge, AI provider, speech and the live session together.
The server layer only talks to this class; nothing here knows about JSON or stdout."""
import contextlib
import threading
from dataclasses import asdict
from pathlib import Path

from . import events as ev
from .ai import make_provider, prompts
from .ai.providers import claude_code
from . import logs
from .config import Settings, data_dir
from .errors import classify
from .knowledge import StudyCache, estimate_tokens, knowledge_files
from .session import Assistant, LiveInput
from .skills import load_skills
from .speech import STT, read_wav


# Above this the study request cannot fit in the AI's context window (it is also sent with every question).
MAX_KNOWLEDGE_TOKENS = 600_000


class UnavailableProvider:
    """Stands in when the chosen AI cannot be set up, so questions and the connection test report why."""
    def __init__(self, error):
        self.error = error

    def ask(self, *args, **kwargs):
        raise self.error


class Engine:
    def __init__(self, emit, submit=lambda fn: fn()):
        """submit(fn) runs fn on the worker thread (inline by default, e.g. in tests)."""
        self.emit, self.submit = emit, submit
        self.pending, self._pending_lock = 0, threading.Lock()
        self.learning = False
        self.settings, self.keys = Settings(), {}
        self.skills = load_skills()
        self.study = None
        self.assistant = Assistant(emit)
        self.live = LiveInput(emit, on_spoken=self._submit_spoken,
                              can_listen=lambda: self.assistant.system is not None and not self.learning,
                              cancel=self.cancel,
                              is_answering=self.assistant.is_answering)
        self.assistant.status_muted = lambda: self.live.recorder.recording

    def _submit_spoken(self, audio, image):
        ticket = self.assistant.conversation.ticket()
        self.submit_question(lambda: self.assistant.answer_audio(audio, image, ticket))

    def submit_question(self, fn):
        """Queue a question; `pending` counts questions waiting, transcribing or answering."""
        with self._pending_lock:
            self.pending += 1

        def job():
            try:
                return fn()
            finally:
                with self._pending_lock:
                    self.pending -= 1
        self.submit(job)

    def stop_answers(self):
        """The user stopped (Esc): cancel, and say Ready if a question was in progress (it ends silently)."""
        self.cancel()
        if self.pending and not self.learning and not self.live.recorder.recording and self.assistant.system is not None:
            self.emit(ev.STATUS, state=ev.READY, text="Stopped")

    # -- setup ------------------------------------------------------------------
    def configure(self, settings=None, keys=None):
        if settings is not None:
            self.settings = Settings.from_dict(settings)
        if keys is not None:
            self.keys = {k: v for k, v in keys.items() if v}
        s = self.settings
        self.assistant.stt = STT(s.stt_backend, s.meeting_language, self.keys.get("openai"))
        self.skills = load_skills(s.skills_dir, s.disabled_skills, on_error=lambda path, e: self.emit(
            ev.WARNING, code="skill", message=f"Skill skipped ({Path(path).parent.name}): {e}"))
        self.assistant.user_skills = [k for k in self.skills if k.use == "user"]
        everything = load_skills(s.skills_dir)  # including switched-off ones, for the Settings list
        self.emit(ev.SKILLS, folder=s.skills_dir, skills=[
            {"name": k.name, "description": k.description, "builtin": k.builtin, "use": k.use,
             "enabled": k.name not in s.disabled_skills} for k in everything])
        self.assistant.same_language = s.answer_language in ("", "same")
        self.assistant.advise = s.advisor == "all"
        try:
            self.assistant.provider = make_provider(s.provider, self.keys.get(s.provider), s.model, s.effort,
                                                    s.claude_path)
        except Exception as e:  # e.g. Claude Code not installed: every ask/test now reports this, not the old AI
            self.assistant.provider = UnavailableProvider(e)
            raise
        self._build_system()
        self.emit(ev.CONFIGURED, settings=asdict(s))

    def answer_skills(self):
        return [k for k in self.skills if k.use == "answer"]

    def _build_system(self):
        s = self.settings
        if self.study is not None:
            self.assistant.system = prompts.system_prompt(self.study.notes, self.study.material, s.answer_language,
                                                          s.context_mode, s.effort, self.answer_skills())
        elif self.assistant.system is not None:  # general mode (no knowledge): keep it in the current language
            self.assistant.system = prompts.general_prompt(s.answer_language, s.effort, self.answer_skills())

    def learn(self, relearn=False):
        """Study the knowledge once (cached by content), then build the system prompt from the notes."""
        with self._getting_ready():
            self._learn(relearn)

    def get_ready(self, relearn=False, capture=True):
        """The whole "learn" command: study, load the speech model, start listening. `learning` stays on throughout,
        so Esc and hold-to-talk know the engine is not ready yet (the model download can take minutes)."""
        with self._getting_ready():
            self.learn(relearn)
            self.warm_up_stt()
            if capture:
                self.start_capture()

    @contextlib.contextmanager
    def _getting_ready(self):
        was, self.learning = self.learning, True
        try:
            yield
        finally:
            self.learning = was

    def _learn(self, relearn):
        files, missing = knowledge_files(self.settings.knowledge)
        if files:  # say so before reading the files (big PDFs take a while), so the Study button locks at once
            self.emit(ev.STATUS, state=ev.LEARNING, text=f"Reading {len(files)} files…")
        for m in missing:
            self.emit(ev.WARNING, code="knowledge_file", message=f"Knowledge not found or unsupported: {m}")
        if not files:  # no documents: forget any earlier knowledge and answer from general knowledge
            self.study = None
            self.assistant.glossary = ""
            self.assistant.system = prompts.general_prompt(self.settings.answer_language, self.settings.effort,
                                                           self.answer_skills())
            self.emit(ev.WARNING, code="no_knowledge",
                      message="No knowledge yet: answers come from general knowledge. Add documents in Settings → Knowledge.")
            self.emit(ev.KNOWLEDGE, files=[], tokens=0)
            return

        def learn_with_ai(material):
            notes, usage = self.assistant.provider.ask(prompts.LEARN_PROMPT, material, max_tokens=32000,
                                                       advise=self.settings.advisor in ("study", "all"))
            self.assistant.usage.add(usage)
            return notes

        def announce(n, tokens):
            if tokens > MAX_KNOWLEDGE_TOKENS:
                raise RuntimeError(f"Your knowledge is too large (~{tokens:,} tokens, the limit is "
                                   f"~{MAX_KNOWLEDGE_TOKENS:,}). Remove some files or folders in Settings → Knowledge.")
            self.emit(ev.STATUS, state=ev.LEARNING, text=f"Studying {n} files (~{tokens:,} tokens)…")

        cache = StudyCache(data_dir() / "cache")
        self.study = cache.load_or_learn(files, learn_with_ai, announce, relearn, on_skip=lambda f, e: self.emit(
            ev.WARNING, code="knowledge_file", message=f"Skipped {f.name}: it could not be read ({type(e).__name__})."))
        if self.study.learned_now:
            self.emit(ev.LEARNED, cache_dir=str(cache.root))
        else:
            self.emit(ev.STATUS, state=ev.LOADING, text="Using cached study notes")
        self.assistant.glossary = self.study.glossary
        self._build_system()
        self.emit(ev.KNOWLEDGE, files=[str(f) for f in files], tokens=estimate_tokens(self.assistant.system))

    def warm_up_stt(self):
        self.emit(ev.STATUS, state=ev.LOADING, text="Loading speech model…")
        self.assistant.stt.warm_up()

    def start_capture(self):
        self.live.start(self.settings.hold_key, self.settings.shot_key)

    # -- questions ----------------------------------------------------------------
    def ask_typed(self, text, paths=(), ticket=None):
        return self.assistant.ask_typed(text, paths, self.live.take_image, ticket)

    def answer_audio(self, audio, image=None, ticket=None):
        return self.assistant.answer_audio(audio, image, ticket)

    def answer_wav(self, path, png=None, ticket=None):
        return self.answer_audio(read_wav(path), png and (png, "image/png"), ticket)

    # -- Claude subscription (Claude Code CLI) -------------------------------------
    def claude_status(self):
        return claude_code.status(self.settings.claude_path)

    def claude_login(self):
        return claude_code.login(self.settings.claude_path)

    # -- support -----------------------------------------------------------------
    def test_ai(self):
        """A tiny round-trip to the configured AI: is the key/login valid and the model reachable?"""
        try:
            text, _ = self.assistant.provider.ask(
                "You are a connectivity check. Reply with exactly: OK", "ping", max_tokens=16)
            return {"ok": True, "reply": text[:40]}
        except Exception as e:
            logs.log.warning("AI test failed: %s", e)
            return {"ok": False, "code": classify(e), "message": str(e)[:300]}

    def diagnostics_log(self, lines=150):
        return logs.tail(data_dir() / "logs", lines)

    def cancel(self):
        self.assistant.conversation.cancel()

    def stop(self):
        self.live.stop()
