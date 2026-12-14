import json
import os
import subprocess
from pathlib import Path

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
    assert not is_echo("yes, Friday", 12.0, 13.0, others)  # short replies are kept (echo is caught on the sound)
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
    rec = MeetingRecorder(lambda e, **f: events.append((e, f)), fake_transcribe, lambda a, e: None, realtime=False)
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
    rec = MeetingRecorder(lambda e, **f: events.append((e, f)), fake_transcribe, lambda a, e: None, realtime=False)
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
    eng.meeting.realtime = False  # these tests feed audio faster than real time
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
    store.append_audio("others", np.concatenate([silence(0.5), tone(2, 0.2), silence(1)]))  # quit mid-meeting
    for p in store.folder.iterdir():  # written a while ago (not still being recorded)
        os.utime(p, (time.time() - 120, time.time() - 120))
    eng.meeting.transcribe = eng.assistant.transcribe = fake_transcribe
    eng.recover_meetings()
    for _ in range(100):
        if any(f.get("state") == "saved" for e, f in eng.events if e == "meeting"):
            break
        time.sleep(0.05)
    saved = [f for e, f in eng.events if e == "meeting" and f.get("state") == "saved"]
    assert saved and saved[0]["recovered"] is True
    assert unfinished_meetings(tmp_path / "meetings") == []
    # the transcript was rebuilt from the raw audio on disk
    assert "kapan kita rilis versi baru" in (Path(saved[0]["path"]) / "transcript.md").read_text()


def test_failed_retranscription_keeps_the_transcript_and_the_meeting_unfinished(tmp_path):
    from engine.session.meeting import retranscribe
    store = MeetingStore.create(tmp_path)
    store.append_line("others", 1.0, "what was said live", 3.0)
    store.append_audio("others", np.concatenate([silence(0.5), tone(2, 0.2), silence(1)]))

    def offline(audio):
        raise ConnectionError("no network")
    with pytest.raises(RuntimeError):
        retranscribe(store, offline)
    assert [x["text"] for x in store.lines()] == ["what was said live"]


def test_retranscription_filters_echo_late_in_a_long_meeting(tmp_path):
    """The whole others' track is used for the echo check, not just the last 90 s."""
    from engine.session.meeting import retranscribe
    store = MeetingStore.create(tmp_path)
    theirs = np.concatenate([silence(100), speechlike(3, 1), silence(3)])
    leak = np.zeros_like(theirs)
    leak[int(100.05 * SR):] = 0.3 * theirs[int(100 * SR):len(theirs) - int(0.05 * SR)]
    store.append_audio("others", theirs)
    store.append_audio("me", leak + np.random.default_rng(3).normal(0, 0.001, len(leak)).astype(np.float32))
    retranscribe(store, lambda a: "their words")
    assert [x["speaker"] for x in store.lines()] == ["others"]


def test_a_complete_transcript_is_not_transcribed_again(tmp_path):
    eng = recorded_engine(tmp_path)
    store = MeetingStore.create(tmp_path / "meetings")
    store.append_line("others", 1.0, "kapan rilis", 3.0)
    store.append_audio("others", tone(2, 0.2))
    store.write_meta(transcript_complete=True)         # the summary failed, not the recording
    calls = []
    eng.assistant.transcribe = lambda a: calls.append(1) or "x"
    eng.finish_meeting(store, recovered=True)
    assert calls == []


def test_one_failing_line_is_not_retried_forever(tmp_path):
    from engine.session.meeting import _Session
    store = MeetingStore.create(tmp_path)
    calls = []
    s = _Session(store, lambda *a, **k: None, lambda a: calls.append(1) or "hari jumat saja", realtime=False)
    store.append_line = lambda *a, **k: (_ for _ in ()).throw(OSError("disk full"))
    feed(lambda c: s.feed("me", c, write=False), silence(0.5), tone(1.5, 0.5), silence(1))
    s.stop()
    assert len(calls) == 1


def test_microphone_gives_up_after_repeated_stalls_and_never_restarts_after_stop(tmp_path):
    from engine.session.meeting import _Session
    events, started = [], []

    class Mic:
        def stop(self): pass
    s = _Session(MeetingStore.create(tmp_path), lambda e, **f: events.append((e, f)), fake_transcribe)
    s.start_mic(lambda a, e: started.append(1) or Mic())
    for _ in range(5):
        s.last_mic, s.mic_restarted = 0, 0             # stalled
        s._watch_mic()
    assert len(started) == 4 and any("keeps stopping" in f.get("message", "") for e, f in events)  # 1 + 3 restarts
    s.abandon()
    s.mic_restarts, s.last_mic, s.mic_restarted = 0, 0, 0
    s.mic = Mic()
    s._watch_mic()                                     # after stop: nothing is started
    assert len(started) == 4


