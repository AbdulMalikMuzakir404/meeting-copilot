"""Live input during a meeting: hold-to-talk on system audio, global hotkeys, and the pending screenshot."""
import time

from .. import events as ev
from ..capture import make_capture
from ..speech import Recorder


MIN_HOLD_S = 0.3  # shorter holds are taps or slips, not questions


class LiveInput:
    def __init__(self, emit, on_spoken, can_listen, cancel, is_answering=lambda: False):
        """on_spoken(audio, image) runs the question (on the worker); can_listen() -> knowledge ready;
        cancel() stops a running answer when the user starts a new question."""
        self.emit, self.on_spoken, self.can_listen, self.cancel = emit, on_spoken, can_listen, cancel
        self.is_answering = is_answering
        self.recorder = Recorder()
        self.capture, self.image = None, None
        self.hold_key, self.shot_key = 61, 54
        self.pressed_at = 0.0
        self.also_audio = None  # e.g. the meeting recorder: gets the same system audio

    def start(self, hold_key, shot_key):
        self.stop()
        self.hold_key, self.shot_key = hold_key, shot_key
        self.capture = make_capture(self._audio, self.on_key,
                                    lambda kind, m: self.emit(ev.WARNING, message=m, kind=kind,
                                                              code="permission" if kind == "hotkeys" else "capture"),
                                    (hold_key, shot_key))

    def _audio(self, chunk):
        self.recorder.feed(chunk)
        if self.also_audio:
            try:
                self.also_audio(chunk)
            except Exception:  # a recording problem must never stop hold-to-talk (it is reported by the meeting)
                pass

    def stop(self):
        if self.capture:
            self.capture.stop()
            self.capture = None

    def on_key(self, code, down):
        """down is None for an ordinary key typed while a hold key is down: typing (Option+letter), not a question."""
        if down is None:
            if self.recorder.recording:
                self.recorder.stop()
                self._back_to_previous_status("")
            return
        if code == self.hold_key:
            self.press() if down else self.release()
        elif code == self.shot_key and down:
            self.emit(ev.SCREENSHOT_REQUEST)  # the app takes the shot (it can hide or protect its own window)

    def press(self):
        if not self.can_listen() or self.recorder.recording:
            return
        # the running answer is only cancelled on release: this press may turn out to be typing (Option+letter)
        self.pressed_at = time.monotonic()
        self.recorder.start()
        self.emit(ev.STATUS, state=ev.RECORDING, text="Listening… release to send")

    def release(self):
        if not self.recorder.recording:
            return
        held = time.monotonic() - self.pressed_at
        audio = self.recorder.stop()
        if held < MIN_HOLD_S:
            self._back_to_previous_status("Hold the key while the question is asked")
            return
        self.cancel()
        image = self.take_image()
        self.emit(ev.STATUS, state=ev.PROCESSING, text="Transcribing…")
        self.on_spoken(audio, image)

    def _back_to_previous_status(self, text):
        """Not a question after all: show what is really going on (an answer may still be streaming)."""
        if self.is_answering():
            self.emit(ev.STATUS, state=ev.PROCESSING, text="Answering…")
        else:
            self.emit(ev.STATUS, state=ev.READY, text=text)

    def attach_image(self, png):
        self.image = (png, "image/png")
        self.emit(ev.IMAGE_ATTACHED, attached=True)

    def take_image(self):
        """Hands over the pending screenshot (and clears it)."""
        image = self.image
        self.clear_image()
        return image

    def clear_image(self):
        if self.image is not None:
            self.image = None
            self.emit(ev.IMAGE_ATTACHED, attached=False)
