import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from app import config
from app.main import app
from app.schemas import Segment, Transcript

FAKE_VIDEO = b"0123456789" * 100  # 1000 bytes


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def fake_pipeline(monkeypatch):
    """Replace FFmpeg and Whisper so API tests are fast and don't need real media."""
    def fake_extract(video_path, wav_path):
        wav_path.write_bytes(b"RIFF")
        return wav_path

    def fake_transcribe(audio_path, job_id):
        return Transcript(
            job_id=job_id, language="en", duration=3.0, model="fake",
            segments=[Segment(id=0, start=0.0, end=2.5, text="hello world",
                              avg_logprob=-0.2, no_speech_prob=0.01)],
        )

    monkeypatch.setattr("app.services.pipeline.extract_audio", fake_extract)
    monkeypatch.setattr("app.services.pipeline.transcribe_audio", fake_transcribe)


def _upload(client, name="clip.mp4", data=FAKE_VIDEO):
    return client.post("/api/upload", files={"file": (name, data, "video/mp4")})


def test_rejects_wrong_extension(client):
    r = _upload(client, name="notes.txt")
    assert r.status_code == 415


def test_rejects_empty_file(client):
    r = _upload(client, data=b"")
    assert r.status_code == 400


def test_rejects_oversized_file(client, monkeypatch):
    monkeypatch.setattr(config, "MAX_UPLOAD_MB", 0)
    r = _upload(client)
    assert r.status_code == 413


def test_unknown_and_malformed_job_ids_return_404(client):
    assert client.get("/api/jobs/deadbeef").status_code == 404
    assert client.get("/api/jobs/not-a-valid-id").status_code == 404
    assert client.get("/api/jobs/deadbeef/transcript").status_code == 404
    assert client.get("/api/jobs/deadbeef/video").status_code == 404


def test_happy_path(client, fake_pipeline):
    r = _upload(client)
    assert r.status_code == 202
    job_id = r.json()["job_id"]

    # TestClient runs background tasks before returning, so the job is finished here
    status = client.get(f"/api/jobs/{job_id}").json()
    assert status["status"] == "done"

    transcript = client.get(f"/api/jobs/{job_id}/transcript").json()
    assert transcript["segments"][0]["text"] == "hello world"

    video = client.get(f"/api/jobs/{job_id}/video")
    assert video.status_code == 200
    assert video.content == FAKE_VIDEO


def test_video_supports_range_requests(client, fake_pipeline):
    job_id = _upload(client).json()["job_id"]
    r = client.get(f"/api/jobs/{job_id}/video", headers={"Range": "bytes=0-9"})
    assert r.status_code == 206
    assert r.content == FAKE_VIDEO[:10]


def test_transcript_conflict_before_done(client, fake_pipeline):
    from app import jobs
    job_id = _upload(client).json()["job_id"]
    jobs.write_status(job_id, status="processing")  # simulate in-progress
    assert client.get(f"/api/jobs/{job_id}/transcript").status_code == 409


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_video_without_audio_marks_job_failed(client, tmp_path):
    video = tmp_path / "silent_video.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=black:s=320x240:d=1",
         "-pix_fmt", "yuv420p", str(video)],
        capture_output=True, check=True,
    )
    job_id = _upload(client, data=video.read_bytes()).json()["job_id"]
    status = client.get(f"/api/jobs/{job_id}").json()
    assert status["status"] == "failed"
    assert "no audio" in status["error"].lower()