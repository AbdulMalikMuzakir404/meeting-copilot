"""Speech-to-text backends. Each is a function (audio, language, glossary, model) -> text."""
import io
import platform
import sys
import wave

import numpy as np

from ..config import SAMPLE_RATE

APPLE_SILICON = sys.platform == "darwin" and platform.machine() == "arm64"
_faster_models = {}


def mlx(audio, language, glossary, model=None):
    import mlx_whisper
    r = mlx_whisper.transcribe(audio, path_or_hf_repo=model or "mlx-community/whisper-large-v3-turbo",
                               language=language, initial_prompt=glossary or None, condition_on_previous_text=False)
    return [s["text"] for s in r["segments"] if s.get("no_speech_prob", 0) < 0.6]


def faster(audio, language, glossary, model=None):
    from faster_whisper import WhisperModel
    name = model or "large-v3-turbo"
    if name not in _faster_models:
        _faster_models[name] = WhisperModel(name, device="auto", compute_type="auto")
    segments, _ = _faster_models[name].transcribe(audio, language=language, initial_prompt=glossary or None,
                                                  vad_filter=True, condition_on_previous_text=False)
    return [s.text for s in segments if s.no_speech_prob < 0.6]


def openai_api(audio, language, glossary, model=None, api_key=None):
    import openai
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(SAMPLE_RATE)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
    kw = dict(model=model or "gpt-4o-transcribe", file=("question.wav", buf.getvalue()))
    if language:
        kw["language"] = language
    if glossary:
        kw["prompt"] = glossary
    return [openai.OpenAI(api_key=api_key or None).audio.transcriptions.create(**kw).text]


def local():
    """The best on-device backend for this machine."""
    return mlx if APPLE_SILICON else faster
