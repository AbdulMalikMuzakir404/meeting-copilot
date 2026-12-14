import numpy as np

from engine.config import Settings
from engine.engine import Engine

from .fakes import FakeProvider, FakeSTT


def ready_engine(events=None):
    eng = Engine((lambda e, **f: events.append((e, f))) if events is not None else (lambda e, **f: None))
    eng.assistant.system = "sys"
    eng.assistant.provider = FakeProvider()
    eng.assistant.stt = FakeSTT()
    return eng


def test_engine_learns_once_then_answers_from_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("MEETING_COPILOT_DATA", str(tmp_path / "data"))
    (tmp_path / "k.md").write_text("WeakMap dipakai untuk session Naver.")
    events = []
    eng = Engine(lambda e, **f: events.append((e, f)))
    eng.settings = Settings(knowledge=[str(tmp_path / "k.md")], answer_language="id")
    eng.assistant.provider = fake = FakeProvider()
    eng.learn()
    a = eng.assistant
    assert a.glossary == "WeakMap, Naver" and "Indonesian" in a.system and "WeakMap dipakai" in a.system
    eng.learn()  # second time: cache hit, no new provider call
    assert len(fake.calls) == 1
    assert a.answer("Kenapa WeakMap?").startswith("Saya memakai WeakMap")
    names = [e for e, _ in events]
    assert names.count("answer_delta") >= 2 and "answer_done" in names and "learned" in names
    done = [f for e, f in events if e == "answer_done"][-1]
    assert done["session"]["output_tokens"] == 20  # learn + answer


def test_cancel_stops_running_answer():
    eng = ready_engine()
    a = eng.assistant
    inner = a.emit

    def emit(e, **f):
        if e == "answer_delta":
            eng.cancel()  # user presses again mid-answer
        inner(e, **f)
    a.emit = emit
    assert a.answer("q") is None and not a.conversation.history


def test_press_release_answers_recorded_audio_with_screenshot():
    eng = ready_engine()
    live = eng.live
    live.recorder.feed(np.ones(800, np.float32))
    live.attach_image(b"png")
    live.press()
    live.pressed_at -= 1  # held for a second
    live.recorder.feed(np.ones(1600, np.float32))
    live.release()  # submit runs inline in tests
    system, user, image = eng.assistant.provider.calls[-1]
    assert "pertanyaan 2400" in user and image == [(b"png", "image/png")] and live.image is None


def test_typing_with_hold_key_cancels_recording():
    eng = ready_engine()
    eng.live.on_key(61, True)            # right Option down
    assert eng.live.recorder.recording
    eng.live.on_key(0, None)             # ...then a letter: user is typing Option+A
    eng.live.on_key(61, False)           # release must not send anything
    assert not eng.live.recorder.recording and eng.assistant.provider.calls == []


def test_typed_prompt_sends_images_and_screenshot():
    eng = ready_engine()
    eng.live.attach_image(b"shot")
    eng.ask_typed("ringkas")
    system, user, images = eng.assistant.provider.calls[-1]
    assert "Presenter typed: ringkas" in user and images == [(b"shot", "image/png")]


def test_ai_check_reports_ok_and_failures():
    eng = ready_engine()
    assert eng.test_ai()["ok"] is True

    class Broken:
        def ask(self, *a, **k):
            raise RuntimeError("Your credit balance is too low")
    eng.assistant.provider = Broken()
    r = eng.test_ai()
    assert r["ok"] is False and r["code"] == "billing"


def test_removing_all_knowledge_forgets_it(tmp_path, monkeypatch):
    monkeypatch.setenv("MEETING_COPILOT_DATA", str(tmp_path / "data"))
    (tmp_path / "k.md").write_text("SECRET-PLAN-X is the codename.")
    events = []
    eng = Engine(lambda e, **f: events.append((e, f)))
    eng.settings = Settings(knowledge=[str(tmp_path / "k.md")])
    eng.assistant.provider = FakeProvider()
    eng.learn()
    assert "SECRET-PLAN-X" in eng.assistant.system
    eng.settings = Settings(knowledge=[])
    eng.learn()
    assert "SECRET-PLAN-X" not in eng.assistant.system and eng.assistant.glossary == ""
    assert ("warning", "no_knowledge") in [(e, f.get("code")) for e, f in events]
    assert eng.assistant.answer("hi")  # still answers (general knowledge)



def test_a_tap_on_the_hold_key_is_not_a_question():
    events = []
    eng = ready_engine(events)
    eng.live.recorder.feed(np.ones(16000, np.float32))  # a second of meeting audio in the preroll
    eng.live.press()
    eng.live.release()
    assert eng.assistant.provider.calls == [] and events[-1][1]["state"] == "ready"


def test_typing_with_the_hold_key_does_not_cancel_the_running_answer():
    eng = ready_engine()
    conv = eng.assistant.conversation
    turn = conv.next_turn()
    eng.live.on_key(61, True)     # Option down ...
    eng.live.on_key(14, None)     # ... + a letter: typing
    eng.live.on_key(61, False)
    assert conv.is_current(turn), "the answer that was streaming keeps going"


def test_a_question_cancelled_while_waiting_never_answers():
    eng = ready_engine()
    conv = eng.assistant.conversation
    ticket = conv.ticket()
    eng.cancel()  # e.g. a newer question or Esc while this one was queued / transcribing
    assert eng.assistant.ask_typed("old question", ticket=ticket) is None
    assert eng.assistant.answer_audio(np.ones(800, np.float32), ticket=ticket) is None
    assert eng.assistant.provider.calls == []


def test_a_cancel_right_after_the_last_chunk_emits_nothing():
    events = []
    eng = ready_engine(events)
    inner = eng.assistant.provider.ask

    def ask_then_cancel(*a, **k):
        out = inner(*a, **k)
        eng.cancel()
        return out
    eng.assistant.provider.ask = ask_then_cancel
    assert eng.assistant.answer("q") is None
    assert "answer_done" not in [e for e, _ in events] and not eng.assistant.conversation.history


def test_a_provider_that_cannot_be_set_up_replaces_the_old_one(monkeypatch):
    from engine.ai.providers import claude_code
    monkeypatch.setattr(claude_code, "find_claude", lambda configured="": None)
    eng = ready_engine()
    try:
        eng.configure({"provider": "claude_code"})
    except RuntimeError:
        pass
    r = eng.test_ai()
    assert r["ok"] is False and r["code"] == "not_installed", r
