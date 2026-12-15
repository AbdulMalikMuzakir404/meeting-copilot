"""Command registry: each protocol command maps to one small handler. To add a command, add a function
decorated with @command("name") (background=True for anything slow) and document it in ARCHITECTURE.md."""
import threading
from pathlib import Path

from .. import events as ev
from ..errors import classify

HANDLERS = {}  # name -> (fn(engine, msg, emit), background, merge or None)
MAX_IMAGE_BYTES = 30 * 1024 * 1024


def command(name, background=False, merge=None):
    """merge(waiting_msg, new_msg): repeated requests while one is still queued are folded into it."""
    def register(fn):
        HANDLERS[name] = (fn, background, merge)
        return fn
    return register


def checked_file(path, max_bytes):
    """A path the UI sent: must be an existing regular file of sane size (not a folder, device or huge file)."""
    p = Path(str(path)).expanduser()
    if not p.is_file():
        raise ValueError(f"Not a file: {p.name or path}")
    if p.stat().st_size > max_bytes:
        raise ValueError(f"{p.name} is too large ({p.stat().st_size // 1_000_000} MB)")
    return p


def _image(msg):
    """Screenshot bytes, read when the command arrives (the file may be replaced later)."""
    path = msg.get("path") or msg.get("image_path")
    return checked_file(path, MAX_IMAGE_BYTES).read_bytes() if path else None


def _merge_learn(new, older):
    """The newer learn request keeps its own fields; "study again" from any merged request still counts."""
    new["relearn"] = bool(new.get("relearn") or older.get("relearn"))


@command("configure", background=True)  # in order with learn/answers: never swaps settings mid-study
def configure(engine, msg, emit):
    if msg.get("keychain_error"):
        emit(ev.WARNING, code="keychain", message=f"Could not read an API key from the keychain: {msg['keychain_error']}")
    engine.configure(msg.get("settings"), msg.get("keys"))


@command("learn", background=True, merge=_merge_learn)
def learn(engine, msg, emit):
    engine.get_ready(msg.get("relearn", False), msg.get("capture", True))
    emit(ev.STATUS, state=ev.READY, text="Ready")


@command("ask")
def ask(engine, msg, emit):
    text, files = str(msg.get("text") or ""), msg.get("attachments") or []
    if not isinstance(files, list):  # validate first: a rejected command must not cancel the running answer
        raise ValueError("attachments must be a list of paths")
    engine.cancel()
    ticket = engine.assistant.conversation.ticket()
    engine.submit_question(lambda: engine.ask_typed(text, files, ticket))


@command("ask_wav")
def ask_wav(engine, msg, emit):
    path, png = checked_file(msg["path"], 200 * 1024 * 1024), _image({"path": msg.get("image_path")})
    engine.cancel()
    ticket = engine.assistant.conversation.ticket()
    engine.submit_question(lambda: engine.answer_wav(path, png, ticket))


@command("claude_status", background=True)
def claude_status(engine, msg, emit):
    emit(ev.CLAUDE_STATUS, **engine.claude_status())


@command("claude_login")
def claude_login(engine, msg, emit):
    """The browser login can take minutes: run it on its own thread so answers and settings are not blocked.
    Clicking again restarts the login (the provider stops the previous CLI process)."""
    def run():
        try:
            emit(ev.CLAUDE_STATUS, **engine.claude_login())
        except Exception as e:
            emit(ev.ERROR, message=str(e), code=classify(e), cmd="claude_login")
    threading.Thread(target=run, daemon=True).start()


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
    engine.stop_answers()


@command("test_ai", background=True)
def test_ai(engine, msg, emit):
    emit(ev.AI_TEST, **engine.test_ai())


@command("diagnostics")
def diagnostics(engine, msg, emit):
    emit(ev.DIAGNOSTICS, log=engine.diagnostics_log())


@command("meeting_start")
def meeting_start(engine, msg, emit):
    engine.meeting_start(msg.get("folder"))  # folder: tests only; normally the meetings folder setting


@command("meeting_stop")
def meeting_stop(engine, msg, emit):
    engine.meeting_stop()


@command("meeting_status")
def meeting_status(engine, msg, emit):
    engine.meeting_status()


@command("meetings_list")
def meetings_list(engine, msg, emit):
    emit(ev.MEETINGS, meetings=engine.meetings())


@command("sessions_list")
def sessions_list(engine, msg, emit):
    engine.sessions.emit_list()


@command("session_get")
def session_get(engine, msg, emit):
    emit(ev.SESSION, session=engine.sessions.get(msg.get("id")))


@command("session_new")
def session_new(engine, msg, emit):
    engine.new_session()


@command("session_resume")
def session_resume(engine, msg, emit):
    engine.resume_session(msg.get("id"))


@command("session_delete")
def session_delete(engine, msg, emit):
    engine.delete_session(msg.get("id"))


@command("meeting_test_feed", background=True)
def meeting_test_feed(engine, msg, emit):
    """Tests only (MEETING_COPILOT_TEST=1): play WAV files into the recorder instead of real audio devices."""
    import os
    if os.environ.get("MEETING_COPILOT_TEST") != "1":
        raise RuntimeError("meeting_test_feed is only available in tests")
    engine.meeting_test_feed({k: checked_file(v, 500 * 1024 * 1024) for k, v in msg.get("feeds", {}).items()})
