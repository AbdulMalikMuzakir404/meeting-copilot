"""Answering: typed prompts, spoken questions and attachments, streamed through the AI provider."""
from .. import events as ev
from ..ai import Cancelled
from ..ai import prompts
from ..attachments import prepare
from ..knowledge import extract
from .conversation import Conversation
from .usage import UsageMeter


class Assistant:
    def __init__(self, emit, conversation=None, usage=None):
        self.emit = emit
        self.conversation = conversation or Conversation()
        self.usage = usage or UsageMeter()
        self.provider = self.stt = None
        self.system = None      # system prompt (instructions + study notes + material); None until learned
        self.glossary = ""      # helps speech recognition with names and terms

    def transcribe(self, audio):
        return self.stt.transcribe(audio, self.glossary)

    def answer_audio(self, audio, image=None):
        """A spoken question, optionally with a screenshot (bytes, media_type) attached before speaking."""
        question = self.transcribe(audio)
        if not question and not image:
            self.emit(ev.STATUS, state=ev.READY, text="No question heard")
            return None
        return self.answer(question or "Explain what is on this screen.", [image] if image else [],
                           labels=[{"name": "screenshot", "kind": "image"}] if image else [])

    def ask_typed(self, text, paths=(), image=None):
        """A typed prompt with optional files (images, videos, documents) and a pending screenshot."""
        images, extra, labels = prepare(paths, self.transcribe, extract) if paths else ([], "", [])
        if image:
            images.insert(0, image)
            labels.insert(0, {"name": "screenshot", "kind": "image"})
        return self.answer(text.strip() or "Explain the attached files.", images, extra, labels, typed=True)

    def answer(self, question, images=(), extra_text="", labels=(), typed=False):
        if self.system is None:
            raise RuntimeError("Knowledge not loaded yet.")
        conv = self.conversation
        turn = conv.next_turn()
        self.emit(ev.QUESTION, text=question, has_image=bool(images), attachments=list(labels), turn=turn)
        self.emit(ev.STATUS, state=ev.PROCESSING, text="Answering…")

        def on_delta(text):
            if not conv.is_current(turn):
                raise Cancelled()
            self.emit(ev.ANSWER_DELTA, text=text, turn=turn)

        try:
            user = prompts.user_message(question, conv.history, bool(images), extra_text, typed)
            ans, usage = self.provider.ask(self.system, user, images=list(images), on_delta=on_delta)
        except Cancelled:
            return None
        conv.record(question, ans)
        self.usage.add(usage)
        self.emit(ev.ANSWER_DONE, text=ans, turn=turn, usage=vars(usage), session=self.usage.totals)
        self.emit(ev.STATUS, state=ev.READY, text="Ready")
        return ans
