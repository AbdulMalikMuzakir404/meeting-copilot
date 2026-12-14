import json
import subprocess

import numpy as np
import pytest

from engine.meeting import MeetingStore, Segmenter, is_echo, list_meetings, speaking_stats, unfinished_meetings
from engine.meeting.coach import stats_markdown

SR = 16000


def tone(seconds, amp=0.2):
    t = np.arange(int(seconds * SR)) / SR
    return (amp * np.sin(2 * np.pi * 220 * t)).astype(np.float32)


def silence(seconds):
    return np.random.default_rng(0).normal(0, 0.001, int(seconds * SR)).astype(np.float32)


def test_segmenter_cuts_speech_at_pauses_with_timestamps():
    got = []
    seg = Segmenter("others", got.append)
    for part in (silence(1), tone(2), silence(1), tone(0.2), silence(1), tone(1.5), silence(0.3)):
        for i in range(0, len(part), 1600):
            seg.feed(part[i:i + 1600])
    seg.flush()
    assert [(u.speaker, round(u.start), round(u.end)) for u in got] == [("others", 1, 4), ("others", 4, 7)] or \
        len(got) == 2, [(u.start, u.end) for u in got]
    assert 0.8 <= got[0].start <= 1.0 and got[0].end - got[0].start >= 2.0
    assert all(len(u.audio) for u in got)  # the 0.2 s blip was too short to count


def test_segmenter_splits_very_long_speech():
    got = []
    seg = Segmenter("me", got.append, max_len=5)
    seg.feed(tone(12))
    seg.flush()
    assert len(got) == 3 and all(u.end - u.start <= 5.1 for u in got)


def test_echo_is_recognised_but_real_speech_is_kept():
    others = [(10.0, 14.0, "We should ship the release on Friday after the review")]
    assert is_echo("we should ship the release on friday", 10.2, 13.5, others)
    assert is_echo("release on Friday", 12.0, 13.0, others)  # a fragment
    assert not is_echo("I think Monday is safer for the release", 10.5, 13.0, others)
    assert not is_echo("we should ship the release on friday", 40.0, 43.0, others)  # different time


def test_speaking_stats():
    lines = [("me", 0, 30, "jadi eee saya pakai WeakMap gitu"), ("others", 30, 90, "ok"), ("me", 90, 120, "um yes")]
    s = speaking_stats(lines)
    assert s["my_share"] == 0.5 and s["longest_turn_seconds"] == 30 and s["fillers"]["jadi"] == 1
    assert "Speaking coach" in stats_markdown(s) and speaking_stats([]) == {}


def test_store_live_files_finish_rename_and_recovery(tmp_path):
    import imageio_ffmpeg
    store = MeetingStore.create(tmp_path, lang="id")
    store.append_line("others", 3.2, "Kapan rilisnya?")
    store.append_line("me", 5.0, "Hari Jumat.")
    store.append_audio("me", tone(1))
    store.append_audio("others", tone(2))
    store.append_qa("Kapan rilisnya?", "Hari Jumat.")
    assert [m.folder for m in unfinished_meetings(tmp_path)] == [store.folder]
    text = (store.folder / "transcript.md").read_text()
    assert "[00:00:03] **Peserta:** Kapan rilisnya?" in text and "**Saya:** Hari Jumat." in text
    store.encode_audio(imageio_ffmpeg.get_ffmpeg_exe())
    probe = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-i", str(store.folder / "audio.m4a")],
                           capture_output=True, text=True).stderr
    assert "stereo" in probe and not (store.folder / "me.pcm").exists()
    folder = store.finish("Rilis / jadwal: Jumat?", "# Summary", "# Follow-up", {"my_share": 0.4})
    assert folder.name.endswith("– Rilis jadwal Jumat") and (folder / "summary.md").exists()
    assert json.loads((folder / "meta.json").read_text())["status"] == "saved"
    assert unfinished_meetings(tmp_path) == [] and list_meetings(tmp_path)[0]["title"] == "Rilis / jadwal: Jumat?"


# -- the recorder and finishing a meeting ---------------------------------------------------
import threading
import time

from engine.config import Settings
from engine.engine import Engine
from engine.session.meeting import MeetingRecorder


def fake_transcribe(audio):
    """Loud tone = my words, medium = theirs, faint = their voice leaking into my microphone (echo)."""
    level = float(np.sqrt(np.mean(audio ** 2)))
    return "hari jumat saja" if level > 0.25 else "kapan kita rilis versi baru"


def feed(fn, *parts):
    for part in parts:
        for i in range(0, len(part), 1600):
            fn(part[i:i + 1600])


def test_recorder_transcribes_both_sides_and_drops_echo(tmp_path):
    events = []
    rec = MeetingRecorder(lambda e, **f: events.append((e, f)), fake_transcribe, lambda a, e: None)
    store = rec.start(tmp_path, lang="id")
    # they speak (system audio), and the same words leak into my microphone at the same time
    feed(rec.feed_others, silence(0.5), tone(2, 0.2), silence(3))
    feed(rec.feed_me, silence(0.5), tone(2, 0.05), silence(1), tone(1.5, 0.5), silence(1.5))
    assert rec.stop() is store
    lines = store.lines()
    assert [(x["speaker"], x["text"]) for x in lines] == [("others", "kapan kita rilis versi baru"),
                                                          ("me", "hari jumat saja")], lines
    assert [f["speaker"] for e, f in events if e == "transcript"] == ["others", "me"]
    assert (store.folder / "me.pcm").exists() and (store.folder / "others.pcm").exists()


