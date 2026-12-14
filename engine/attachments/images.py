"""Images for the model: downscaled and re-encoded so requests stay small."""
import io

MAX_SIDE = 1568


def image_bytes(data, max_side=MAX_SIDE):
    """Downscale and re-encode (JPEG, or PNG when transparent). Returns (bytes, media_type)."""
    from PIL import Image
    im = Image.open(io.BytesIO(data))
    im.thumbnail((max_side, max_side))
    out = io.BytesIO()
    if im.mode in ("RGBA", "LA", "P") and "transparency" in im.info or im.mode in ("RGBA", "LA"):
        im.save(out, "PNG", optimize=True)
        return out.getvalue(), "image/png"
    im.convert("RGB").save(out, "JPEG", quality=85)
    return out.getvalue(), "image/jpeg"
