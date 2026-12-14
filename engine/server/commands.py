"""Command registry: each protocol command maps to one small handler. To add a command, add a function
decorated with @command("name") (background=True for anything slow) and document it in ARCHITECTURE.md."""
from pathlib import Path

from .. import events as ev

HANDLERS = {}  # name -> (fn(engine, msg, emit), background)


def command(name, background=False):
    def register(fn):
        HANDLERS[name] = (fn, background)
        return fn
    return register


def _image(msg):
    """Screenshot bytes, read when the command arrives (the file may be replaced later)."""
    path = msg.get("path") or msg.get("image_path")
    return Path(path).read_bytes() if path else None


@command("configure")
def configure(engine, msg, emit):
    engine.configure(msg.get("settings"), msg.get("keys"))


@command("learn", background=True)
def learn(engine, msg, emit):
    engine.learn(msg.get("relearn", False))
    engine.warm_up_stt()
    if msg.get("capture", True):
        engine.start_capture()
    emit(ev.STATUS, state=ev.READY, text="Ready")


@command("ask")
def ask(engine, msg, emit):
    engine.cancel()
    text, files = msg.get("text", ""), msg.get("attachments") or []
    engine.submit(lambda: engine.ask_typed(text, files))


@command("ask_wav")
def ask_wav(engine, msg, emit):
    engine.cancel()
    path, png = msg["path"], _image({"path": msg.get("image_path")})
    engine.submit(lambda: engine.answer_wav(path, png))


@command("claude_status", background=True)
def claude_status(engine, msg, emit):
    emit(ev.CLAUDE_STATUS, **engine.claude_status())


@command("claude_login", background=True)
def claude_login(engine, msg, emit):
    emit(ev.CLAUDE_STATUS, **engine.claude_login())


@command("press")
def press(engine, msg, emit):
    engine.live.press()


@command("release")
def release(engine, msg, emit):
    engine.live.release()


@command("attach_image")
def attach_image(engine, msg, emit):
    png = _image(msg)
    if png is None:
        raise ValueError("attach_image needs a path")
    engine.live.attach_image(png)


@command("clear_image")
def clear_image(engine, msg, emit):
    engine.live.clear_image()


@command("cancel")
def cancel(engine, msg, emit):
    engine.cancel()


@command("test_ai", background=True)
def test_ai(engine, msg, emit):
    emit(ev.AI_TEST, **engine.test_ai())


@command("diagnostics")
def diagnostics(engine, msg, emit):
    emit(ev.DIAGNOSTICS, log=engine.diagnostics_log())
