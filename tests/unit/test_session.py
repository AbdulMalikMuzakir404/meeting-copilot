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
