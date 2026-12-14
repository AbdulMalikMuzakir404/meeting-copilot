import json
import os
import tempfile
import subprocess
import sys

from engine.server.commands import HANDLERS


def run_engine(lines, data_dir=None):
    env = {**os.environ, "MEETING_COPILOT_DATA": str(data_dir or tempfile.mkdtemp())}
    p = subprocess.run([sys.executable, "-m", "engine"], input="".join(json.dumps(l) + "\n" for l in lines),
                       capture_output=True, text=True, timeout=60, env=env)
    return [json.loads(l) for l in p.stdout.splitlines()]


def test_protocol_rejects_unknown_command():
    events = run_engine([{"cmd": "nope"}, {"cmd": "shutdown"}])
    assert events[0]["event"] == "status" and any(e["event"] == "error" and e["cmd"] == "nope" for e in events)


def test_attach_image_reads_the_path_the_app_sends(tmp_path):
    """Regression: the app sends {"cmd":"attach_image","path":...}; the engine used to read image_path only."""
    png = tmp_path / "shot.png"
    png.write_bytes(b"\x89PNG fake")
    events = run_engine([{"cmd": "attach_image", "path": str(png)}, {"cmd": "shutdown"}])
    assert {"event": "image_attached", "attached": True} in events
    assert not any(e["event"] == "error" for e in events)


def test_every_documented_command_is_registered():
    expected = {"configure", "learn", "ask", "ask_wav", "claude_status", "claude_login", "press", "release",
                "attach_image", "clear_image", "cancel"}
    assert expected <= set(HANDLERS)


def test_log_file_never_contains_keys_or_question_text(tmp_path):
    secret, question = "sk-ant-api03-SECRETSECRET", "What is my secret plan XYZZY?"
    run_engine([{"cmd": "configure", "settings": {"provider": "anthropic"}, "keys": {"anthropic": secret}},
                {"cmd": "ask", "text": question}, {"cmd": "diagnostics"}, {"cmd": "shutdown"}], tmp_path)
    log = (tmp_path / "logs" / "engine.log").read_text()
    assert "command configure" in log and "command ask" in log
    assert secret not in log and "XYZZY" not in log


def test_diagnostics_returns_log_tail(tmp_path):
    events = run_engine([{"cmd": "nope"}, {"cmd": "diagnostics"}, {"cmd": "shutdown"}], tmp_path)
    diag = next(e for e in events if e["event"] == "diagnostics")
    assert "command nope" in diag["log"] and "engine start" in diag["log"]
    err = next(e for e in events if e["event"] == "error")
    assert err["code"] == "unknown"


def test_log_scrubs_paths_and_keys(tmp_path):
    from engine import logs
    logs.setup(tmp_path)
    try:
        raise RuntimeError("cannot read /Users/jane.doe/Documents/secret plan.docx with key sk-ant-api03-ABCDEFGHIJKLMNOP")
    except RuntimeError:
        logs.log.exception("job failed")
    logs.log.info(r"C:\Users\jane\notes.md")
    text = (tmp_path / "engine.log").read_text()
    assert "jane" not in text and "ABCDEFGHIJKLMNOP" not in text
    assert "~/Documents/secret plan.docx" in text and "sk-ant…" in text



def test_a_rejected_ask_does_not_cancel_the_running_answer():
    from engine.server.commands import HANDLERS
    from tests.unit.test_session import ready_engine
    eng = ready_engine()
    turn = eng.assistant.conversation.next_turn()
    try:
        HANDLERS["ask"][0](eng, {"cmd": "ask", "attachments": "not-a-list"}, lambda *a, **k: None)
    except ValueError:
        pass
    assert eng.assistant.conversation.is_current(turn)


def test_clicking_log_in_again_restarts_the_login(tmp_path, monkeypatch):
    import sys
    import threading
    import time
    from engine.ai.providers import claude_code
    fake = tmp_path / "claude"
    fake.write_text(f"#!{sys.executable}\nimport sys, time\nif sys.argv[1:3] == ['auth', 'login']:\n    time.sleep(30)\n"
                    "print('{\"loggedIn\": false}')\n")
    fake.chmod(0o755)
    monkeypatch.setattr(claude_code, "find_claude", lambda configured="": str(fake))
    t = threading.Thread(target=claude_code.login, daemon=True)
    t.start()
    time.sleep(0.5)
    first = claude_code._login_proc
    t2 = threading.Thread(target=claude_code.login, daemon=True)
    t2.start()
    time.sleep(0.5)
    assert first.poll() is not None, "the abandoned login was stopped"
    assert claude_code._login_proc is not first and claude_code._login_proc.poll() is None
    claude_code._login_proc.terminate()
    t.join(5), t2.join(5)


def test_keychain_errors_are_reported():
    from engine.server.commands import HANDLERS
    from tests.unit.test_session import ready_engine
    events = []
    try:  # the provider itself may not be buildable on this machine (no Claude Code on CI): irrelevant here
        HANDLERS["configure"][0](ready_engine(), {"settings": {}, "keychain_error": "anthropic: locked"},
                                 lambda e, **f: events.append((e, f)))
    except RuntimeError:
        pass
    assert ("warning", "keychain") in [(e, f.get("code")) for e, f in events]
