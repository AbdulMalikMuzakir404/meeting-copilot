"""Engine log file for bug reports: what happened and when — never question/answer text, knowledge or keys."""
import logging
import logging.handlers
from pathlib import Path

log = logging.getLogger("meeting_copilot")


def setup(log_dir):
    path = Path(log_dir) / "engine.log"
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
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
