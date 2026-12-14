"""Cut a continuous 16 kHz stream into utterances (speech between pauses) with an adaptive energy threshold."""
from dataclasses import dataclass

import numpy as np

SR = 16000
FRAME = SR * 30 // 1000  # 30 ms


@dataclass
class Utterance:
    speaker: str      # "me" | "others"
    start: float      # seconds since the meeting started
    end: float
    audio: np.ndarray


class Segmenter:
    def __init__(self, speaker, on_utterance, min_speech=0.5, pause=0.7, max_len=30.0, preroll=0.2):
        self.speaker, self.on_utterance = speaker, on_utterance
        self.min_speech, self.pause, self.max_len, self.preroll = min_speech, pause, max_len, preroll
        self.samples = 0            # stream clock (samples fed so far)
        self.noise = 0.003          # running noise floor
        self.buf = np.zeros(0, np.float32)
        self.cur, self.cur_start, self.speech, self.silence = [], None, 0.0, 0.0
        self.history = []           # last frames for the preroll

    @property
    def clock(self):
        return self.samples / SR

    def feed(self, chunk):
        self.buf = np.concatenate([self.buf, np.asarray(chunk, np.float32)])
        while len(self.buf) >= FRAME:
            frame, self.buf = self.buf[:FRAME], self.buf[FRAME:]
            self._frame(frame)
            self.samples += FRAME

    def _frame(self, frame):
        rms = float(np.sqrt(np.mean(frame ** 2)))
        voiced = rms > max(0.008, self.noise * 3)
        if not voiced:  # the floor follows quiet frames only
            self.noise = 0.95 * self.noise + 0.05 * rms
        dt = FRAME / SR
        if self.cur_start is None:
            self.history = (self.history + [frame])[-int(self.preroll / dt):]
            if voiced:
                self.cur, self.cur_start = list(self.history), self.clock - len(self.history) * dt
                self.speech, self.silence = dt, 0.0
            return
        self.cur.append(frame)
        if voiced:
            self.speech, self.silence = self.speech + dt, 0.0
        else:
            self.silence += dt
        length = len(self.cur) * dt
        if self.silence >= self.pause or length >= self.max_len:
            self._emit()

    def _emit(self):
        if self.cur_start is not None and self.speech >= self.min_speech:
            audio = np.concatenate(self.cur)
            self.on_utterance(Utterance(self.speaker, round(self.cur_start, 2),
                                        round(self.cur_start + len(audio) / SR, 2), audio))
        self.cur, self.cur_start, self.speech, self.silence, self.history = [], None, 0.0, 0.0, []

    def flush(self):
        """End of the meeting: emit what is still being spoken."""
        self._emit()
