"""capture: platform audio + global hotkeys. To add a platform, implement capture/base.Capture and add it here."""
import sys

from .base import Capture


def make_capture(on_audio, on_key, on_error, hotkeys):
    if sys.platform == "darwin":
        from .mac import MacCapture
        return MacCapture(on_audio, on_key, on_error, hotkeys)
    raise RuntimeError(f"Audio capture is not available on {sys.platform} yet.")


def make_microphone(on_audio, on_error):
    if sys.platform == "darwin":
        from .mac import MacMicrophone
        return MacMicrophone(on_audio, on_error)
    raise RuntimeError(f"Microphone capture is not available on {sys.platform} yet.")
