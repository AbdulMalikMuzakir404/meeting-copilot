"""Recording one meeting: both sides of the conversation, transcribed live, then summarized into its folder.

Audio comes in on two threads (system audio = others, microphone = me). Each recording is a `_Session` with its own
folder, streams, queue and transcription thread, so a new meeting can start while the previous one is still being
summarized. Both stream clocks follow the wall clock (gaps such as a late-starting microphone or a restarted capture
are filled with silence), so timestamps line up. Without headphones the microphone also hears the others: such
"me" utterances are dropped as echo (same loudness pattern as the system audio, or the same words).

Raw audio of both streams is always written while recording: if the app is quit or crashes, the next launch
transcribes it again from that audio (`retranscribe`), so nothing said is lost."""
import queue
import threading
import time

import numpy as np

from .. import events as ev
from ..errors import classify
from ..meeting import MeetingStore, Segmenter, acoustic_echo, is_echo

SR = 16000
OTHERS_KEEP_S = 90       # recent system audio kept to compare my microphone against (echo)
ECHO_WAIT_S = 2.0        # a "me" line waits until the others' stream is this far past it
ECHO_MAX_WAIT_S = 6.0    # ...or this long in real time (e.g. system audio is not being captured)
MIC_STALL_S = 5.0        # no microphone audio for this long: restart it (device changed, e.g. headphones)
_STOP = object()


