"""Claude through the user's logged-in Claude Code CLI: uses their Claude Pro/Max subscription, no API key, no
extra cost. Streams via `claude -p` stream-json; tools, hooks, plugins and MCP are switched off (--safe-mode)."""
import base64
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from ..base import Cancelled, Usage

# A request with no output for this long is considered hung and is stopped (override for tests).
SILENCE_TIMEOUT = float(os.environ.get("MEETING_COPILOT_AI_TIMEOUT", "120"))

# Env vars that would make Claude Code bill an API key instead of the subscription login.
API_ENV = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")


def find_claude(configured=""):
    """GUI apps don't get the shell PATH, so also look where installers put the CLI."""
    if configured and Path(configured).expanduser().is_file():
        return str(Path(configured).expanduser())
    found = shutil.which("claude")
    if found:
        return found
    home = Path.home()
    if sys.platform == "win32":
        cands = [Path(os.environ.get("APPDATA", "")) / "npm" / "claude.cmd", home / ".local" / "bin" / "claude.exe"]
    else:
        cands = [Path(p) for p in ("/opt/homebrew/bin/claude", "/usr/local/bin/claude")]
        cands += [home / ".local/bin/claude", home / ".claude/local/claude"]
        cands += [Path(p) for p in sorted(glob.glob(str(home / ".nvm/versions/node/*/bin/claude")), reverse=True)]
    return next((str(c) for c in cands if c.is_file()), None)


def child_env():
    return {k: v for k, v in os.environ.items() if k not in API_ENV}


def status(configured=""):
    """{installed, path, logged_in, subscription, auth_method, email} from `claude auth status --json`."""
    path = find_claude(configured)
    out = {"installed": bool(path), "path": path, "logged_in": False, "subscription": None,
           "auth_method": None, "email": None}
    if path:
        try:
            r = subprocess.run([path, "auth", "status", "--json"], capture_output=True, text=True, timeout=30,
                               env=child_env())
            d = json.loads(r.stdout or "{}")
            out.update(logged_in=bool(d.get("loggedIn")), subscription=d.get("subscriptionType"),
                       auth_method=d.get("authMethod"), email=d.get("email"))
        except (subprocess.SubprocessError, ValueError, OSError):
            pass
    return out


def login(configured=""):
    """Starts the subscription login; Claude Code opens the browser and waits until the user finishes."""
    path = find_claude(configured)
    if not path:
        raise RuntimeError("Claude Code is not installed. Install it from https://claude.com/claude-code")
    global _login_proc
    with _login_lock:
        if _login_proc is not None and _login_proc.poll() is None:
            _login_proc.terminate()  # clicked again (e.g. the first browser tab was closed): start over
            try:
                _login_proc.wait(5)  # let it free its local callback port first
            except subprocess.TimeoutExpired:
                _login_proc.kill()
        # never let the CLI read or write the engine's own stdin/stdout (that is the app protocol)
        p = _login_proc = subprocess.Popen([path, "auth", "login", "--claudeai"], env=child_env(),
                                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                           stderr=subprocess.DEVNULL)
    try:
        p.wait(timeout=600)
    except subprocess.TimeoutExpired:
        p.kill()
    return status(configured)


_login_proc, _login_lock = None, threading.Lock()


class ClaudeCodeProvider:
    def __init__(self, model, effort, claude_path=""):
        self.path = find_claude(claude_path)
        if not self.path:
            raise RuntimeError("Claude Code is not installed or not found. Install it, or set its path in Settings.")
        self.model, self.effort = model or "", effort or ""

    def ask(self, system, user, images=None, on_delta=None, max_tokens=16000, advise=False):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as sf:
            sf.write(system)
        cmd = [self.path, "-p", "--safe-mode", "--tools", "", "--system-prompt-file", sf.name,
               "--no-session-persistence", "--input-format", "stream-json", "--output-format", "stream-json",
               "--include-partial-messages", "--verbose"]
        cmd += ["--model", self.model] * bool(self.model) + ["--effort", self.effort] * bool(self.effort)
        content = [{"type": "image", "source": {"type": "base64", "media_type": mt,
                                                "data": base64.b64encode(data).decode()}}
                   for data, mt in images or []] + [{"type": "text", "text": user}]
        try:
            p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 text=True, encoding="utf-8", cwd=tempfile.gettempdir(), env=child_env())
        except OSError:
            os.unlink(sf.name)  # it holds the whole knowledge: never leave it behind
            raise
        last_output, timed_out, done = [time.monotonic()], [False], threading.Event()

        def watchdog():  # kill a request that stays silent too long (network stall, hung CLI)
            while not done.wait(1):
                if time.monotonic() - last_output[0] > SILENCE_TIMEOUT:
                    timed_out[0] = True
                    p.kill()
                    return
        threading.Thread(target=watchdog, daemon=True).start()
        try:
            p.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n")
            p.stdin.close()
            final, error, usage = None, False, {}
            for line in p.stdout:
                last_output[0] = time.monotonic()
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if d.get("type") == "stream_event" and d["event"].get("type") == "content_block_delta":
                    text = d["event"]["delta"].get("text", "")
                    if text and on_delta:
                        on_delta(text)
                elif d.get("type") == "result":
                    final, error, usage = d.get("result"), d.get("is_error"), d.get("usage") or {}
            p.wait()
        except Cancelled:
            p.kill()
            raise
        finally:
            done.set()
            os.unlink(sf.name)
        if timed_out[0]:
            raise TimeoutError(f"Claude Code did not respond in {SILENCE_TIMEOUT:.0f} s")
        if p.returncode or error or final is None:
            raise RuntimeError(f"Claude Code failed: {(final or p.stderr.read())[-300:]}")
        return final.strip(), Usage(
            input_tokens=usage.get("input_tokens", 0), output_tokens=usage.get("output_tokens", 0),
            cache_read_tokens=usage.get("cache_read_input_tokens", 0),
            cache_write_tokens=usage.get("cache_creation_input_tokens", 0),
            cost_usd=None, extra={"billing": "subscription"})
