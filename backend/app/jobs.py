import json
import logging
import os
import threading
import time
from pathlib import Path

from app import config
from app.schemas import JobStatus
from app.services import storage
from app.services.audio import AudioError
from app.services.pipeline import process_video
from app.services.transcribe import TranscriptionError

logger = logging.getLogger(__name__)
_status_lock = threading.Lock()


def _status_path(job_id: str) -> Path:
    return storage.job_dir(job_id) / "status.json"


def write_status(job_id: str, **changes) -> JobStatus:
    """Merge changes into status.json. Written atomically so pollers never read a half-written file."""
    with _status_lock:
        path = _status_path(job_id)
        now = time.time()
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
        else:
            data = {"job_id": job_id, "created_at": now}
        data.update(changes)
        data["updated_at"] = now
        status = JobStatus(**data)

        tmp = path.with_suffix(".tmp")
        tmp.write_text(status.model_dump_json(indent=2), encoding="utf-8")
        os.replace(tmp, path)
        return status


def read_status(job_id: str) -> JobStatus | None:
    folder = storage.find_job_dir(job_id)
    if folder is None:
        return None
    path = folder / "status.json"
    for _ in range(5):
        try:
            return JobStatus.model_validate_json(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except (PermissionError, ValueError):
            time.sleep(0.05)
    return None


def run_job(job_id: str, video_path: Path) -> None:
    """Background task. Never raises: every outcome is written to status.json."""
    try:
        write_status(job_id, status="processing")
        process_video(job_id, video_path, on_stage=lambda s: write_status(job_id, stage=s))
        write_status(job_id, status="done", stage=None, error=None)
    except (AudioError, TranscriptionError) as e:
        write_status(job_id, status="failed", stage=None, error=str(e))
    except Exception:
        logger.exception("Job %s crashed", job_id)
        write_status(
            job_id, status="failed", stage=None,
            error="Unexpected error while processing. Please try another file.",
        )


def recover_interrupted() -> None:
    """On startup, fail any job left 'queued' or 'processing' by a previous server run."""
    for folder in config.DATA_DIR.iterdir():
        if not folder.is_dir():
            continue
        status = read_status(folder.name)
        if status and status.status in ("queued", "processing"):
            write_status(
                folder.name, status="failed", stage=None,
                error="Server restarted before processing finished. Please upload again.",
            )