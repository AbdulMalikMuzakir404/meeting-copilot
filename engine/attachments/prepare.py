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


def kind(path):
    s = Path(path).suffix.lower()
    return "image" if s in IMAGE else "video" if s in VIDEO else "file" if s in DOC else None


def prepare(paths, transcribe, extract):
    """-> (images [(bytes, media_type)], extra_text, labels [{name, kind}]). Unsupported files are reported, not sent."""
    images, texts, labels = [], [], []
    for p in map(Path, paths):
        k = kind(p)
        labels.append({"name": p.name, "kind": k or "unsupported"})
        if k == "image":
            images.append(image_bytes(p.read_bytes()))
        elif k == "video":
            frames, dur, transcript = video_parts(p, transcribe)
            images += frames
            texts.append(f"Video {p.name} ({dur:.0f} s): {len(frames)} evenly spaced frames are attached as images, "
                         f"in order. Transcript of its audio: {transcript or '(no speech)'}")
        elif k == "file":
            texts.append(document_text(p, extract))
    if len(images) > MAX_IMAGES * 2:  # keep requests sane: drop the excess frames/images
        images = images[: MAX_IMAGES * 2]
    return images, "\n\n".join(texts), labels
