"""Engine facade: wires settings, knowledge, AI provider, speech and the live session together.
The server layer only talks to this class; nothing here knows about JSON or stdout."""
import contextlib
import os
import tempfile
import threading
from dataclasses import asdict
from pathlib import Path

import numpy as np

from . import events as ev
from .ai import make_provider, prompts
from .ai.providers import claude_code
from . import logs
from .config import Settings, data_dir
from .errors import classify
from .knowledge import StudyCache, estimate_tokens, knowledge_files
from .capture import make_microphone
from .meeting import list_meetings, speaking_stats, unfinished_meetings
from .meeting.coach import stats_markdown
from .session import Assistant, LiveInput, MeetingRecorder, Sessions
from .session.meeting import retranscribe
from .skills import load_skills
from .speech import STT, read_wav


# Above this the study request cannot fit in the AI's context window (it is also sent with every question).
MAX_KNOWLEDGE_TOKENS = 600_000


def split_title(raw):
    """The summary starts with `TITLE: ...` (possibly after a stray line). -> (title, body)."""
    lines = raw.strip().splitlines()
    for i, line in enumerate(lines[:5]):
        clean = line.strip().strip("*#_ ")
        if clean.upper().startswith("TITLE:"):
            return clean[6:].strip(" *#_") or "Meeting", "\n".join(lines[i + 1:]).strip()
    return "Meeting", raw.strip()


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
        # tests feed audio files instead of real devices (see meeting_test_feed)
        testing = os.environ.get("MEETING_COPILOT_TEST") == "1"
        self.meeting = MeetingRecorder(emit, self.assistant.transcribe,
                                       (lambda on_audio, on_error: None) if testing else make_microphone,
                                       realtime=not testing)
        self.live.also_audio = self.meeting.feed_others
        self.assistant.on_answered = self._answered_during_meeting
        # the app's own smoke test must not leave its questions in the user's session list
        self._tmp = tempfile.TemporaryDirectory() if os.environ.get("MEETING_COPILOT_TEST_FOLDER") == "1" else None
        self.sessions = Sessions(self._tmp.name if self._tmp else data_dir() / "sessions", emit)
        self.assistant.conversation.on_record = self.sessions.record
        self.assistant.on_idle = self._idle
        self.recovered = False
        self._system_lock = threading.Lock()  # the system prompt is rebuilt from the worker and the summary thread
        self._finishing, self._finishing_lock = 0, threading.Lock()  # meetings being summarized right now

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
        self.assistant.tone = s.tone
        self.assistant.advise = s.advisor == "all"
        try:
            self.assistant.provider = make_provider(s.provider, self.keys.get(s.provider), s.model, s.effort,
                                                    s.claude_path)
        except Exception as e:  # e.g. Claude Code not installed: every ask/test now reports this, not the old AI
            self.assistant.provider = UnavailableProvider(e)
            raise
        self._build_system()
        self.emit(ev.CONFIGURED, settings=asdict(s))

    def meeting_skill(self, name):
        return next((k.body for k in self.skills if k.name == name), "")

    def answer_skills(self):
        return [k for k in self.skills if k.use == "answer"]

    def _build_system(self):
        s = self.settings
        with self._system_lock:
            if self.study is not None:
                system = prompts.system_prompt(self.study.notes, self.study.material, s.answer_language,
                                               s.context_mode, s.effort, self.answer_skills(), s.tone)
            elif self.assistant.system is not None:  # general mode (no knowledge): keep it in the current language
                system = prompts.general_prompt(s.answer_language, s.effort, self.answer_skills(), s.tone)
            else:
                return
            if s.meeting_memory:
                past = prompts.past_meetings_block(self.past_meetings())
                if past:
                    system += "\n\n" + past
            self.assistant.system = system  # one assignment: answers never see a half-built prompt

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
        self.recover_meetings()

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
                                                           self.answer_skills(), self.settings.tone)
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

    # -- meetings ---------------------------------------------------------------------
    PAST_MEETINGS_CHARS = 80_000  # about 20k tokens of recent summaries

    def past_meetings(self):
        out, used = [], 0
        for m in list_meetings(self.settings.meetings_folder):
            if m["status"] != "saved" or not m["summary"]:
                continue
            body = Path(m["summary"]).read_text(encoding="utf-8", errors="replace")
            if used + len(body) > self.PAST_MEETINGS_CHARS:
                break
            out.append((m["title"], (m["started"] or "")[:10], body))
            used += len(body)
        return out

    def meeting_start(self, folder=None):
        if folder and "1" not in (os.environ.get("MEETING_COPILOT_TEST"), os.environ.get("MEETING_COPILOT_TEST_FOLDER")):
            folder = None  # the folder comes from Settings; a custom one is for tests only
        if self.live.capture is None and os.environ.get("MEETING_COPILOT_TEST") != "1":
            raise RuntimeError("Meeting audio is not being captured yet: wait until Ready (and allow Screen & System "
                               "Audio Recording).")
        s = self.settings
        lang = "id" if s.answer_language == "id" or (s.answer_language in ("", "same") and s.meeting_language == "id") \
            else "en"
        started = self.meeting.start(folder or s.meetings_folder, lang, s.save_audio, s.live_transcript,
                                     {"follow_up": s.follow_up, "speaking_coach": s.speaking_coach})
        self.new_session(meeting=True, cancel=False)  # each recorded meeting gets its own conversation
        return started

    # -- sessions: one conversation scope per meeting ----------------------------------------------------
    def new_session(self, meeting=False, cancel=True):
        """Follow-ups never reach into another meeting. cancel=True (the user's choice) also stops an answer;
        a recording that starts lets a running answer finish, and that answer opens the meeting's session."""
        if cancel:
            self.stop_answers()
        self.assistant.conversation.reset(cancel=cancel, then=lambda: self.sessions.new(meeting))

    def resume_session(self, sid):
        """Continue a saved session: its last answers become the follow-up memory again."""
        self.stop_answers()
        self.assistant.conversation.reset(then=lambda: [(x["q"], x["a"]) for x in self.sessions.resume(sid)][-4:])

    def delete_session(self, sid):
        if sid != self.sessions.active["id"]:
            self.sessions.delete(sid)
            return
        self.stop_answers()  # deleted together with starting the next one: a late answer cannot bring it back

        def replace():
            self.sessions.delete(sid)
            self.sessions.new()
        self.assistant.conversation.reset(then=replace)

    def _idle(self):
        if self.meeting.session is None:  # a long recording stays one session, however quiet
            self.new_session(cancel=False)

    def meeting_stop(self):
        """Stop recording now. Finishing the transcript and summarizing run on their own thread (a minute or so),
        so the app stays responsive and a new meeting can start meanwhile."""
        session = self.meeting.detach()
        if session is None:
            self.emit(ev.MEETING, state="idle")  # nothing was recording (e.g. after an engine restart)
            return None
        with self._finishing_lock:  # counted before the thread starts: a status request right now says so
            self._finishing += 1
        self.emit(ev.MEETING, state="finalizing", path=str(session.store.folder))

        def finish():
            self._finish_safely(session.store, stop=session)
        threading.Thread(target=finish, daemon=True).start()
        return session.store

    def meeting_status(self):
        self.emit(ev.MEETING, **self.meeting.status(self._finishing))

    def _finish_safely(self, store, recovered=False, stop=None):
        """stop: the recording session to complete first (after Stop). The finishing count drops just before
        the final saved/error event, so a status request can never report "finalizing" after it."""
        settled = []

        def settle():
            if stop is not None and not settled:
                settled.append(1)
                with self._finishing_lock:
                    self._finishing -= 1
        try:
            if stop is not None:
                stop.stop()
                store.write_meta(transcript_complete=True)  # a later failure won't re-transcribe
            self.finish_meeting(store, recovered, before_saved=settle)
        except Exception as e:
            logs.log.exception("finishing meeting failed")
            settle()
            self.emit(ev.MEETING, state="error", path=str(store.folder), message=str(e), code=classify(e),
                      recovered=recovered)
        finally:
            settle()

    def finish_meeting(self, store, recovered=False, before_saved=None):
        s = self.settings
        meta = store.meta()
        on = lambda key: meta.get(key, getattr(s, key))  # the switches as they were when recording started
        if recovered and not meta.get("transcript_complete") and not meta.get("retranscribe_gave_up"):
            if retranscribe(store, self.assistant.transcribe):  # cut off mid-meeting: rebuild from the raw audio
                store.write_meta(transcript_complete=True)
        store.rewrite_transcript()
        lines = store.lines()
        transcript = store.transcript_text()
        advise = s.advisor in ("study", "all")
        if lines:
            text = prompts.meeting_material(transcript, store.qa())
            if len(text) > 600_000:  # very long meeting: summarize parts, then the parts
                parts = [text[i:i + 400_000] for i in range(0, len(text), 400_000)]
                text = "\n\n".join(self.assistant.provider.ask(
                    prompts.summary_prompt(self.meeting_skill("meeting-summary"), s.answer_language), p,
                    max_tokens=6000)[0] for p in parts)
            raw, usage = self.assistant.provider.ask(
                prompts.summary_prompt(self.meeting_skill("meeting-summary"), s.answer_language), text,
                max_tokens=16000, advise=advise)
            self.assistant.usage.add(usage)
            title, body = split_title(raw)
            if (usage.extra or {}).get("truncated"):
                body += "\n\n_(This summary was cut off because the meeting was very long; see the transcript.)_"
        else:
            title, body = "Meeting (no speech)", "_No speech was recorded._"
        stats = speaking_stats([(x["speaker"], x["start"], x.get("end", x["start"]), x["text"]) for x in lines]) \
            if on("speaking_coach") else {}
        lang = meta.get("lang", "en")
        summary_md = (f"---\ntitle: \"{title}\"\ndate: {meta['started'][:10]}\nstarted: {meta['started']}\n"
                      f"tags: [meeting]\n---\n\n# {title}\n\n{body}\n")
        if stats:
            summary_md += "\n" + stats_markdown(stats, lang)
        summary_md += "\n---\n[Transcript](transcript.md)" + (" · [Audio](audio.m4a)" if on("save_audio") else "") + "\n"
        follow_up = None
        if on("follow_up") and lines:
            follow_up, _ = self.assistant.provider.ask(
                prompts.follow_up_prompt(self.meeting_skill("follow-up"), s.answer_language), summary_md,
                max_tokens=3000)
        if on("save_audio"):
            from imageio_ffmpeg import get_ffmpeg_exe
            store.encode_audio(get_ffmpeg_exe())
        else:
            store.discard_audio()
        folder = store.finish(title, summary_md, follow_up, stats)
        self._build_system()  # past meetings now include this one
        before_saved and before_saved()
        self.emit(ev.MEETING, state="saved", path=str(folder), title=title, stats=stats, recovered=recovered,
                  summary=str(folder / "summary.md"))
        self.emit(ev.MEETINGS, meetings=list_meetings(s.meetings_folder))
        return folder

    def recover_meetings(self):
        """Meetings left unfinished by a quit or crash are summarized now (once per engine start)."""
        if self.recovered:
            return
        self.recovered = True
        for store in unfinished_meetings(self.settings.meetings_folder):  # one app instance only (Rust)
            threading.Thread(target=self._finish_safely, args=(store, True), daemon=True).start()

    def meetings(self):
        return list_meetings(self.settings.meetings_folder)

    def meeting_test_feed(self, feeds):
        """Tests: play WAV files {"me"|"others": path} into the recorder as if they came from the devices."""
        audio = {who: read_wav(path) for who, path in feeds.items()}
        n = max(len(a) for a in audio.values())
        for i in range(0, n + 16000, 1600):  # 0.1 s steps, plus a second of silence at the end
            for who, a in audio.items():
                chunk = a[i:i + 1600]
                chunk = chunk if len(chunk) == 1600 else np.zeros(1600, np.float32)
                (self.meeting.feed_me if who == "me" else self.meeting.feed_others)(chunk)

    def _answered_during_meeting(self, question, answer):
        store = self.meeting.store
        if store is not None:
            store.append_qa(question, answer)

    def warm_up_stt(self):
        self.emit(ev.STATUS, state=ev.LOADING, text="Loading speech model…")
        self.assistant.stt.warm_up()

    def start_capture(self):
        session = self.meeting.session
        if session:  # restarting the capture mid-meeting leaves a short gap in the others' audio
            session.mark_gap("others")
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
        # quitting mid-meeting: stop at once; the folder stays "recording" and the next launch transcribes the
        # raw audio again and summarizes it (Rust gives the engine well under a second to exit)
        self.meeting.abandon()
        self.live.stop()