def test_stop_returns_at_once_and_a_new_meeting_can_start(tmp_path):
    eng = recorded_engine(tmp_path)
    eng.live.capture = object()
    eng.meeting.make_mic = lambda a, e: None
    slow = threading.Event()
    eng.meeting.transcribe = lambda a: (slow.wait(2), fake_transcribe(a))[1]
    eng.meeting_start()
    feed(eng.meeting.feed_others, silence(0.5), tone(2, 0.2), silence(1))
    t = time.time()
    eng.meeting_stop()
    assert time.time() - t < 0.5, "Stop must not wait for transcription/summary"
    eng.meeting_start()                                   # next meeting while the first is being finished
    slow.set()
    for _ in range(100):
        if any(f.get("state") == "saved" for e, f in eng.events if e == "meeting"):
            break
        time.sleep(0.05)
    assert any(f.get("state") == "saved" for e, f in eng.events if e == "meeting") and eng.meeting.active
    eng.meeting.abandon()


def test_switches_are_those_of_the_meeting_not_of_finish_time(tmp_path):
    eng = recorded_engine(tmp_path)                      # audio on when recording starts...
    eng.live.capture = object()
    eng.meeting.make_mic = lambda a, e: None
    eng.meeting.transcribe = fake_transcribe
    eng.meeting_start()
    feed(eng.meeting.feed_others, silence(0.5), tone(2, 0.2), silence(1))
    store = eng.meeting.stop()
    eng.settings.save_audio = False                      # ...switched off before it is finished
    assert (eng.finish_meeting(store) / "audio.m4a").exists()


def test_quit_mid_meeting_returns_at_once():
    eng = Engine(lambda e, **f: None)
    eng.live.capture = type("Capture", (), {"stop": lambda self: None})()
    eng.meeting.make_mic = lambda a, e: None
    import tempfile
    eng.settings.meetings_folder = tempfile.mkdtemp()
    eng.meeting_start()
    t = time.time()
    eng.stop()
    assert time.time() - t < 0.5 and not eng.meeting.active


def test_status_lets_the_ui_resync():
    events = []
    eng = Engine(lambda e, **f: events.append((e, f)))
    eng.meeting_status()
    eng.meeting_stop()                                    # Stop with nothing recording (after an engine restart)
    eng._finishing = 1
    eng.meeting_status()                                  # a window reload while a meeting is being summarized
    assert [f["state"] for e, f in events if e == "meeting"] == ["idle", "idle", "finalizing"]


def test_title_is_found_even_after_a_stray_line():
    from engine.engine import split_title
    assert split_title("Sure.\n**TITLE: Rilis Jumat**\nBody") == ("Rilis Jumat", "Body")
    assert split_title("no title here") == ("Meeting", "no title here")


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


def test_stream_clocks_follow_the_wall_clock(tmp_path):
    """The microphone starts later than system capture (and capture can restart): gaps become silence, so both
    streams' timestamps line up."""
    from engine.session.meeting import _Session
    s = _Session(MeetingStore.create(tmp_path), lambda *a, **k: None, fake_transcribe)
    s.feed("others", np.zeros(1600, np.float32))
    time.sleep(1.2)
    s.feed("me", np.zeros(1600, np.float32))          # the microphone's first audio, 1.2 s late
    assert 1.0 * SR <= s.samples["me"] <= 1.4 * SR and s.samples["others"] == 1600
    s.abandon()



def test_recovery_gives_up_retranscribing_after_two_attempts_and_keeps_the_live_transcript(tmp_path):
    from engine.session.meeting import retranscribe
    store = MeetingStore.create(tmp_path)
    store.append_line("others", 1.0, "live line", 3.0)
    store.append_audio("others", np.concatenate([silence(0.5), tone(2, 0.2), silence(1)]))
    broken = lambda a: (_ for _ in ()).throw(ValueError("bad chunk"))
    with pytest.raises(RuntimeError):
        retranscribe(store, broken)                 # 1st launch: try again later
    assert retranscribe(store, broken) is False     # 2nd launch: give up, keep what was saved live
    assert [x["text"] for x in store.lines()] == ["live line"]


def test_a_raw_audio_file_cut_mid_sample_is_still_read(tmp_path):
    from engine.session.meeting import retranscribe
    store = MeetingStore.create(tmp_path)
    store.append_audio("others", np.concatenate([silence(0.5), tone(2, 0.2), silence(1)]))
    with open(store.folder / "others.pcm", "ab") as f:
        f.write(b"\x00\x01")                        # half a sample (disk filled up)
    assert retranscribe(store, fake_transcribe) is True and store.lines()


