from pydantic import BaseModel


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