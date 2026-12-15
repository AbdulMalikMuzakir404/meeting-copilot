"""Answering: typed prompts, spoken questions and attachments, streamed through the AI provider."""
import threading

from .. import events as ev
from ..ai import Cancelled
from ..ai import prompts
from ..attachments import prepare
from ..knowledge import extract
from ..skills import match_skills
from .conversation import Conversation
from .usage import UsageMeter

IDLE_NEW_SESSION_S = 30 * 60


class Assistant:
    def __init__(self, emit, conversation=None, usage=None):
        self.emit = emit
        self.conversation = conversation or Conversation()
        self.usage = usage or UsageMeter()
        self.provider = self.stt = None
        self.system = None      # system prompt (instructions + study notes + material); None until learned
        self.glossary = ""      # helps speech recognition with names and terms
        self.user_skills = []   # the user's own skills, matched to each question
        self.same_language = True  # answer language "same as the question"
        self.tone = "normal"  # answer mode, repeated next to each question (the system prompt has the full rule)
        self.advise = False        # let the AI consult the advisor on live answers (slower)
        self.stt_lock = threading.Lock()
        self.on_answered = None    # (question, answer) -> None, e.g. logged into the meeting being recorded
        self.on_idle = None        # () -> None: starts a new session when a question comes after a long pause
        self.answering = False  # an answer is being generated (see is_answering)
        self.answer_turn = 0
        self.status_muted = lambda: False  # while the user holds the ask key, "recording" owns the status

    def transcribe(self, audio):
        with self.stt_lock:  # hold-to-talk and the meeting recorder share one speech model
            return self.stt.transcribe(audio, self.glossary)

    def answer_audio(self, audio, image=None, ticket=None):
        """A spoken question, optionally with a screenshot (bytes, media_type) attached before speaking."""
        if self._stale(ticket):
            return None
        question = self.transcribe(audio)
        if not question and not image:
            self._status(ev.READY, "No question heard")
            return None
        return self.answer(question or "Explain what is on this screen.", [image] if image else [],
                           labels=[{"name": "screenshot", "kind": "image"}] if image else [], ticket=ticket)

    def ask_typed(self, text, paths=(), image=None, ticket=None):
        """A typed prompt with optional files (images, videos, documents) and a pending screenshot.
        `image` may be a callable that hands over the pending screenshot: called only if this job will answer."""
        if self._stale(ticket):
            return None
        images, extra, labels = prepare(paths, self.transcribe, extract) if paths else ([], "", [])
        if self._stale(ticket):  # cancelled while the attachments were prepared
            return None
        if callable(image):
            image = image()
        if image:
            images.insert(0, image)
            labels.insert(0, {"name": "screenshot", "kind": "image"})
        return self.answer(text.strip() or "Explain the attached files.", images, extra, labels, typed=True,
                           ticket=ticket)

    def _status(self, state, text):
        if not self.status_muted():
            self.emit(ev.STATUS, state=state, text=text)

    def _stale(self, ticket):
        return ticket is not None and ticket != self.conversation.turn

    def answer(self, question, images=(), extra_text="", labels=(), typed=False, ticket=None):
        if self.system is None:
            raise RuntimeError("Knowledge not loaded yet.")
        conv = self.conversation
        if conv.idle_for() > IDLE_NEW_SESSION_S and self.on_idle:
            self.on_idle()  # the last answer was long ago: that meeting is over, start a new session
        turn = conv.begin(ticket)  # atomic: no cancel can slip between the check and the new turn
        if turn is None:  # cancelled (or replaced) while waiting / transcribing
            return None
        self.emit(ev.QUESTION, text=question, has_image=bool(images), attachments=list(labels), turn=turn)
        self._status(ev.PROCESSING, "Answering…")
        self.answering, self.answer_turn = True, turn
        try:
            return self._stream(question, images, extra_text, typed, turn)
        finally:
            self.answering = False

    def _stream(self, question, images, extra_text, typed, turn):
        conv = self.conversation

        def on_delta(text):
            if not conv.is_current(turn):
                raise Cancelled()
            self.emit(ev.ANSWER_DELTA, text=text, turn=turn)

        try:
            user = prompts.user_message(question, conv.history, bool(images), extra_text, typed,
                                        match_skills(question, self.user_skills), self.same_language,
                                        self.tone)
            ans, usage = self.provider.ask(self.system, user, images=list(images), on_delta=on_delta,
                                           advise=self.advise)
        except Cancelled:
            return None
        if not conv.record(question, ans, turn):  # cancelled after the last chunk: drop it quietly
            return None
        self.usage.add(usage)
        if self.on_answered:
            self.on_answered(question, ans)
        self.answering = False  # before READY: a key released right now must not restore "Answering…"
        self.emit(ev.ANSWER_DONE, text=ans, turn=turn, usage=vars(usage), session=self.usage.totals)
        self._status(ev.READY, "Ready")
        return ans

    def is_answering(self):
        """An answer is streaming and has not been cancelled (a cancelled one ends silently)."""
        return self.answering and self.conversation.is_current(self.answer_turn)
