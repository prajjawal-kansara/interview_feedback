import threading
from pathlib import Path
from typing import Callable

from app.schemas import Transcript
from app.services import storage
from app.services.audio import extract_audio
from app.services.transcribe import transcribe_audio

_transcribe_lock = threading.Lock()  # one transcription at a time


def process_video(
    job_id: str,
    video_path: Path,
    on_stage: Callable[[str], None] | None = None,
) -> Transcript:
    def stage(name: str) -> None:
        if on_stage:
            on_stage(name)

    wav_path = storage.job_dir(job_id) / "audio.wav"

    stage("extracting_audio")
    extract_audio(video_path, wav_path)

    stage("transcribing")
    with _transcribe_lock:
        transcript = transcribe_audio(wav_path, job_id)

    stage("saving")
    storage.save_transcript(transcript)
    return transcript