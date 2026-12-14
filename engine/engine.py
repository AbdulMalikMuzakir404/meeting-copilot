"""Engine facade: wires settings, knowledge, AI provider, speech and the live session together.
The server layer only talks to this class; nothing here knows about JSON or stdout."""
from dataclasses import asdict

from . import events as ev
from .ai import make_provider, prompts
from .ai.providers import claude_code
from . import logs
from .config import Settings, data_dir
from .errors import classify
from .knowledge import StudyCache, estimate_tokens, knowledge_files
from .session import Assistant, LiveInput
from .speech import STT, read_wav


class Engine:
    def __init__(self, emit, submit=lambda fn: fn()):
        """submit(fn) runs fn on the worker thread (inline by default, e.g. in tests)."""
        self.emit, self.submit = emit, submit
        self.settings, self.keys = Settings(), {}
        self.study = None
        self.assistant = Assistant(emit)
        self.live = LiveInput(emit, on_spoken=lambda audio, image: submit(lambda: self.assistant.answer_audio(audio, image)),
                              can_listen=lambda: self.assistant.system is not None, cancel=self.cancel)

    # -- setup ------------------------------------------------------------------
    def configure(self, settings=None, keys=None):
        if settings is not None:
            self.settings = Settings.from_dict(settings)
        if keys is not None:
            self.keys = {k: v for k, v in keys.items() if v}
        s = self.settings
        self.assistant.provider = make_provider(s.provider, self.keys.get(s.provider), s.model, s.effort, s.claude_path)
        self.assistant.stt = STT(s.stt_backend, s.meeting_language, self.keys.get("openai"))
        self._build_system()
        self.emit(ev.CONFIGURED, settings=asdict(s))

    def _build_system(self):
        if self.study is not None:
            s = self.settings
            self.assistant.system = prompts.system_prompt(self.study.notes, self.study.material,
                                                          s.answer_language, s.context_mode)

    def learn(self, relearn=False):
        """Study the knowledge once (cached by content), then build the system prompt from the notes."""
        files, missing = knowledge_files(self.settings.knowledge)
        for m in missing:
            self.emit(ev.WARNING, message=f"Knowledge not found or unsupported: {m}")
        if not files:
            raise RuntimeError("No knowledge files. Add files or folders in Settings → Knowledge.")

        def learn_with_ai(material):
            notes, usage = self.assistant.provider.ask(prompts.LEARN_PROMPT, material, max_tokens=32000)
            self.assistant.usage.add(usage)
            return notes

        def announce(n, tokens):
            self.emit(ev.STATUS, state=ev.LEARNING, text=f"Studying {n} files (~{tokens:,} tokens)…")

        cache = StudyCache(data_dir() / "cache")
        self.study = cache.load_or_learn(files, learn_with_ai, announce, relearn)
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
    def ask_typed(self, text, paths=()):
        return self.assistant.ask_typed(text, paths, self.live.take_image())

    def answer_audio(self, audio, image=None):
        return self.assistant.answer_audio(audio, image)

    def answer_wav(self, path, png=None):
        return self.answer_audio(read_wav(path), png and (png, "image/png"))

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
