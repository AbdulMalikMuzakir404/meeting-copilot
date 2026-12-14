import json
import subprocess
import sys

from engine.server.commands import HANDLERS


def run_engine(lines):
    p = subprocess.run([sys.executable, "-m", "engine"], input="".join(json.dumps(l) + "\n" for l in lines),
                       capture_output=True, text=True, timeout=60)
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
