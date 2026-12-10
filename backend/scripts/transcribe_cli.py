import json
import sys
from pathlib import Path
from faster_whisper import WhisperModel

def main(audio_path: str, out_path: str):
    model = WhisperModel("base", device="cpu", compute_type="int8")
    segments, info = model.transcribe(audio_path, beam_size=5)

    result = {
        "language": info.language,
        "duration": round(info.duration, 2),
        "segments": [],
    }
    for i, s in enumerate(segments):
        result["segments"].append({
            "id": i,
            "start": round(s.start, 2),
            "end": round(s.end, 2),
            "text": s.text.strip(),
            "avg_logprob": round(s.avg_logprob, 3),
            "no_speech_prob": round(s.no_speech_prob, 3),
        })
        print(f"[{s.start:6.2f} -> {s.end:6.2f}] {s.text.strip()}")

    Path(out_path).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"\nSaved {len(result['segments'])} segments to {out_path}")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])