from pydantic import BaseModel
from typing import Literal

class JobStatus(BaseModel):
    job_id: str
    status: Literal["queued", "processing", "done", "failed"]
    stage: str | None = None
    error: str | None = None
    filename: str | None = None
    created_at: float
    updated_at: float


class Word(BaseModel):
    word: str
    start: float
    end: float
    probability: float


class Segment(BaseModel):
    id: int
    start: float
    end: float
    text: str
    avg_logprob: float
    no_speech_prob: float
    words: list[Word] = []


class Transcript(BaseModel):
    job_id: str
    language: str
    duration: float
    model: str
    segments: list[Segment]