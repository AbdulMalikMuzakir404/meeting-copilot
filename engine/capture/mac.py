"""macOS capture via the native syscap helper (ScreenCaptureKit system audio + CGEventTap hotkeys)."""
import os
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def helper_path():
    """Bundled next to the frozen engine, or built in the repo (scripts/build_native.sh)."""
    cands = [Path(sys.executable).parent / "syscap", ROOT / "native/macos/bin/syscap"]
    if os.environ.get("MEETING_COPILOT_SYSCAP"):
        cands.insert(0, Path(os.environ["MEETING_COPILOT_SYSCAP"]))
    found = next((p for p in cands if p.is_file()), None)
    if not found:
        raise RuntimeError("Capture helper not found. Run scripts/build_native.sh")
    return str(found)


class MacCapture:
    def __init__(self, on_audio, on_key, on_error, hotkeys):
        self.on_audio, self.on_key, self.on_error = on_audio, on_key, on_error
        keys = ",".join(str(k) for k in hotkeys)
        self.proc = subprocess.Popen([helper_path(), "--keys", keys], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        threading.Thread(target=self._audio, daemon=True).start()
        threading.Thread(target=self._events, daemon=True).start()

    def _audio(self):
        while chunk := self.proc.stdout.read(1600 * 4):  # 0.1 s of float32 mono 16 kHz
            self.on_audio(np.frombuffer(chunk, np.float32))

    def _events(self):
        for line in self.proc.stderr:
            msg = line.decode(errors="replace").strip()
            if msg.startswith(("KEY_DOWN", "KEY_UP", "KEY_OTHER")):
                kind, code = msg.split()
                self.on_key(int(code), None if kind == "KEY_OTHER" else kind == "KEY_DOWN")
            elif "NO_HOTKEY" in msg:
                self.on_error("hotkeys", "Global keys are off: allow Input Monitoring for Meeting Copilot in System "
                                         "Settings → Privacy & Security.")
            elif "capturing" not in msg and "hotkeys active" not in msg and msg:
                self.on_error("audio", "Meeting audio cannot be captured: allow Screen & System Audio Recording for "
                                       f"Meeting Copilot, then restart the app. ({msg.removeprefix('syscap: ')})")

    def stop(self):
        if self.proc.poll() is None:
            self.proc.terminate()


class MacMicrophone:
    """The user's microphone through the same helper (`syscap --mic`), only while a meeting is recorded."""
    def __init__(self, on_audio, on_error):
        self.on_audio, self.on_error = on_audio, on_error
        self.proc = subprocess.Popen([helper_path(), "--mic"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                     stdin=subprocess.DEVNULL)
        threading.Thread(target=self._audio, daemon=True).start()
        threading.Thread(target=self._events, daemon=True).start()

    def _audio(self):
        while chunk := self.proc.stdout.read(1600 * 4):
            self.on_audio(np.frombuffer(chunk, np.float32))

    def _events(self):
        for line in self.proc.stderr:
            msg = line.decode(errors="replace").strip()
            if "restarting" in msg:
                self.on_error("gap", msg)  # the input device changed: a short gap in the audio
            elif msg and "capturing" not in msg:
                self.on_error("microphone", f"Microphone problem: {msg.removeprefix('syscap: ')}")

    def stop(self):
        if self.proc.poll() is None:
            self.proc.terminate()
