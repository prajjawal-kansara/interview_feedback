from functools import lru_cache
from pathlib import Path

from faster_whisper import WhisperModel

from app import config
from app.schemas import Segment, Transcript, Word


class TranscriptionError(Exception):
    """Raised when transcription produces nothing usable."""


@lru_cache(maxsize=1)
def get_model() -> WhisperModel:
    return WhisperModel(
        config.WHISPER_MODEL,
        device=config.WHISPER_DEVICE,
        compute_type=config.WHISPER_COMPUTE,
    )


def transcribe_audio(audio_path: Path, job_id: str) -> Transcript:
    model = get_model()
    segments_iter, info = model.transcribe(
        str(audio_path),
        beam_size=5,
        vad_filter=True,
        word_timestamps=True,
    )

    segments = []
    for s in segments_iter:
        text = s.text.strip()
        if not text:
            continue
        segments.append(Segment(
            id=len(segments),
            start=round(s.start, 2),
            end=round(s.end, 2),
            text=text,
            avg_logprob=round(s.avg_logprob, 3),
            no_speech_prob=round(s.no_speech_prob, 3),
            words=[
                Word(
                    word=w.word.strip(),
                    start=round(w.start, 2),
                    end=round(w.end, 2),
                    probability=round(w.probability, 3),
                )
                for w in (s.words or [])
            ],
        ))

    if not segments:
        raise TranscriptionError("No speech was detected in this recording.")

    return Transcript(
        job_id=job_id, language=info.language, duration=round(info.duration, 2),
        model=config.WHISPER_MODEL, segments=segments,
    )