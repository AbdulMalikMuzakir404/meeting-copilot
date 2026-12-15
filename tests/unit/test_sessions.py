"""Sessions: one conversation scope per meeting, saved so it can be read back or continued."""
import json

import pytest

from engine.config import data_dir
from engine.session import Sessions

from .test_session import ready_engine


def history_sent(eng):
    """The conversation-so-far part of the last question sent to the AI."""
    return eng.assistant.provider.calls[-1][1] if isinstance(eng.assistant.provider.calls[-1][1], str) \
        else json.dumps(eng.assistant.provider.calls[-1][1])


def test_a_new_session_clears_the_follow_up_memory_and_is_saved():
    events = []
    eng = ready_engine(events)
    eng.assistant.answer("Kenapa pakai WeakMap?")
    first = eng.sessions.active["id"]
    assert (data_dir() / "sessions" / f"{first}.json").exists()
    eng.new_session()
    assert not eng.assistant.conversation.history
    eng.assistant.answer("Tadi saya tanya apa?")
    assert "WeakMap" not in history_sent(eng)
    listed = eng.sessions.list()
    assert [s["title"] for s in listed] == ["Tadi saya tanya apa?", "Kenapa pakai WeakMap?"]
    assert listed[0]["active"] and listed[0]["count"] == 1 and not listed[1]["active"]
    assert ("sessions" in [e for e, _ in events])


def test_resume_brings_back_the_context_and_appends_to_that_session():
    eng = ready_engine()
    eng.assistant.answer("Kenapa pakai WeakMap?")
    old = eng.sessions.active["id"]
    eng.new_session()
    eng.resume_session(old)
    assert [q for q, _ in eng.assistant.conversation.history] == ["Kenapa pakai WeakMap?"]
    eng.assistant.answer("Terus dampaknya?")
    assert "WeakMap" in history_sent(eng)
    assert [x["q"] for x in eng.sessions.get(old)["qa"]] == ["Kenapa pakai WeakMap?", "Terus dampaknya?"]


def test_a_recorded_meeting_starts_its_own_session_and_stays_one(tmp_path, monkeypatch):
    monkeypatch.setenv("MEETING_COPILOT_TEST", "1")
    eng = ready_engine()
    eng.settings.meetings_folder = str(tmp_path / "meetings")  # never the user's real meetings folder
    conv, now = eng.assistant.conversation, [1000.0]
    conv.clock = lambda: now[0]
    eng.assistant.answer("Pertanyaan sebelum meeting")
    eng.meeting_start(None)
    try:
        assert eng.sessions.active["meeting"] and not conv.history
        eng.assistant.answer("Menit lima")
        now[0] += 40 * 60
        eng.assistant.answer("Menit empat puluh")  # a quiet stretch inside one recording is still the same meeting
        assert [x["q"] for x in eng.sessions.active["qa"]] == ["Menit lima", "Menit empat puluh"]
    finally:
        eng.meeting.detach()


def test_a_question_after_a_long_pause_starts_a_new_session():
    eng = ready_engine()
    conv, now = eng.assistant.conversation, [1000.0]
    conv.clock = lambda: now[0]
    eng.assistant.answer("Satu")
    now[0] += 29 * 60
    eng.assistant.answer("Dua")
    assert len(eng.sessions.active["qa"]) == 2
    now[0] += 31 * 60
    eng.assistant.answer("Tiga")
    assert [x["q"] for x in eng.sessions.active["qa"]] == ["Tiga"]
    assert "Dua" not in history_sent(eng)


def test_an_answer_cancelled_by_a_session_switch_is_not_saved_anywhere():
    eng = ready_engine()
    inner = eng.assistant.provider.ask

    def ask_then_switch(*a, **k):
        out = inner(*a, **k)
        eng.new_session()
        return out
    eng.assistant.provider.ask = ask_then_switch
    assert eng.assistant.answer("q") is None
    assert all(s["count"] == 0 for s in eng.sessions.list())


def test_a_damaged_or_unreadable_session_file_is_skipped(tmp_path):
    (tmp_path / "20261201T000000-000000.json").write_text("[]")
    (tmp_path / "20261202T000000-000000.json").write_text("{broken")
    (tmp_path / "20261203T000000-000000.json").write_text('{"id": "../../x", "started": "", "title": "", "meeting": false, "qa": []}')
    s = Sessions(tmp_path, lambda *a, **k: None)
    assert len(s.list()) == 1  # only the fresh active session
    with pytest.raises(ValueError):
        s.resume("20261201T000000-000000")
    assert s.active["qa"] == []


def test_a_failed_resume_changes_nothing():
    eng = ready_engine()
    eng.assistant.answer("Satu")
    before = (eng.sessions.active["id"], list(eng.assistant.conversation.history))
    with pytest.raises(Exception):
        eng.resume_session("20200101T000000-000000")
    assert (eng.sessions.active["id"], list(eng.assistant.conversation.history)) == before


def test_a_session_that_cannot_be_saved_still_answers(monkeypatch):
    events = []
    eng = ready_engine(events)
    monkeypatch.setattr("os.replace", lambda *a: (_ for _ in ()).throw(OSError("disk full")))
    assert eng.assistant.answer("Satu")
    names = [e for e, _ in events]
    assert "answer_done" in names and "warning" in names


def test_deleting_the_active_session_starts_a_new_one():
    eng = ready_engine()
    eng.assistant.answer("Rahasia")
    sid = eng.sessions.active["id"]
    eng.delete_session(sid)
    assert eng.sessions.active["id"] != sid and not eng.assistant.conversation.history
    assert not (data_dir() / "sessions" / f"{sid}.json").exists()
    assert sid not in [s["id"] for s in eng.sessions.list()]


def test_ids_from_the_app_cannot_reach_other_files(tmp_path):
    s = Sessions(tmp_path, lambda *a, **k: None)
    for bad in ("../x", "/etc/passwd", "a.json", None):
        with pytest.raises(ValueError):
            s.get(bad)
        with pytest.raises(ValueError):
            s.delete(bad)


def test_only_the_newest_sessions_are_kept(tmp_path, monkeypatch):
    monkeypatch.setattr("engine.session.sessions.KEEP", 3)
    s = Sessions(tmp_path, lambda *a, **k: None)
    for i in range(5):
        s.active = {**s._fresh(False), "id": f"2026121{i}T000000-000"}
        s.record(f"q{i}", "a")
    assert sorted(p.stem for p in tmp_path.glob("*.json")) == [f"2026121{i}T000000-000" for i in (2, 3, 4)]
    again = Sessions(tmp_path, lambda *a, **k: None)  # the list survives a restart
    assert [x["title"] for x in again.list()[1:]] == ["q4", "q3", "q2"]
