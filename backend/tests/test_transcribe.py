from pathlib import Path

import pytest

from app.schemas import Segment, Transcript

SAMPLE_WAV = Path(__file__).resolve().parents[2] / "samples" / "sample1.wav"


def test_transcript_schema_roundtrip():
    t = Transcript(
        job_id="abc", language="en", duration=3.0, model="base",
        segments=[Segment(id=0, start=0.0, end=2.5, text="hello",
                          avg_logprob=-0.2, no_speech_prob=0.01)],
    )
    assert Transcript.model_validate_json(t.model_dump_json()) == t


@pytest.mark.skipif(not SAMPLE_WAV.exists(), reason="samples/sample1.wav not present")
def test_real_sample_produces_ordered_segments():
    from app.services.transcribe import transcribe_audio
    t = transcribe_audio(SAMPLE_WAV, "test")
    assert t.segments
    starts = [s.start for s in t.segments]
    assert starts == sorted(starts)
    assert all(s.end > s.start for s in t.segments)

@pytest.mark.skipif(not SAMPLE_WAV.exists(), reason="samples/sample1.wav not present")
def test_words_are_ordered_and_inside_their_segment():
    from app.services.transcribe import transcribe_audio
    t = transcribe_audio(SAMPLE_WAV, "test")
    for seg in t.segments:
        assert seg.words, f"segment {seg.id} has no word timestamps"
        starts = [w.start for w in seg.words]
        assert starts == sorted(starts)
        assert seg.words[0].start >= seg.start - 0.3
        assert seg.words[-1].end <= seg.end + 0.3