"""Conversation sessions: one per meeting, saved as JSON so they can be read back or continued later.
A session is written only once it has an answer, so empty ones never pile up."""
import json
import os
import re
import threading
from datetime import datetime, timedelta
from pathlib import Path

from .. import events as ev

KEEP = 100  # shortcut: fixed cap on saved sessions, make it a setting if someone asks
ID = re.compile(r"^[0-9T-]{8,40}$")


def _summary(s, active_id):
    return {"id": s["id"], "started": s["started"], "title": s["title"], "count": len(s["qa"]),
            "meeting": s["meeting"], "active": s["id"] == active_id}


class Sessions:
    def __init__(self, root, emit):
        self.root, self.emit = Path(root), emit
        self.lock = threading.Lock()
        self.index = {}  # id -> summary of each saved session
        if self.root.is_dir():
            for p in self.root.glob("*.json"):
                try:
                    s = json.loads(p.read_text(encoding="utf-8"))
                    if ID.fullmatch(str(s["id"])):
                        self.index[s["id"]] = _summary(s, None)
                except (ValueError, KeyError, TypeError, OSError):  # a damaged file must not stop the engine
                    continue
        self.active = None
        self.active = self._fresh(False)

    def _fresh(self, meeting):
        now = datetime.now()
        sid = now.strftime("%Y%m%dT%H%M%S-%f")
        while sid in self.index or (self.active and sid == self.active["id"]):  # unique even within one µs
            now += timedelta(microseconds=1)
            sid = now.strftime("%Y%m%dT%H%M%S-%f")
        return {"id": sid, "started": now.isoformat(timespec="seconds"), "title": "", "meeting": meeting, "qa": []}

    def _path(self, sid):
        if not ID.fullmatch(str(sid)):
            raise ValueError("Invalid session id")
        return self.root / f"{sid}.json"

    # -- changes (each one emits the new list) -------------------------------------------------
    def new(self, meeting=False):
        with self.lock:
            self.active = self._fresh(meeting)
        self.emit_list()

    def record(self, question, answer):
        with self.lock:
            s = self.active
            s["qa"].append({"q": question, "a": answer, "at": datetime.now().isoformat(timespec="seconds")})
            s["title"] = s["title"] or " ".join(question.split())[:60]
            try:  # write then rename: a quit mid-write never leaves a broken file
                self.root.mkdir(parents=True, exist_ok=True)
                tmp = self._path(s["id"]).with_suffix(".tmp")
                tmp.write_text(json.dumps(s, ensure_ascii=False), encoding="utf-8")
                os.replace(tmp, self._path(s["id"]))
            except OSError as e:  # the answer itself still arrives; only saving it failed
                self.emit(ev.WARNING, message=f"This session could not be saved: {e}")
            self.index[s["id"]] = _summary(s, None)
            for old in [o for o in sorted(self.index)[:-KEEP] if o != s["id"]]:
                self.index.pop(old)
                self._path(old).unlink(missing_ok=True)
        self.emit_list()

    def resume(self, sid):
        """Make a saved session the active one; returns its Q&A for the follow-up memory."""
        with self.lock:
            if sid != self.active["id"]:
                try:  # a damaged file fails here, before it becomes the active session
                    s = json.loads(self._path(sid).read_text(encoding="utf-8"))
                    _summary(s, None)
                except (KeyError, TypeError) as e:
                    raise ValueError("This session file is damaged") from e
                self.active = s
            qa = list(self.active["qa"])
        self.emit_list()
        return qa

    def delete(self, sid):
        """Returns True when the active session was deleted (the caller starts a new one)."""
        with self.lock:
            self._path(sid).unlink(missing_ok=True)
            self.index.pop(sid, None)
            was_active = sid == self.active["id"]
        if not was_active:
            self.emit_list()
        return was_active

    # -- reading -----------------------------------------------------------------------------------
    def list(self):
        with self.lock:
            a = self.active
            items = {**self.index, a["id"]: _summary(a, None)}
            return [{**s, "active": s["id"] == a["id"]} for _, s in sorted(items.items(), reverse=True)]

    def get(self, sid):
        with self.lock:
            if sid == self.active["id"]:
                return json.loads(json.dumps(self.active))
            return json.loads(self._path(sid).read_text(encoding="utf-8"))

    def emit_list(self):
        self.emit(ev.SESSIONS, sessions=self.list(), active=self.active["id"])