class _Session:
    def __init__(self, store, emit, transcribe, live=True, realtime=True, others_track=None, sink=None):
        """others_track: the full system-audio track (recovery) for the echo check; sink(speaker, start, end, text)
        receives lines instead of the store (recovery writes them only once everything succeeded)."""
        self.store, self.emit, self.transcribe, self.live, self.realtime = store, emit, transcribe, live, realtime
        self.others_track, self.sink, self.stt_failures = others_track, sink, 0
        self.mic_restarts = 0
        self.gap = {"me": False, "others": False}  # a known short gap in this stream: pad the next chunk
        self.stt_errors = []
        self.t0 = time.monotonic()
        self.lock = threading.Lock()          # serializes feeds with stop()
        self.accepting = True
        self.segments = {s: Segmenter(s, self._queued) for s in ("me", "others")}
        self.samples = {"me": 0, "others": 0}
        self.jobs, self.others_queued = queue.Queue(), 0
        self.others_lines, self.pending_me = [], []
        self.others_audio, self.others_audio_start = np.zeros(0, np.float32), 0.0
        self.mic, self.make_mic, self.last_mic, self.mic_restarted = None, None, None, 0.0
        self.mic_heard, self.mic_samples, self.write_warned = False, 0, False
        self.worker = threading.Thread(target=self._work, daemon=True)
        self.worker.start()

    # -- audio in (capture threads) ---------------------------------------------------------
    def feed(self, who, chunk, write=True):
        with self.lock:
            if not self.accepting:
                return
            try:
                chunk = np.asarray(chunk, np.float32)
                if self._ahead(who, chunk):
                    return
                gap = self._behind(who, len(chunk))
                if gap:
                    self._take(who, np.zeros(gap, np.float32), write)
                self._take(who, chunk, write)
            except Exception as e:  # e.g. the folder was moved or the disk is full: keep the capture alive
                if not self.write_warned:
                    self.write_warned = True
                    self.emit(ev.WARNING, message=f"Meeting recording problem: {e}")
        if who == "me":
            self.last_mic = time.monotonic()
            self._check_mic_signal(chunk)

    def _behind(self, who, n):
        """Samples of silence to insert so this stream's clock keeps up with the wall clock: the late start of the
        microphone, or a real gap (capture restarted). Short reader stalls are not padded (their audio is still
        coming from the pipe)."""
        if not self.realtime:
            return 0
        expected = int((time.monotonic() - self.t0) * SR) - n
        behind = expected - self.samples[who]
        threshold = SR // 4 if self.samples[who] == 0 or self.gap[who] else 2 * SR
        if behind <= threshold:
            return 0
        self.gap[who] = False  # cleared only once it caused padding (a late chunk from before the gap must not)
        return min(behind, 600 * SR)

    def _ahead(self, who, chunk):
        """True if this stream runs ahead of the wall clock and the chunk is silence: skip it to realign
        (silence carries nothing; speech is never dropped)."""
        if not self.realtime:
            return False
        ahead = self.samples[who] - int((time.monotonic() - self.t0) * SR)
        return ahead > SR // 2 and float(np.sqrt(np.mean(np.square(chunk)))) < 0.004

    def _take(self, who, audio, write):
        if who == "others":
            self.others_audio = np.concatenate([self.others_audio, audio])
            extra = len(self.others_audio) - OTHERS_KEEP_S * SR
            if extra > 0:
                self.others_audio = self.others_audio[extra:]
                self.others_audio_start += extra / SR
        self.segments[who].feed(audio)
        self.samples[who] += len(audio)
        if write:
            self.store.append_audio(who, audio)

    def _check_mic_signal(self, chunk):
        if self.mic_heard:
            return
        self.mic_heard = bool(np.any(np.abs(chunk) > 1e-6))  # macOS sends pure silence when access is off
        self.mic_samples += len(chunk)
        if not self.mic_heard and self.mic_samples >= 3 * SR:
            self.mic_heard = True  # warn once
            self.emit(ev.WARNING, code="microphone", message="The microphone is silent: allow Microphone access for "
                                                             "Meeting Copilot to record your own voice.")

    def _others_window(self, start, end, margin=1.5):
        if self.others_track is not None:
            i, j = max(0, int((start - margin) * SR)), max(0, int((end + margin) * SR))
            return np.asarray(self.others_track[i:j], np.float32)
        with self.lock:
            i = max(0, int((start - margin - self.others_audio_start) * SR))
            j = max(0, int((end + margin - self.others_audio_start) * SR))
            return self.others_audio[i:j].copy()

    def _queued(self, utterance):
        if utterance.speaker == "others":
            self.others_queued += 1
        self.jobs.put((utterance, time.monotonic()))

    # -- microphone ---------------------------------------------------------------------------
    def start_mic(self, make_mic):
        self.make_mic = make_mic
        try:
            mic = make_mic(lambda c: self.feed("me", c), self._mic_event)
        except Exception as e:  # recording the others still works without a microphone
            self.emit(ev.WARNING, code="microphone", message=f"Microphone not available: {e}")
            return
        with self.lock:
            if not self.accepting:  # stopped meanwhile: don't leave a microphone running
                mic and mic.stop()
                return
            self.mic, self.last_mic = mic, time.monotonic()

    def _mic_event(self, kind, message):
        if kind == "gap":  # the helper restarted the microphone in place (device changed): audio was lost
            self.gap["me"] = True
        else:
            self.emit(ev.WARNING, code="microphone", message=message)

    def mark_gap(self, who):
        self.gap[who] = True

    def _watch_mic(self):
        """The microphone stopped delivering (e.g. headphones plugged in): start it again."""
        now = time.monotonic()
        with self.lock:
            if (not self.accepting or self.mic is None or self.last_mic is None or now - self.last_mic < MIC_STALL_S
                    or now - self.mic_restarted < 30 or self.mic_restarts > 3):
                return
            self.mic_restarted, self.mic_restarts = now, self.mic_restarts + 1
            old, self.mic = self.mic, None
        try:
            old.stop()
        except Exception:
            pass
        if self.mic_restarts > 3:  # three restarts did not help
            self.emit(ev.WARNING, code="microphone", message="The microphone keeps stopping; recording continues "
                                                             "without your voice.")
            return
        self.start_mic(self.make_mic)

    # -- stopping ---------------------------------------------------------------------------------
    def stop(self):
        """Stop listening and finish transcribing everything heard (may take a while: call off the main loop)."""
        with self.lock:
            self.accepting = False
            for seg in self.segments.values():
                seg.flush()
            mic, self.mic = self.mic, None
        if mic:
            mic.stop()
        self.jobs.put(_STOP)
        self.worker.join()

    def abandon(self):
        """App quitting: stop at once. The raw audio is on disk; the next launch transcribes it again."""
        with self.lock:
            self.accepting = False
            mic, self.mic = self.mic, None
        if mic:
            mic.stop()

    # -- transcription thread ----------------------------------------------------------------------
    def _work(self):
        while True:
            try:
                job = self.jobs.get(timeout=0.5)
            except queue.Empty:
                job = None
            if job is _STOP:
                self._flush_me(everything=True)
                return
            if not self.accepting and job is None and self.realtime:
                continue
            try:
                if job is not None:
                    utterance, queued_at = job
                    if utterance.speaker == "others":
                        self.others_queued -= 1
                        text = self._text(utterance)
                        if text:
                            self.others_lines.append((utterance.start, utterance.end, text))
                            if self.realtime:
                                self.others_lines = self.others_lines[-40:]
                            self._commit(utterance, text)
                    else:
                        self.pending_me.append((utterance, queued_at))
                self._flush_me()
                if self.realtime and self.accepting:
                    self._watch_mic()
            except Exception as e:  # never let one failure end the transcription
                self.emit(ev.WARNING, message=f"Meeting transcription problem: {e}")

    def _flush_me(self, everything=False):
        others_clock = self.segments["others"].clock
        ready, keep = [], []
        for utterance, queued_at in self.pending_me:
            if everything or (self.others_queued == 0 and (
                    others_clock >= utterance.end + ECHO_WAIT_S or time.monotonic() - queued_at >= ECHO_MAX_WAIT_S)):
                ready.append(utterance)
            else:
                keep.append((utterance, queued_at))
        self.pending_me = keep  # taken off the list first: a failure below never makes them run again
        for utterance in ready:
            try:
                if acoustic_echo(utterance.audio, self._others_window(utterance.start, utterance.end)):
                    continue  # my microphone mostly heard the speakers
                text = self._text(utterance)
                if text and not is_echo(text, utterance.start, utterance.end, self.others_lines):
                    self._commit(utterance, text)
            except Exception as e:
                self.emit(ev.WARNING, message=f"Meeting transcription problem: {e}")

    def _text(self, utterance):
        try:
            return (self.transcribe(utterance.audio) or "").strip()
        except Exception as e:  # one bad chunk must not end the recording
            self.stt_failures += 1
            self.stt_errors.append(classify(e))  # the kind only: the exception would keep its audio alive
            self.emit(ev.WARNING, message=f"Could not transcribe part of the meeting ({type(e).__name__}).")
            return ""

    def _commit(self, utterance, text):
        if self.sink:
            self.sink(utterance.speaker, utterance.start, utterance.end, text)
            return
        self.store.append_line(utterance.speaker, utterance.start, text, utterance.end)
        if self.live:
            self.emit(ev.TRANSCRIPT, speaker=utterance.speaker, start=utterance.start, text=text)


