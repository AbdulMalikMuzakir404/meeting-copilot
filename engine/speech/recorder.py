"""Hold-to-talk buffer: always keeps the last `preroll` seconds, so a slightly late key press still
catches the start of the question."""
import collections
import threading

import numpy as np

from ..config import SAMPLE_RATE


class Recorder:
    def __init__(self, preroll=1.0):
        self.ring, self.ring_max, self.rec, self.recording = collections.deque(), int(preroll * SAMPLE_RATE), [], False
        self.lock = threading.Lock()

    def feed(self, chunk):
        with self.lock:
            if self.recording:
                self.rec.append(chunk)
            self.ring.append(chunk)
            while len(self.ring) > 1 and sum(map(len, self.ring)) - len(self.ring[0]) >= self.ring_max:
                self.ring.popleft()

    def start(self):
        with self.lock:
            pre = np.concatenate(self.ring) if self.ring else np.zeros(0, np.float32)
            self.rec, self.recording = [pre[-self.ring_max:]], True

    def stop(self):
        with self.lock:
            self.recording = False
            return np.concatenate(self.rec) if self.rec else np.zeros(0, np.float32)
