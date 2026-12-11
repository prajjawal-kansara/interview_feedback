import shutil
import subprocess
from pathlib import Path


class AudioError(Exception):
    """Raised for any problem extracting audio. Message is safe to show the user."""


def _require_tool(name: str) -> None:
    if shutil.which(name) is None:
        raise AudioError(f"{name} is not installed or not on PATH")


def has_audio_stream(video_path: Path) -> bool:
    _require_tool("ffprobe")
    result = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-select_streams", "a",
            "-show_entries", "stream=codec_type",
            "-of", "csv=p=0",
            str(video_path),
        ],
        capture_output=True, text=True, timeout=60,
    )
    if result.returncode != 0:
        raise AudioError("Could not read this file. It may be corrupt or not a video.")
    return "audio" in result.stdout


def extract_audio(video_path: Path, wav_path: Path) -> Path:
    """Extract mono 16 kHz WAV from a video. Raises AudioError on failure."""
    _require_tool("ffmpeg")
    if not video_path.exists():
        raise AudioError("Video file not found.")
    if not has_audio_stream(video_path):
        raise AudioError("This video has no audio track.")

    result = subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(video_path),
            "-vn", "-ac", "1", "-ar", "16000",
            str(wav_path),
        ],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600,
    )
    if result.returncode != 0 or not wav_path.exists():
        raise AudioError(f"Audio extraction failed: {result.stderr[-300:]}")
    return wav_path