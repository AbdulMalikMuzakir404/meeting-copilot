import io
import subprocess

from engine import attachments
from engine.knowledge import extract


def _make_video(path, seconds=3):
    import imageio_ffmpeg
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i",
                    f"testsrc=size=320x240:rate=10:duration={seconds}", "-f", "lavfi", "-i",
                    f"sine=frequency=440:duration={seconds}", "-shortest", "-pix_fmt", "yuv420p", str(path)], check=True)


def test_attachments_image_video_and_doc(tmp_path):
    from PIL import Image
    Image.new("RGB", (3000, 1000), "red").save(tmp_path / "wide.png")
    _make_video(tmp_path / "clip.mp4")
    (tmp_path / "notes.md").write_text("# Catatan\nisi")
    heard = []
    images, text, labels = attachments.prepare(
        [tmp_path / "wide.png", tmp_path / "clip.mp4", tmp_path / "notes.md", tmp_path / "x.exe"],
        lambda audio: heard.append(len(audio)) or "nada sinus", extract)
    first = Image.open(io.BytesIO(images[0][0]))
    assert images[0][1] == "image/jpeg" and max(first.size) == 1568
    assert 1 < len(images) <= 1 + attachments.MAX_FRAMES and heard and heard[0] > 16000 * 2
    assert "clip.mp4" in text and "nada sinus" in text and "# Catatan" in text
    assert [l["kind"] for l in labels] == ["image", "video", "file", "unsupported"]
