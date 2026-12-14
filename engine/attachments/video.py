"""Videos: models cannot watch video, so we send evenly spaced frames + a transcript of the audio track.
Uses the static ffmpeg shipped by imageio-ffmpeg (macOS and Windows)."""
import subprocess
import tempfile
from pathlib import Path

import numpy as np

MAX_FRAMES, MAX_AUDIO_S = 8, 600


def _ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def video_parts(path, transcribe):
    """Up to MAX_FRAMES evenly spaced frames + the transcript of the audio track. Returns (images, duration, text)."""
    import imageio_ffmpeg
    _, duration = imageio_ffmpeg.count_frames_and_secs(str(path))
    n = MAX_FRAMES if duration >= MAX_FRAMES else max(1, int(duration))
    with tempfile.TemporaryDirectory() as d:
        subprocess.run([_ffmpeg(), "-v", "error", "-i", str(path), "-vf", f"fps={n}/{max(duration, 0.1)},scale=1024:-2",
                        "-frames:v", str(n), f"{d}/f%02d.jpg"], check=True, capture_output=True,
                       stdin=subprocess.DEVNULL)
        frames = [(p.read_bytes(), "image/jpeg") for p in sorted(Path(d).glob("f*.jpg"))]
    pcm = subprocess.run([_ffmpeg(), "-v", "error", "-i", str(path), "-t", str(MAX_AUDIO_S), "-vn", "-ac", "1",
                          "-ar", "16000", "-f", "f32le", "-"], capture_output=True, stdin=subprocess.DEVNULL).stdout
    audio = np.frombuffer(pcm, np.float32)
    text = transcribe(audio) if len(audio) else ""
    return frames, duration, text
