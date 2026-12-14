"""attachments: files on a typed prompt (images, videos as frames + transcript, documents as text)."""
from .images import image_bytes
from .prepare import IMAGE, VIDEO, kind, prepare
from .video import MAX_FRAMES

__all__ = ["IMAGE", "MAX_FRAMES", "VIDEO", "image_bytes", "kind", "prepare"]
