"""server: the engine's transport. Reads JSON commands, dispatches them, writes JSON events.
This is the only layer that knows about stdin/stdout; it talks to the Engine facade only."""
from .. import events as ev
from ..engine import Engine
from .commands import HANDLERS
from .protocol import emit, read_commands
from .worker import Worker


def main():
    worker = Worker(emit)
    engine = Engine(emit, submit=lambda fn: worker.submit(fn, "answer"))
    emit(ev.STATUS, state=ev.STARTING, text="Engine started")
    for cmd, msg in read_commands():
        if cmd is None:
            emit(ev.ERROR, message=msg.get("error", "bad command"), cmd=None)
            continue
        if cmd == "shutdown":
            break
        if cmd not in HANDLERS:
            emit(ev.ERROR, message=f"unknown command {cmd!r}", cmd=cmd)
            continue
        fn, background = HANDLERS[cmd]
        if background:
            worker.submit(lambda fn=fn, msg=msg: fn(engine, msg, emit), cmd)
        else:
            try:
                fn(engine, msg, emit)
            except Exception as e:  # a bad command must never stop the engine
                emit(ev.ERROR, message=str(e), cmd=cmd)
    engine.stop()