class MeetingRecorder:
    """At most one live recording; finished recordings are handed over (`detach`) to be summarized."""

    def __init__(self, emit, transcribe, make_mic, realtime=True):
        """transcribe(audio) -> text (shared speech-to-text); make_mic(on_audio, on_error) -> a running capture.
        realtime=False: audio is fed from files faster than real time (tests), so no wall-clock alignment."""
        self.emit, self.transcribe, self.make_mic, self.realtime = emit, transcribe, make_mic, realtime
        self.session = None
        self._lock = threading.Lock()

    @property
    def active(self):
        return self.session is not None

    @property
    def store(self):
        s = self.session
        return s.store if s else None

    def start(self, root, lang="en", save_audio=True, live=True, extras=None):
        with self._lock:
            if self.session is not None:
                raise RuntimeError("A meeting is already being recorded.")
            store = MeetingStore.create(root, lang=lang)
            # the switches that apply to THIS meeting, also when it is finished after a restart
            store.write_meta(save_audio=save_audio, live=live, **(extras or {}))
            self.session = _Session(store, self.emit, self.transcribe, live, realtime=self.realtime)
        self.session.start_mic(self.make_mic)
        self.emit(ev.MEETING, state="recording", path=str(store.folder), started=store.meta()["started"])
        return store

    def detach(self):
        """Hand the current recording over (to be stopped and summarized off the main loop); None if idle."""
        with self._lock:
            session, self.session = self.session, None
            return session

    def stop(self):
        """Stop now and return the store (blocks until the transcript is complete)."""
        session = self.detach()
        if session is None:
            return None
        session.stop()
        return session.store

    def abandon(self):
        session = self.detach()
        if session:
            session.abandon()

    def feed_others(self, chunk):
        s = self.session
        if s:
            s.feed("others", chunk)

    def feed_me(self, chunk):
        s = self.session
        if s:
            s.feed("me", chunk)

    def status(self, finishing=0):
        s = self.session
        if s:
            return {"state": "recording", "path": str(s.store.folder), "started": s.store.meta()["started"]}
        return {"state": "finalizing", "count": finishing} if finishing else {"state": "idle"}


def retranscribe(store, transcribe, emit=lambda *a, **k: None):
    """A meeting cut off by a quit or crash: transcribe both streams again from the raw audio on disk.
    The existing transcript is only replaced when this succeeded; if speech-to-text fails (offline, bad key)
    an error is raised and the meeting stays unfinished, to be tried again next time."""
    paths = {who: store.folder / f"{who}.pcm" for who in ("me", "others")}
    def track(p):  # a file cut mid-sample (e.g. the disk filled up) is read up to its last whole sample
        n = p.stat().st_size // 4 if p.exists() else 0
        return np.memmap(p, dtype=np.float32, mode="r", shape=(n,)) if n else np.zeros(0, np.float32)
    audio = {who: track(p) for who, p in paths.items()}
    if not any(len(a) for a in audio.values()):
        return False
    lines = []
    session = _Session(store, emit, transcribe, live=False, realtime=False, others_track=audio["others"],
                       sink=lambda who, start, end, text: lines.append((who, start, end, text)))
    step = SR
    for i in range(0, max(len(a) for a in audio.values()), step):  # both streams in step, like live
        for who in ("others", "me"):
            chunk = audio[who][i:i + step]
            if len(chunk):
                session.feed(who, np.asarray(chunk, np.float32), write=False)
    session.stop()
    if session.stt_failures:
        meta = store.meta()
        offline = all(kind in ("network", "timeout", "rate_limit") for kind in session.stt_errors)
        attempts = meta.get("recover_attempts", 0) + (0 if offline else 1)
        offline_tries = meta.get("offline_tries", 0) + (1 if offline else 0)
        store.write_meta(recover_attempts=attempts, offline_tries=offline_tries)
        # try again on the next launch: being offline counts only after many launches, real failures after two
        if attempts < 2 and offline_tries < 5:
            raise RuntimeError(f"Speech-to-text failed on {session.stt_failures} parts of the recording; "
                               "the meeting will be finished next time the app starts.")
        store.write_meta(retranscribe_gave_up=True)
        return False  # keeps failing: keep the live transcript saved during the meeting and summarize that
    store.reset_lines()
    for who, start, end, text in sorted(lines, key=lambda x: x[1]):
        store.append_line(who, start, text, end)
    return True
