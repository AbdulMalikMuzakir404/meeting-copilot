"""JSON lines transport: one command per stdin line, one event per stdout line. Thread-safe emit."""
import json
import sys
import threading

_out_lock = threading.Lock()


def emit(event, **fields):
    with _out_lock:
        sys.stdout.write(json.dumps({"event": event, **fields}, ensure_ascii=False) + "\n")
        sys.stdout.flush()


def read_commands(stream=None):
    """Yields (cmd, message) for each line; a bad line yields (None, {"error": ...})."""
    for line in stream or sys.stdin:
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            yield None, {"error": "invalid JSON command"}
            continue
        if not isinstance(msg, dict) or not isinstance(msg.get("cmd"), str):
            yield None, {"error": "a command must be a JSON object with a string \"cmd\""}
            continue
        yield msg["cmd"], msg