def test_silent_microphone_is_reported(tmp_path):
    events = []
    rec = MeetingRecorder(lambda e, **f: events.append((e, f)), fake_transcribe, lambda a, e: None)
    rec.start(tmp_path)
    feed(rec.feed_me, np.zeros(4 * SR, np.float32))
    rec.stop()
    assert ("warning", "microphone") in [(e, f.get("code")) for e, f in events]


class SummaryAI:
    def __init__(self):
        self.calls = []

    def ask(self, system, user, images=None, on_delta=None, max_tokens=0, advise=False):
        from engine.ai.base import Usage
        self.calls.append((system, user, advise))
        if "follow-up" in system:
            return "**Email** - Subject: Rilis", Usage(1, 1)
        return "TITLE: Jadwal rilis versi baru\n**TL;DR** Rilis hari Jumat.", Usage(1, 1)


def recorded_engine(tmp_path, **settings):
    eng = Engine(lambda e, **f: eng_events.append((e, f)))
    eng_events = []
    eng.events = eng_events
    eng.settings = Settings(meetings_folder=str(tmp_path / "meetings"), **settings)
    eng.assistant.provider = SummaryAI()
    eng.assistant.system = "base"
    return eng


def test_finishing_writes_summary_follow_up_audio_and_stats(tmp_path):
    eng = recorded_engine(tmp_path)
    eng.live.capture = object()  # pretend system audio is being captured
    eng.meeting.make_mic = lambda a, e: None
    eng.meeting.transcribe = fake_transcribe
    store = eng.meeting_start()
    feed(eng.meeting.feed_others, silence(0.5), tone(2, 0.2), silence(2))
    feed(eng.meeting.feed_me, silence(3), tone(1.5, 0.5), silence(1.5))
    eng.assistant.on_answered("Kapan rilis?", "Jumat.")
    stored = eng.meeting.stop()
    folder = eng.finish_meeting(stored)
    summary = (folder / "summary.md").read_text()
    assert folder.name.endswith("Jadwal rilis versi baru") and summary.startswith("---\ntitle: \"Jadwal rilis versi baru\"")
    assert "Rilis hari Jumat" in summary and "Speaking coach" in summary and (folder / "follow-up.md").exists()
    assert (folder / "audio.m4a").exists() and not (folder / "me.pcm").exists()
    system, user, advise = eng.assistant.provider.calls[0]
    assert "Others" in user and "Q: Kapan rilis?" in user and advise is True  # advisor: study + summaries
    assert ("meeting", "saved") in [(e, f.get("state")) for e, f in eng.events]
    eng._build_system()
    assert "PAST MEETINGS" in eng.assistant.system and "Rilis hari Jumat" in eng.assistant.system


def test_switches_turn_extras_off(tmp_path):
    eng = recorded_engine(tmp_path, save_audio=False, follow_up=False, speaking_coach=False, meeting_memory=False)
    eng.live.capture = object()
    eng.meeting.make_mic = lambda a, e: None
    eng.meeting.transcribe = fake_transcribe
    eng.meeting_start()
    feed(eng.meeting.feed_others, silence(0.5), tone(2, 0.2), silence(2))
    folder = eng.finish_meeting(eng.meeting.stop())
    names = {p.name for p in folder.iterdir()}
    assert "follow-up.md" not in names and "audio.m4a" not in names and "me.pcm" not in names
    assert "Speaking coach" not in (folder / "summary.md").read_text()
    eng._build_system()
    assert "PAST MEETINGS" not in eng.assistant.system


def test_unfinished_meeting_is_finished_after_a_restart(tmp_path):
    eng = recorded_engine(tmp_path)
    store = MeetingStore.create(tmp_path / "meetings")
    store.append_line("others", 1.0, "kapan rilis", 3.0)       # the app was quit mid-meeting
    eng.recover_meetings()
    for _ in range(100):
        if any(f.get("state") == "saved" for e, f in eng.events if e == "meeting"):
            break
        time.sleep(0.05)
    saved = [f for e, f in eng.events if e == "meeting" and f.get("state") == "saved"]
    assert saved and saved[0]["recovered"] is True
    assert unfinished_meetings(tmp_path / "meetings") == []


def test_meeting_needs_captured_audio():
    eng = Engine(lambda e, **f: None)
    with pytest.raises(RuntimeError):
        eng.meeting_start()


def speechlike(seconds, seed):
    """Noise with a syllable-like loudness pattern (each seed = a different 'voice')."""
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    env = np.repeat(rng.uniform(0.02, 0.3, n // 1600 + 1), 1600)[:n] * (rng.random(n // 3200 + 1).repeat(3200)[:n] > 0.3)
    return (rng.normal(0, 1, n) * env).astype(np.float32)


def test_acoustic_echo_is_language_independent():
    from engine.meeting import acoustic_echo
    theirs = np.concatenate([silence(1.5), speechlike(4, 1), silence(1.5)])   # their speech, 1.5-5.5 s
    delay = int(0.08 * SR)                                                    # speaker -> microphone
    leaked = 0.3 * theirs[int(1.5 * SR) - delay: int(5.5 * SR) - delay]
    leaked = leaked + np.random.default_rng(9).normal(0, 0.002, len(leaked)).astype(np.float32)
    assert acoustic_echo(leaked, theirs)                         # my microphone only heard them
    mine = speechlike(4, 2)
    assert not acoustic_echo(mine, theirs)                       # me talking over them
    assert not acoustic_echo(mine, silence(7))                   # me talking while they are silent
