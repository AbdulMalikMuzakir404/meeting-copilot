import json

from engine.ai import prompts
from engine.ai.providers import claude_code

from .fakes import fake_claude


def test_language_rule():
    assert "language the QUESTION" in prompts.language_rule("same")
    assert "Indonesian" in prompts.language_rule("id")


def test_answer_modes_set_the_register():
    from engine.config import Settings
    formal = prompts.system_prompt("notes", "material", "same", "full", "medium", (), "formal")
    assert "FORMAL" in formal and '"nggak", "bikin", "dibersihin" are fine' not in formal
    assert '"nggak", "bikin", "dibersihin" are fine' in prompts.system_prompt("n", "m", "same")  # default: normal
    for tone, marker in [("informal", "INFORMAL"), ("technical", "TECHNICAL"), ("simple", "SIMPLE"),
                         ("pitch", "PITCH"), ("interview", "INTERVIEW")]:
        assert marker in prompts.general_prompt("same", "low", (), tone)
    assert prompts.instructions("same", tone="bogus") == prompts.instructions("same")  # unknown -> normal
    assert Settings.from_dict({}).tone == "normal" and Settings.from_dict({"tone": "pitch"}).tone == "pitch"
    assert "Answer mode: PITCH" in prompts.user_message("q", [], False, tone="pitch")
    assert "Answer mode" not in prompts.user_message("q", [], False)  # normal: nothing extra
    typed = prompts.user_message("Kenapa pakai WeakMap?", [], False, typed=True)
    assert "unless it asks for another language" in typed  # a typed question keeps its language too


def test_claude_code_provider_uses_subscription_not_api_key(tmp_path, monkeypatch):
    fake, envlog = fake_claude(tmp_path)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-should-not-leak")
    deltas = []
    text, usage = claude_code.ClaudeCodeProvider("claude-haiku-5-5", "low", str(fake)).ask("sys", "q", on_delta=deltas.append)
    assert text == "Halo dunia" and deltas == ["Halo ", "dunia"]
    assert usage.cost_usd is None and usage.cache_read_tokens == 100 and usage.extra["billing"] == "subscription"
    assert envlog.read_text() == "False"  # the API key never reaches Claude Code
    st = claude_code.status(str(fake))
    assert st["installed"] and st["logged_in"] and st["subscription"] == "max"


def test_claude_code_sends_every_image_block(tmp_path):
    seen = tmp_path / "msg.json"
    fake, _ = fake_claude(tmp_path, record_stdin=seen)
    claude_code.ClaudeCodeProvider("", "", str(fake)).ask("sys", "q", images=[(b"a", "image/jpeg"), (b"b", "image/png")])
    content = json.loads(seen.read_text())["message"]["content"]
    assert [c["type"] for c in content] == ["image", "image", "text"] and content[1]["source"]["media_type"] == "image/png"


def test_claude_code_silence_watchdog(tmp_path, monkeypatch):
    """A CLI that never answers is killed and reported as a timeout instead of hanging forever."""
    import pytest
    from engine.errors import classify
    fake = tmp_path / "claude"
    fake.write_text(f"#!{__import__('sys').executable}\nimport time, sys\nsys.stdin.readline()\ntime.sleep(30)\n")
    fake.chmod(0o755)
    monkeypatch.setattr(claude_code, "SILENCE_TIMEOUT", 1.5)
    with pytest.raises(TimeoutError) as e:
        claude_code.ClaudeCodeProvider("", "", str(fake)).ask("sys", "q")
    assert classify(e.value) == "timeout"


def test_anthropic_advisor_request_shape_and_pairing(monkeypatch):
    from engine.ai.providers import anthropic as mod
    sent = {}

    class Stream:
        text_stream = iter(["ok"])

        def __iter__(self):  # raw events (the advisor path): consult result, then the answer
            ev = lambda **k: type("E", (), k)()
            return iter([ev(type="content_block_start", content_block=ev(type="advisor_tool_result")),
                         ev(type="content_block_delta", delta=ev(text="ok"))])

        def __enter__(self): return self
        def __exit__(self, *a): return False

        def get_final_message(self):
            u = type("U", (), {"input_tokens": 1, "output_tokens": 1, "cache_read_input_tokens": 0,
                               "cache_creation_input_tokens": 0})()
            return type("M", (), {"stop_reason": "end_turn", "usage": u,
                                  "content": [type("B", (), {"type": "text", "text": "ok"})()]})()

    class Beta:
        class messages:
            @staticmethod
            def stream(**kw):
                sent.update(kw)
                return Stream()
    p = mod.AnthropicProvider("sk-test", "claude-sonnet-5-5", "low")
    p.client = type("C", (), {"beta": Beta, "messages": Beta.messages})()
    deltas = []
    text, _ = p.ask("sys", "question", advise=True, on_delta=deltas.append)
    assert deltas == ["ok"], "streams after the consult, not at the end"
    assert text == "ok" and mod.ADVISOR_BETA in sent["betas"]
    assert sent["tools"] == [{"type": "advisor_20260301", "name": "advisor", "model": "claude-fable-5-2", "max_uses": 1}]
    assert "consult the advisor" in sent["messages"][0]["content"][-1]["text"]
    sent.clear()
    p.ask("sys", "question")                       # live answers: no advisor
    assert "tools" not in sent
    assert mod.advisor_for("claude-fable-5-2") is None and mod.advisor_for("my-custom-model") is None
