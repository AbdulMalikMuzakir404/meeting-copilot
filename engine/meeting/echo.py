"""Speaker echo: without headphones, the microphone also hears the other participants. Their words then appear
in the "me" stream too, at the same time and with the same words as the system-audio ("others") stream."""
import difflib
import re

import numpy as np


def _words(text):
    return re.findall(r"\w+", text.lower())


def is_echo(me_text, me_start, me_end, others, window=2.5, threshold=0.55):
    """True if `me_text` repeats an "others" utterance [(start, end, text)] overlapping in time."""
    mine = _words(me_text)
    if not mine:
        return True
    for start, end, text in others:
        if start - window <= me_end and me_start <= end + window:
            theirs = _words(text)
            if theirs and difflib.SequenceMatcher(None, mine, theirs).ratio() >= threshold:
                return True
            # a short echo fragment inside a longer "others" sentence
            if len(mine) <= len(theirs) and sum(w in set(theirs) for w in mine) / len(mine) >= 0.8:
                return True
    return False


HOP = 320  # 20 ms at 16 kHz


def envelope(audio):
    n = len(audio) // HOP
    if n == 0:
        return np.zeros(0)
    frames = np.asarray(audio[:n * HOP], np.float32).reshape(n, HOP)
    return np.log(np.sqrt(np.mean(frames ** 2, axis=1)) + 1e-4)


def acoustic_echo(mine, theirs, max_lag_s=1.5, threshold=0.6):
    """True if my microphone segment is mostly the other side's audio (same loudness pattern, slightly shifted).
    `theirs` covers my segment's time window widened by max_lag_s on both sides. Language-independent."""
    a, b = envelope(mine), envelope(theirs)
    if len(a) < 10 or len(b) < len(a) or np.std(b) < 0.3:  # too short, or they were silent then
        return False
    a = (a - a.mean()) / (a.std() + 1e-6)
    best = -1.0
    for lag in range(0, len(b) - len(a) + 1):
        w = b[lag:lag + len(a)]
        if w.std() < 1e-6:
            continue
        best = max(best, float(np.mean(a * (w - w.mean()) / w.std())))
    return best >= threshold
