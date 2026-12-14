"""server: the engine's transport. Reads JSON commands, dispatches them, writes JSON events.
This is the only layer that knows about stdin/stdout; it talks to the Engine facade only."""
import platform
import sys

from .. import events as ev
from .. import logs
from ..config import data_dir
from ..engine import Engine
from ..errors import classify
from .commands import HANDLERS
from .protocol import emit, read_commands
from .worker import Worker


def logged_emit(event, **fields):
    if event != ev.ANSWER_DELTA:  # one line per streamed chunk would flood the log
        logs.log.info(logs.describe(event, fields))
    emit(event, **fields)


def main():
    logs.setup(data_dir() / "logs")
    logs.log.info("engine start: python %s, %s %s", platform.python_version(), sys.platform, platform.machine())
    emit = logged_emit
    worker = Worker(emit)
    engine = Engine(emit, submit=lambda fn: worker.submit(fn, "answer"))
    emit(ev.STATUS, state=ev.STARTING, text="Engine started")
    for cmd, msg in read_commands():
        if cmd is None:
            emit(ev.ERROR, message=msg.get("error", "bad command"), cmd=None)
            continue
        logs.log.info("command %s", cmd)
        if cmd == "shutdown":
            break
        if cmd not in HANDLERS:
            emit(ev.ERROR, message=f"unknown command {cmd!r}", code="unknown", cmd=cmd)
            continue
        fn, background, merge = HANDLERS[cmd]
        if merge:
            if not worker.submit_once(cmd, msg, lambda m, fn=fn: fn(engine, m, emit), merge):
                logs.log.info("command %s merged into the queued one", cmd)
        elif background:
            worker.submit(lambda fn=fn, msg=msg: fn(engine, msg, emit), cmd)
        else:
            try:
                fn(engine, msg, emit)
            except Exception as e:  # a bad command must never stop the engine
                logs.log.exception("command %s failed", cmd)
                emit(ev.ERROR, message=str(e), code=classify(e), cmd=cmd)
    logs.log.info("engine stop")
    engine.stop()
