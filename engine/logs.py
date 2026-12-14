"""Engine log file for bug reports: what happened and when — never question/answer text, knowledge or keys."""
import logging
import logging.handlers
import re
from pathlib import Path

log = logging.getLogger("meeting_copilot")

# Error texts can quote file paths (with the user name) or, rarely, a key: hide both before anything is written.
SCRUB = [(re.compile(r"(/Users|/home|[A-Za-z]:\\Users)[/\\][^/\\\s'\"]+"), "~"),
         (re.compile(r"\b(sk-[A-Za-z0-9]{0,8})[A-Za-z0-9_\-]{8,}"), r"\1…")]


def scrub(text):
    for pattern, repl in SCRUB:
        text = pattern.sub(repl, text)
    return text


class ScrubbingFormatter(logging.Formatter):
    def format(self, record):
        return scrub(super().format(record))


def setup(log_dir):
    path = Path(log_dir) / "engine.log"
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(ScrubbingFormatter("%(asctime)s %(levelname)s %(message)s"))
    log.handlers[:] = [handler]
    log.setLevel(logging.INFO)
    log.propagate = False
    return path


def tail(log_dir, lines=150):
    """Last lines of the current log (for "Copy diagnostics")."""
    path = Path(log_dir) / "engine.log"
    if not path.exists():
        return ""
    return "\n".join(path.read_text(encoding="utf-8", errors="replace").splitlines()[-lines:])


# Fields of each event that are safe to log (anything else, e.g. question/answer text, is left out).
SAFE_FIELDS = {"state", "code", "cmd", "turn", "tokens", "seconds", "installed", "logged_in", "ok", "attached", "kind"}


def describe(event, fields):
    safe = {k: v for k, v in fields.items() if k in SAFE_FIELDS}
    if event in ("error", "warning") and "message" in fields:
        safe["message"] = str(fields["message"])[:300]
    return f"event {event} {safe}" if safe else f"event {event}"
