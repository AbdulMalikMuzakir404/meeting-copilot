"""STT facade: 'local' = Whisper on this machine; 'openai' = OpenAI transcription (sends audio to OpenAI)."""
import numpy as np

from ..config import SAMPLE_RATE
from . import backends


class STT:
    def __init__(self, backend="local", language="auto", openai_key=None, model=None):
        self.backend, self.language = backend, (None if language in (None, "", "auto") else language)
        self.openai_key, self.model = openai_key, model

    def warm_up(self):
        if self.backend == "local":
            self.transcribe(np.zeros(SAMPLE_RATE, np.float32))

    def transcribe(self, audio, glossary=""):
        """audio: float32 mono 16 kHz. Returns text ('' when nothing intelligible was said)."""
        if len(audio) < 0.4 * SAMPLE_RATE:
            return ""
        if self.backend == "openai":
            parts = backends.openai_api(audio, self.language, glossary, self.model, self.openai_key)
        else:
            parts = backends.local()(audio, self.language, glossary, self.model)
        return " ".join(p.strip() for p in parts).strip()
