import shutil
import subprocess

import pytest

from app.services.audio import AudioError, extract_audio

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def _make_video(path, with_audio: bool):
    cmd = ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=black:s=320x240:d=1"]
    if with_audio:
        cmd += ["-f", "lavfi", "-i", "sine=frequency=440:duration=1"]
    cmd += ["-pix_fmt", "yuv420p", str(path)]
    subprocess.run(cmd, capture_output=True, check=True)


def test_extracts_wav_from_video_with_audio(tmp_path):
    video, wav = tmp_path / "v.mp4", tmp_path / "a.wav"
    _make_video(video, with_audio=True)
    extract_audio(video, wav)
    assert wav.exists() and wav.stat().st_size > 0


def test_rejects_video_without_audio(tmp_path):
    video = tmp_path / "v.mp4"
    _make_video(video, with_audio=False)
    with pytest.raises(AudioError, match="no audio"):
        extract_audio(video, tmp_path / "a.wav")


def test_rejects_non_video_file(tmp_path):
    fake = tmp_path / "fake.mp4"
    fake.write_text("this is not a video")
    with pytest.raises(AudioError):
        extract_audio(fake, tmp_path / "a.wav")