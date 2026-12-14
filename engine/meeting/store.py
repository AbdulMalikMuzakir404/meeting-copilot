"""One folder per meeting: transcript.md (written live), audio, summary, follow-up and meta.json.
Nothing is lost on a crash: the transcript and raw audio are appended as the meeting goes, and a folder whose
meta.json still says "recording" is finished on the next launch."""
import datetime as dt
import json
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np

LABELS = {"en": {"me": "Me", "others": "Others"}, "id": {"me": "Saya", "others": "Peserta"}}


def clock(seconds):
    s = int(seconds)
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def safe_title(title, limit=60):
    t = re.sub(r'[\\/:*?"<>|\n\r\t]+', " ", title or "").strip(" .")
    return re.sub(r"\s+", " ", t)[:limit].strip() or "Meeting"


class MeetingStore:
    def __init__(self, folder):
        self.folder = Path(folder)

    # -- creating --------------------------------------------------------------------
    @classmethod
    def create(cls, root, started=None, lang="en"):
        started = started or dt.datetime.now()
        root = Path(root).expanduser()
        base = f"{started:%Y-%m-%d %H.%M} – Meeting"
        folder, n = root / base, 2
        while folder.exists():
            folder, n = root / f"{base} ({n})", n + 1
        folder.mkdir(parents=True)
        store = cls(folder)
        store.write_meta(status="recording", started=started.isoformat(timespec="seconds"), lang=lang)
        (folder / "transcript.md").write_text(f"# Transcript\n\n_{started:%A %d %B %Y, %H:%M}_\n\n", encoding="utf-8")
        return store

    # -- during the meeting -----------------------------------------------------------
    def append_line(self, speaker, start, text, end=None):
        lang = self.meta().get("lang", "en")
        label = LABELS.get(lang, LABELS["en"])[speaker]
        with open(self.folder / "transcript.md", "a", encoding="utf-8") as f:
            f.write(f"[{clock(start)}] **{label}:** {text.strip()}\n\n")
        with open(self.folder / "lines.jsonl", "a", encoding="utf-8") as f:  # machine-readable twin for summaries
            f.write(json.dumps({"speaker": speaker, "start": start, "end": end if end is not None else start,
                                "text": text.strip()}, ensure_ascii=False) + "\n")

    def append_audio(self, speaker, chunk):
        with open(self.folder / f"{speaker}.pcm", "ab") as f:
            f.write(np.asarray(chunk, np.float32).tobytes())

    def append_qa(self, question, answer):
        with open(self.folder / "qa.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"q": question, "a": answer}, ensure_ascii=False) + "\n")

    # -- reading -----------------------------------------------------------------------
    def meta(self):
        p = self.folder / "meta.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    def write_meta(self, **fields):
        m = {**self.meta(), **fields}
        (self.folder / "meta.json").write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
        return m

    def lines(self):
        """Transcript lines in time order ("me" lines are written a few seconds late, after the echo check)."""
        p = self.folder / "lines.jsonl"
        if not p.exists():
            return []
        rows = [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
        return sorted(rows, key=lambda x: x["start"])

    def reset_lines(self):
        """Start the transcript over (it is about to be rebuilt from the raw audio)."""
        (self.folder / "lines.jsonl").unlink(missing_ok=True)
        started = dt.datetime.fromisoformat(self.meta()["started"])
        (self.folder / "transcript.md").write_text(f"# Transcript\n\n_{started:%A %d %B %Y, %H:%M}_\n\n",
                                                   encoding="utf-8")

    def rewrite_transcript(self):
        """transcript.md in time order (during the meeting it is appended as lines arrive)."""
        lang = self.meta().get("lang", "en")
        labels = LABELS.get(lang, LABELS["en"])
        started = dt.datetime.fromisoformat(self.meta()["started"])
        body = "".join(f"[{clock(x['start'])}] **{labels[x['speaker']]}:** {x['text']}\n\n" for x in self.lines())
        (self.folder / "transcript.md").write_text(f"# Transcript\n\n_{started:%A %d %B %Y, %H:%M}_\n\n{body}",
                                                   encoding="utf-8")

    def qa(self):
        p = self.folder / "qa.jsonl"
        return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()] if p.exists() else []

    def transcript_text(self):
        lang = self.meta().get("lang", "en")
        labels = LABELS.get(lang, LABELS["en"])
        return "\n".join(f"[{clock(x['start'])}] {labels[x['speaker']]}: {x['text']}" for x in self.lines())

    # -- finishing -----------------------------------------------------------------------
    def encode_audio(self, ffmpeg):
        """me.pcm + others.pcm -> stereo audio.m4a (left = me, right = others); the raw files are removed."""
        me, others = self.folder / "me.pcm", self.folder / "others.pcm"
        present = [p for p in (me, others) if p.exists() and p.stat().st_size > 0]
        if not present:
            return None
        out = self.folder / "audio.m4a"
        if len(present) == 2:
            cmd = [ffmpeg, "-nostdin", "-v", "error", "-y", "-f", "f32le", "-ar", "16000", "-ac", "1", "-i", str(me),
                   "-f", "f32le", "-ar", "16000", "-ac", "1", "-i", str(others), "-filter_complex",
                   "[0:a]apad[a0];[1:a]apad[a1];[a0][a1]amerge=inputs=2,atrim=end=" +
                   str(max(me.stat().st_size, others.stat().st_size) / 4 / 16000) + "[a]",
                   "-map", "[a]", "-c:a", "aac", "-b:a", "64k", str(out)]
        else:
            cmd = [ffmpeg, "-nostdin", "-v", "error", "-y", "-f", "f32le", "-ar", "16000", "-ac", "1", "-i",
                   str(present[0]), "-c:a", "aac", "-b:a", "48k", str(out)]
        subprocess.run(cmd, check=True, capture_output=True, stdin=subprocess.DEVNULL)
        for p in present:
            p.unlink()
        return out

    def discard_audio(self):
        for p in ("me.pcm", "others.pcm"):
            (self.folder / p).unlink(missing_ok=True)

    def finish(self, title, summary_md, follow_up_md=None, stats=None, ended=None):
        """Write the results and give the folder its real title. Returns the final folder."""
        ended = ended or dt.datetime.now()
        started = dt.datetime.fromisoformat(self.meta()["started"])
        (self.folder / "summary.md").write_text(summary_md, encoding="utf-8")
        if follow_up_md:
            (self.folder / "follow-up.md").write_text(follow_up_md, encoding="utf-8")
        self.write_meta(status="saved", title=title, ended=ended.isoformat(timespec="seconds"),
                        duration=round((ended - started).total_seconds()), stats=stats or {})
        target = self.folder.with_name(f"{started:%Y-%m-%d %H.%M} – {safe_title(title)}")
        if target != self.folder and not target.exists():
            shutil.move(str(self.folder), str(target))
            self.folder = target
        return self.folder


def _meetings(root):
    root = Path(root).expanduser()
    if not root.is_dir():
        return []
    out = []
    for d in root.iterdir():
        meta = d / "meta.json"
        if d.is_dir() and meta.exists():
            try:
                out.append((d, json.loads(meta.read_text(encoding="utf-8"))))
            except ValueError:
                continue
    return sorted(out, key=lambda x: x[1].get("started", ""), reverse=True)


def list_meetings(root):
    """Saved meetings, newest first: [{title, started, duration, path, summary}]."""
    return [{"title": m.get("title") or d.name, "started": m.get("started"), "duration": m.get("duration"),
             "path": str(d), "summary": str(d / "summary.md") if (d / "summary.md").exists() else None,
             "status": m.get("status")} for d, m in _meetings(root)]


def unfinished_meetings(root):
    """Meetings still marked as recording (the app was quit or crashed): to be finished now."""
    return [MeetingStore(d) for d, m in _meetings(root) if m.get("status") in ("recording", "finalizing")]
