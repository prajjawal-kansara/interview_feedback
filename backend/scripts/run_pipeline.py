import sys
import time
from pathlib import Path

from app.services import storage
from app.services.audio import AudioError
from app.services.pipeline import process_video
from app.services.transcribe import TranscriptionError


def main(video: str) -> None:
    job_id, video_path = storage.create_job_from_file(Path(video))
    print(f"Job {job_id} created")
    start = time.time()
    try:
        transcript = process_video(job_id, video_path)
    except (AudioError, TranscriptionError) as e:
        print(f"FAILED: {e}")
        sys.exit(1)

    for s in transcript.segments:
        print(f"[{s.start:6.2f} -> {s.end:6.2f}] {s.text}")
    print(f"\n{len(transcript.segments)} segments, "
          f"{transcript.duration}s audio, processed in {time.time() - start:.1f}s")
    print(f"Saved: data/jobs/{job_id}/transcript.json")


if __name__ == "__main__":
    main(sys.argv[1])