def test_a_stream_ahead_of_the_clock_drops_silence_but_never_speech(tmp_path):
    from engine.session.meeting import _Session
    s = _Session(MeetingStore.create(tmp_path), lambda *a, **k: None, fake_transcribe)
    s.samples["others"] = 3 * SR                      # e.g. a backlog arrived after a stall
    s.feed("others", np.zeros(1600, np.float32))
    assert s.samples["others"] == 3 * SR              # silence skipped to realign
    s.feed("others", tone(0.1, 0.3))
    assert s.samples["others"] == 3 * SR + 1600       # speech kept
    s.abandon()


def test_finishing_failure_right_after_stop_reports_an_error_and_clears_finalizing(tmp_path):
    events = []
    eng = Engine(lambda e, **f: events.append((e, f)))
    store = MeetingStore.create(tmp_path)

    class Broken:
        def stop(self):
            raise OSError("folder moved")
    eng._finishing = 1
    eng._finish_safely(store, stop=Broken())
    assert eng._finishing == 0 and [f["state"] for e, f in events if e == "meeting"] == ["error"]



def test_offline_launches_never_end_retranscription(tmp_path):
    from engine.session.meeting import retranscribe
    store = MeetingStore.create(tmp_path)
    store.append_line("others", 1.0, "live line", 3.0)
    store.append_audio("others", np.concatenate([silence(0.5), tone(2, 0.2), silence(1)]))
    offline = lambda a: (_ for _ in ()).throw(ConnectionError("Connection error."))
    for _ in range(3):
        with pytest.raises(RuntimeError):
            retranscribe(store, offline)
    assert store.meta().get("recover_attempts", 0) == 0 and not store.meta().get("retranscribe_gave_up")
    assert retranscribe(store, fake_transcribe) is True     # back online: rebuilt from the audio


def test_known_gaps_are_padded_at_once(tmp_path):
    from engine.session.meeting import _Session
    s = _Session(MeetingStore.create(tmp_path), lambda *a, **k: None, fake_transcribe)
    s.feed("me", np.zeros(1600, np.float32))
    time.sleep(1.0)
    s.feed("me", np.zeros(1600, np.float32))                 # 1 s behind, unknown cause: not padded
    assert s.samples["me"] == 3200
    s._mic_event("gap", "microphone changed, restarting")   # the helper says the device changed
    s.feed("me", np.zeros(1600, np.float32))
    assert s.samples["me"] >= 0.9 * SR
    s.abandon()



def test_flaky_network_still_ends_in_a_finished_meeting(tmp_path):
    """One timeout among real errors counts as a real failure; pure offline launches give up after five."""
    from engine.session.meeting import retranscribe
    store = MeetingStore.create(tmp_path)
    store.append_line("others", 1.0, "live line", 3.0)
    store.append_audio("others", np.concatenate([silence(0.5), tone(2, 0.2), silence(1),
                                                 silence(0.5), tone(2, 0.3), silence(1)]))
    errors = iter([TimeoutError("timed out"), ValueError("bad audio")] * 10)
    mixed = lambda a: (_ for _ in ()).throw(next(errors))
    with pytest.raises(RuntimeError):
        retranscribe(store, mixed)
    assert retranscribe(store, mixed) is False and store.meta()["retranscribe_gave_up"]
    store2 = MeetingStore.create(tmp_path)
    store2.append_audio("others", np.concatenate([silence(0.5), tone(2, 0.2), silence(1)]))
    offline = lambda a: (_ for _ in ()).throw(ConnectionError("Connection error."))
    for _ in range(4):
        with pytest.raises(RuntimeError):
            retranscribe(store2, offline)
    assert retranscribe(store2, offline) is False             # fifth offline launch: use what was saved live


def test_a_late_chunk_from_before_a_gap_does_not_clear_it(tmp_path):
    from engine.session.meeting import _Session
    s = _Session(MeetingStore.create(tmp_path), lambda *a, **k: None, fake_transcribe)
    s.feed("others", np.zeros(1600, np.float32))
    s.mark_gap("others")
    s.feed("others", np.zeros(1600, np.float32))             # the old helper's last chunk: no padding needed
    assert s.gap["others"] is True
    time.sleep(0.6)
    s.feed("others", np.zeros(1600, np.float32))             # the new capture after the gap: padded
    assert s.samples["others"] >= 0.5 * SR and s.gap["others"] is False
    s.abandon()
