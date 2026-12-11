
import json
import sys
from pathlib import Path
from faster_whisper import WhisperModel


def main(audio_path: str, out_path: str):
    model = WhisperModel("base", device="cpu", compute_type="int8")

    segments, info = model.transcribe(
        audio_path,
        beam_size=5,
        word_timestamps=True
    )

    result = {
        "language": info.language,
        "duration": round(info.duration, 2),
        "segments": []
    }

    for i, s in enumerate(segments):
        words = []

        if s.words:
            for word in s.words:
                words.append({
                    "word": word.word,
                    "start": round(word.start, 2),
                    "end": round(word.end, 2)
                })

        segment_data = {
            "id": i,
            "start": round(s.start, 2),
            "end": round(s.end, 2),
            "text": s.text.strip(),
            "avg_logprob": round(s.avg_logprob, 3),
            "no_speech_prob": round(s.no_speech_prob, 3),
            "words": words
        }

        result["segments"].append(segment_data)

        print(
            f"[{s.start:6.2f} -> {s.end:6.2f}] "
            f"{s.text.strip()}"
        )

    output = Path(out_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    output.write_text(
        json.dumps(result, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print(f"\nSaved {len(result['segments'])} segments to {out_path}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python transcribe_cli.py <audio_path> <output_json>")
        sys.exit(1)

    main(sys.argv[1], sys.argv[2])