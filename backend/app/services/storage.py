import shutil
import uuid
from pathlib import Path

from app import config
from app.schemas import Transcript


def new_job_id() -> str:
    return uuid.uuid4().hex[:8]


def job_dir(job_id: str) -> Path:
    path = config.DATA_DIR / job_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def create_job_from_file(source: Path) -> tuple[str, Path]:
    """Copy a local video into a new job folder (used by the CLI; Day 3 saves uploads directly)."""
    job_id = new_job_id()
    dest = job_dir(job_id) / f"video{source.suffix.lower()}"
    shutil.copy(source, dest)
    return job_id, dest


def save_transcript(transcript: Transcript) -> Path:
    path = job_dir(transcript.job_id) / "transcript.json"
    path.write_text(transcript.model_dump_json(indent=2), encoding="utf-8")
    return path


def load_transcript(job_id: str) -> Transcript:
    path = job_dir(job_id) / "transcript.json"
    return Transcript.model_validate_json(path.read_text(encoding="utf-8"))