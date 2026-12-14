import json

from engine.ai import prompts
from engine.ai.providers import claude_code

from .fakes import fake_claude


def test_language_rule():
    assert "same language" in prompts.language_rule("same")
    assert "Indonesian" in prompts.language_rule("id")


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
