"""App icon: a speech bubble with a sound wave on the app's dark teal, drawn at 4x and downsampled (anti-aliased).
Run: uv run python packaging/icon/make_icon.py && cd app && bunx tauri icon ../packaging/icon/icon.png"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

S = 4096
OUT = Path(__file__).with_name("icon.png")
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))

# macOS icon grid: rounded square 824/1024 of the canvas, radius ~ 185/1024
pad, r = int(S * 100 / 1024), int(S * 185 / 1024)
box = (pad, pad, S - pad, S - pad)
bg = Image.new("RGBA", (S, S))
top, bottom = (22, 48, 60), (8, 20, 26)
grad = ImageDraw.Draw(bg)
for y in range(S):
    t = y / S
    grad.line([(0, y), (S, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)) + (255,))
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle(box, r, fill=255)
img.paste(bg, (0, 0), mask)

# soft cyan glow behind the bubble
glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
ImageDraw.Draw(glow).ellipse((S * .22, S * .2, S * .78, S * .72), fill=(31, 209, 222, 70))
glow = glow.filter(ImageFilter.GaussianBlur(S * .07))
img = Image.alpha_composite(img, Image.composite(glow, Image.new("RGBA", (S, S)), mask))

d = ImageDraw.Draw(img)
cyan = (31, 209, 222, 255)
# speech bubble (rounded rect + tail)
bx0, by0, bx1, by1 = S * .27, S * .28, S * .73, S * .64
d.rounded_rectangle((bx0, by0, bx1, by1), S * .085, fill=cyan)
d.polygon([(S * .36, by1 - S * .02), (S * .33, S * .75), (S * .47, by1 - S * .02)], fill=cyan)
# sound-wave bars inside the bubble (dark)
ink = (8, 26, 32, 255)
cx, cy, w = S * .5, (by0 + by1) / 2, S * .034
for dx, h in [(-2.6, .07), (-1.3, .15), (0, .22), (1.3, .15), (2.6, .07)]:
    x = cx + dx * w * 1.55
    d.rounded_rectangle((x - w / 2, cy - S * h / 2, x + w / 2, cy + S * h / 2), w / 2, fill=ink)

img.resize((1024, 1024), Image.LANCZOS).save(OUT)
print("wrote", OUT)
