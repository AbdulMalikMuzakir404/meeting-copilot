"""speech: turning sound into text (hold-to-talk recorder, Whisper/OpenAI transcription, WAV reading)."""
from .recorder import Recorder
from .stt import STT
from .wav import read_wav

__all__ = ["Recorder", "STT", "read_wav"]
