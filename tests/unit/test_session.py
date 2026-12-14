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



def test_holding_the_key_during_an_answer_keeps_showing_recording():
    events = []
    eng = ready_engine(events)
    seen = []

    def ask(system, user, images=None, on_delta=None, max_tokens=0, advise=False):
        eng.live.press()                      # the user starts holding while this answer streams
        seen.append([f["state"] for e, f in events if e == "status"][-1])
        on_delta("x")
        return "answer", eng.assistant.provider.__class__().ask("s", "u")[1]
    eng.assistant.provider.ask = ask
    eng.assistant.answer("first")
    states = [f["state"] for e, f in events if e == "status"]
    assert seen == ["recording"] and states[-1] == "recording", states  # the answer's "ready" did not take over


def test_typing_while_an_answer_streams_shows_processing_not_ready():
    events = []
    eng = ready_engine(events)
    eng.assistant.answering = True
    eng.live.on_key(61, True)
    eng.live.on_key(14, None)
    assert events[-1][1]["state"] == "processing"


def test_esc_returns_to_ready_only_when_a_question_was_running():
    events = []
    eng = ready_engine(events)
    eng.stop_answers()
    assert not [e for e, _ in events if e == "status"], "nothing was running: no status change"
    eng.pending = 1
    eng.stop_answers()
    assert events[-1][1]["state"] == "ready"


def test_knowledge_too_large_is_refused_before_the_ai_call(tmp_path, monkeypatch):
    from engine import engine as engine_mod
    from engine.errors import classify
    monkeypatch.setenv("MEETING_COPILOT_DATA", str(tmp_path / "data"))
    monkeypatch.setattr(engine_mod, "MAX_KNOWLEDGE_TOKENS", 100)
    (tmp_path / "big.md").write_text("word " * 1000)
    eng = Engine(lambda e, **f: None)
    eng.settings = Settings(knowledge=[str(tmp_path / "big.md")])
    eng.assistant.provider = fake = FakeProvider()
    try:
        eng.learn()
        raise AssertionError("should refuse")
    except RuntimeError as e:
        assert classify(e) == "knowledge_too_large"
    assert fake.calls == []



def test_a_stale_typed_question_leaves_the_screenshot_for_the_next_one():
    eng = ready_engine()
    eng.live.attach_image(b"png")
    ticket = eng.assistant.conversation.ticket()
    eng.cancel()                                     # question A was replaced before it ran
    assert eng.ask_typed("A", ticket=ticket) is None
    assert eng.live.image is not None, "the stale job must not take the screenshot"
    eng.ask_typed("B", ticket=eng.assistant.conversation.ticket())
    assert eng.assistant.provider.calls[-1][2] == [(b"png", "image/png")]


def test_ticket_check_and_new_turn_are_one_step():
    from engine.session.conversation import Conversation
    c = Conversation()
    t = c.ticket()
    assert c.begin(t) == 1 and c.begin(t) is None and c.begin(None) == 2


def test_learning_is_announced_before_reading_and_blocks_hold_to_talk(tmp_path, monkeypatch):
    monkeypatch.setenv("MEETING_COPILOT_DATA", str(tmp_path / "data"))
    (tmp_path / "k.md").write_text("facts")
    events, during = [], []
    eng = Engine(lambda e, **f: events.append((e, f)))
    eng.settings = Settings(knowledge=[str(tmp_path / "k.md")])
    eng.assistant.system = "old notes"               # studying again while an older study is loaded
    fake = FakeProvider()

    def ask(*a, **k):
        during.append(eng.live.can_listen())
        return fake.ask(*a, **k)
    eng.assistant.provider = type("P", (), {"ask": staticmethod(ask)})()
    eng.learn(relearn=True)
    first = [f["state"] for e, f in events if e == "status"][0]
    assert first == "learning" and during == [False] and eng.live.can_listen()



def test_after_esc_a_tap_does_not_bring_back_answering():
    events = []
    eng = ready_engine(events)
    a = eng.assistant
    a.answering, a.answer_turn = True, a.conversation.next_turn()   # an answer is thinking (no chunk yet)
    eng.cancel()                                                       # Esc
    eng.live.press()
    eng.live.release()                                                 # a tap
    assert events[-1][1]["state"] == "ready"


def test_esc_during_a_study_keeps_the_study_status():
    events = []
    eng = ready_engine(events)
    eng.pending, eng.learning = 1, True    # a typed question waits behind a running study
    eng.stop_answers()
    assert not [e for e, _ in events if e == "status"]


def test_screenshot_is_kept_when_the_question_goes_stale_while_preparing(tmp_path):
    eng = ready_engine()
    eng.live.attach_image(b"png")
    (tmp_path / "n.md").write_text("x")
    ticket = eng.assistant.conversation.ticket()
    import engine.session.assistant as mod
    real = mod.prepare

    def slow_prepare(*a, **k):
        eng.cancel()        # a newer question arrives while attachments are prepared
        return real(*a, **k)
    mod.prepare = slow_prepare
    try:
        assert eng.ask_typed("q", [str(tmp_path / "n.md")], ticket) is None
    finally:
        mod.prepare = real
    assert eng.live.image is not None



def test_learning_lasts_until_the_speech_model_is_loaded(tmp_path, monkeypatch):
    monkeypatch.setenv("MEETING_COPILOT_DATA", str(tmp_path / "data"))
    eng = ready_engine()
    eng.settings = Settings(knowledge=[])
    seen = []
    eng.assistant.stt.warm_up = lambda: seen.append((eng.learning, eng.live.can_listen()))
    eng.pending = 1
    eng.get_ready(capture=False)
    assert seen == [(True, False)] and eng.learning is False
