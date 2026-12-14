"""Live input during a meeting: hold-to-talk on system audio, global hotkeys, and the pending screenshot."""
from .. import events as ev
from ..capture import make_capture
from ..speech import Recorder


class LiveInput:
    def __init__(self, emit, on_spoken, can_listen, cancel):
        """on_spoken(audio, image) runs the question (on the worker); can_listen() -> knowledge ready;
        cancel() stops a running answer when the user starts a new question."""
        self.emit, self.on_spoken, self.can_listen, self.cancel = emit, on_spoken, can_listen, cancel
        self.recorder = Recorder()
        self.capture, self.image = None, None
        self.hold_key, self.shot_key = 61, 54

    def start(self, hold_key, shot_key):
        self.stop()
        self.hold_key, self.shot_key = hold_key, shot_key
        self.capture = make_capture(self.recorder.feed, self.on_key,
                                    lambda kind, m: self.emit(ev.WARNING, message=m, kind=kind,
                                                              code="permission" if kind == "hotkeys" else "capture"),
                                    (hold_key, shot_key))

    def stop(self):
        if self.capture:
            self.capture.stop()
            self.capture = None

    def on_key(self, code, down):
        """down is None for an ordinary key typed while a hold key is down: typing (Option+letter), not a question."""
        if down is None:
            if self.recorder.recording:
                self.recorder.stop()
                self.emit(ev.STATUS, state=ev.READY, text="")
            return
        if code == self.hold_key:
            self.press() if down else self.release()
        elif code == self.shot_key and down:
            self.emit(ev.SCREENSHOT_REQUEST)  # the app takes the shot (it can hide or protect its own window)

    def press(self):
        if not self.can_listen() or self.recorder.recording:
            return
        self.cancel()
        self.recorder.start()
        self.emit(ev.STATUS, state=ev.RECORDING, text="Listening… release to send")

    def release(self):
        if not self.recorder.recording:
            return
        audio, image = self.recorder.stop(), self.take_image()
        self.emit(ev.STATUS, state=ev.PROCESSING, text="Transcribing…")
        self.on_spoken(audio, image)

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
