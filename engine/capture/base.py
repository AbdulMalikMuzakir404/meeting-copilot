"""What a platform capture provides. Implementations: capture/mac.py (Windows planned: capture/windows.py).

A capture is created with three callbacks and starts immediately:
  on_audio(chunk: float32 ndarray, 16 kHz mono)   system audio = the other meeting participants
  on_key(code: int, down: bool | None)            a watched hold key; None = another key typed while holding
  on_error(kind: str, message: str)               e.g. missing permission
"""
from typing import Protocol


class Capture(Protocol):
    def stop(self) -> None: ...
