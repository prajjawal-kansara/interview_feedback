import mimetypes
import shutil
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import config, jobs
from app.schemas import JobStatus, Transcript
from app.services import storage


@asynccontextmanager
async def lifespan(app: FastAPI):
    jobs.recover_interrupted()
    yield


app = FastAPI(title="Interview Feedback", lifespan=lifespan)

CHUNK = 1024 * 1024  # 1MB


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/upload", status_code=202)
async def upload(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in config.ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(config.ALLOWED_EXTENSIONS))
        raise HTTPException(415, f"Unsupported file type. Allowed: {allowed}")

    job_id = storage.new_job_id()
    folder = storage.job_dir(job_id)
    video_path = folder / f"video{ext}"
    limit = config.MAX_UPLOAD_MB * 1024 * 1024
    size = 0

    try:
        with video_path.open("wb") as out:
            while chunk := await file.read(CHUNK):
                size += len(chunk)
                if size > limit:
                    raise HTTPException(413, f"File too large (max {config.MAX_UPLOAD_MB} MB).")
                out.write(chunk)
        if size == 0:
            raise HTTPException(400, "The uploaded file is empty.")
    except HTTPException:
        shutil.rmtree(folder, ignore_errors=True)
        raise

    jobs.write_status(job_id, status="queued", filename=file.filename)
    background_tasks.add_task(jobs.run_job, job_id, video_path)
    return {"job_id": job_id, "status": "queued"}


@app.get("/api/jobs/{job_id}", response_model=JobStatus)
def get_job(job_id: str):
    status = jobs.read_status(job_id)
    if status is None:
        raise HTTPException(404, "Job not found.")
    return status


@app.get("/api/jobs/{job_id}/transcript", response_model=Transcript)
def get_transcript(job_id: str):
    status = jobs.read_status(job_id)
    if status is None:
        raise HTTPException(404, "Job not found.")
    if status.status != "done":
        raise HTTPException(409, f"Transcript not ready (status: {status.status}).")
    return storage.load_transcript(job_id)


@app.get("/api/jobs/{job_id}/video")
def get_video(job_id: str):
    video = storage.find_video(job_id)
    if video is None:
        raise HTTPException(404, "Video not found.")
    media_type = mimetypes.guess_type(video.name)[0] or "application/octet-stream"
    return FileResponse(video, media_type=media_type)  # supports Range requests, needed for seeking


# Serve the frontend from the same origin (no CORS setup needed).
app.mount("/", StaticFiles(directory=config.BASE_DIR / "frontend", html=True), name="frontend")