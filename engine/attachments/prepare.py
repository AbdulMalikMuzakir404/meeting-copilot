"""Turn the files attached to a typed prompt into model input: images, extra text and labels for the UI.
Speech (`transcribe`) and document conversion (`extract`) are injected, so this module depends on neither
the speech nor the knowledge module."""
from pathlib import Path

from .documents import DOC, document_text
from .images import image_bytes
from .video import video_parts

IMAGE = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
VIDEO = {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi"}
MAX_IMAGES = 8
MAX_BYTES = {"image": 30_000_000, "video": 2_000_000_000, "file": 100_000_000}


def kind(path):
    s = Path(path).suffix.lower()
    return "image" if s in IMAGE else "video" if s in VIDEO else "file" if s in DOC else None


def prepare(paths, transcribe, extract):
    """-> (images [(bytes, media_type)], extra_text, labels [{name, kind, problem?}]).
    Files that are unsupported, missing, too large or unreadable are labelled with a `problem` and not sent;
    the other attachments still go through."""
    images, texts, labels = [], [], []
    for p in map(Path, paths):
        k = kind(p)
        label = {"name": p.name, "kind": k or "unsupported"}
        labels.append(label)
        if k is None:
            label["problem"] = "unsupported"
            continue
        if not p.is_file():
            label["problem"] = "missing"
            continue
        if p.stat().st_size > MAX_BYTES[k]:
            label["problem"] = "too_large"
            continue
        try:
            if k == "image":
                images.append(image_bytes(p.read_bytes()))
            elif k == "video":
                frames, dur, transcript = video_parts(p, transcribe)
                images += frames
                texts.append(f"Video {p.name} ({dur:.0f} s): {len(frames)} evenly spaced frames are attached as "
                             f"images, in order. Transcript of its audio: {transcript or '(no speech)'}")
            else:
                texts.append(document_text(p, extract))
        except Exception:  # a broken file must not sink the whole question
            label["problem"] = "unreadable"
    if len(images) > MAX_IMAGES * 2:  # keep requests sane: drop the excess frames/images
        images = images[: MAX_IMAGES * 2]
    return images, "\n\n".join(texts), labels
