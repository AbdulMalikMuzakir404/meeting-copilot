"""Recording one meeting: both sides of the conversation, transcribed live, then summarized into its folder.

Audio comes in on two threads (system audio = others, microphone = me). Each stream is cut into utterances, and
one transcription thread turns them into transcript lines. Without headphones the microphone also hears the
others: such "me" lines repeat an "others" line at the same moment and are dropped as echo, so "me" lines wait
until the system-audio side has caught up."""
import queue
import threading
import time

import numpy as np

from .. import events as ev
from ..meeting import MeetingStore, Segmenter, acoustic_echo, is_echo

SR = 16000
OTHERS_KEEP_S = 90       # recent system audio kept to compare my microphone against (echo)

_STOP = object()
ECHO_WAIT_S = 2.0       # a "me" line waits until the others' stream is this far past it
ECHO_MAX_WAIT_S = 6.0   # ...or this long in real time (e.g. system audio is not being captured)


class MeetingRecorder:
    def __init__(self, emit, transcribe, make_mic):
        """transcribe(audio) -> text (shared speech-to-text); make_mic(on_audio, on_error) -> a running capture."""
        self.emit, self.transcribe, self.make_mic = emit, transcribe, make_mic
        self.store = None
        self._lock = threading.Lock()

    @property
    def active(self):
        return self.store is not None

    # -- start / stop ---------------------------------------------------------------------
    def start(self, root, lang="en", save_audio=True, live=True):
        with self._lock:
            if self.store is not None:
                raise RuntimeError("A meeting is already being recorded.")
            store = MeetingStore.create(root, lang=lang)
            self.save_audio, self.live = save_audio, live
            self.segments = {s: Segmenter(s, self._queued) for s in ("me", "others")}
            self.jobs, self.others_queued = queue.Queue(), 0
            self.others_lines, self.pending_me = [], []
            self.mic_heard, self.mic_samples = False, 0
            self.others_audio, self.others_audio_start = np.zeros(0, np.float32), 0.0  # rolling, in stream time
            self.started = time.monotonic()
            self.store = store
        self.worker = threading.Thread(target=self._work, daemon=True)
        self.worker.start()
        self.mic = None
        try:
            self.mic = self.make_mic(self.feed_me, lambda kind, m: self.emit(ev.WARNING, code="microphone", message=m))
        except Exception as e:  # recording the others still works without a microphone
            self.emit(ev.WARNING, code="microphone", message=f"Microphone not available: {e}")
        self.emit(ev.MEETING, state="recording", path=str(store.folder), started=store.meta()["started"])
        return store

    def stop(self):
        """Stops listening, finishes the transcript and returns the store (to be summarized by the caller)."""
        with self._lock:
            store = self.store
            if store is None:
                return None
            self.store = None  # feeds stop being accepted
        if self.mic:
            self.mic.stop()
        for seg in self.segments.values():
            seg.flush()
        self.jobs.put(_STOP)
        self.worker.join(timeout=600)
        return store

    # -- audio in (capture threads) -------------------------------------------------------
    def feed_others(self, chunk):
        store = self.store
        if store is not None:
            self._keep_others(chunk)
            self.segments["others"].feed(chunk)
            if self.save_audio:
                store.append_audio("others", chunk)

    def feed_me(self, chunk):
        store = self.store
        if store is None:
            return
        self.segments["me"].feed(chunk)
        if self.save_audio:
            store.append_audio("me", chunk)
        if not self.mic_heard:  # macOS delivers pure silence when microphone access is off
            self.mic_heard = bool(np.any(np.abs(chunk) > 1e-6))
            self.mic_samples += len(chunk)
            if not self.mic_heard and self.mic_samples >= 3 * 16000:
                self.mic_heard = True  # warn once
                self.emit(ev.WARNING, code="microphone",
                          message="The microphone is silent: allow Microphone access for Meeting Copilot to record "
                                  "your own voice.")

    def _keep_others(self, chunk):
        with self._lock:
            self.others_audio = np.concatenate([self.others_audio, np.asarray(chunk, np.float32)])
            extra = len(self.others_audio) - OTHERS_KEEP_S * SR
            if extra > 0:
                self.others_audio = self.others_audio[extra:]
                self.others_audio_start += extra / SR

    def _others_window(self, start, end, margin=1.5):
        with self._lock:
            i = max(0, int((start - margin - self.others_audio_start) * SR))
            j = max(0, int((end + margin - self.others_audio_start) * SR))
            return self.others_audio[i:j].copy()

    def _queued(self, utterance):
        if utterance.speaker == "others":
            self.others_queued += 1
        self.jobs.put((utterance, time.monotonic()))

    # -- transcription thread -------------------------------------------------------------
    def _work(self):
        store = self.store
        while True:
            try:
                job = self.jobs.get(timeout=0.5)
            except queue.Empty:
                job = None
            if job is _STOP:
                self._flush_me(store, everything=True)
                return
            if job is not None:
                utterance, queued_at = job
                if utterance.speaker == "others":
                    self.others_queued -= 1
                    text = self._text(utterance)
                    if text:
                        self.others_lines.append((utterance.start, utterance.end, text))
                        self.others_lines = self.others_lines[-40:]
                        self._commit(store, utterance, text)
                else:
                    self.pending_me.append((utterance, queued_at))
            self._flush_me(store)

    def _flush_me(self, store, everything=False):
        others_clock = self.segments["others"].clock
        keep = []
        for utterance, queued_at in self.pending_me:
            ready = everything or (self.others_queued == 0 and (
                others_clock >= utterance.end + ECHO_WAIT_S or time.monotonic() - queued_at >= ECHO_MAX_WAIT_S))
            if not ready:
                keep.append((utterance, queued_at))
                continue
            # echo: my microphone mostly hearing the speakers (checked on the sound first, then on the words)
            if acoustic_echo(utterance.audio, self._others_window(utterance.start, utterance.end)):
                continue
            text = self._text(utterance)
            if text and not is_echo(text, utterance.start, utterance.end, self.others_lines):
                self._commit(store, utterance, text)
        self.pending_me = keep

    def _text(self, utterance):
        try:
            return (self.transcribe(utterance.audio) or "").strip()
        except Exception as e:  # one bad chunk must not end the recording
            self.emit(ev.WARNING, message=f"Could not transcribe part of the meeting ({type(e).__name__}).")
            return ""

    def _commit(self, store, utterance, text):
        store.append_line(utterance.speaker, utterance.start, text, utterance.end)
        if self.live:
            self.emit(ev.TRANSCRIPT, speaker=utterance.speaker, start=utterance.start, text=text)
