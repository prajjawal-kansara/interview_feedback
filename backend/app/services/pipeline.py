from pathlib import Path

from app.schemas import Transcript
from app.services import storage
from app.services.audio import extract_audio
from app.services.transcribe import transcribe_audio


def process_video(job_id: str, video_path: Path) -> Transcript:
    wav_path = storage.job_dir(job_id) / "audio.wav"
    extract_audio(video_path, wav_path)
    transcript = transcribe_audio(wav_path, job_id)
    storage.save_transcript(transcript)
    return transcript