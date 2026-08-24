from __future__ import annotations

import argparse
import json
from pathlib import Path

from common import configured_value, ensure_file, ffprobe_media, safe_json_write


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate word-level timestamps with faster-whisper.")
    parser.add_argument("--media", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", default="small")
    parser.add_argument("--language", default=None)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--compute-type", default="auto")
    parser.add_argument("--model-cache", type=Path)
    args = parser.parse_args()

    try:
        from faster_whisper import WhisperModel
    except ImportError as error:
        raise RuntimeError(
            "faster-whisper is not installed. Run scripts/bootstrap.ps1 -WithAsr in the active video project."
        ) from error

    media = ensure_file(args.media, "media")
    model_cache = args.model_cache or configured_value("asr", "model_cache")
    if model_cache:
        model_cache = Path(model_cache).expanduser().resolve()
        model_cache.mkdir(parents=True, exist_ok=True)
    model = WhisperModel(
        args.model,
        device=args.device,
        compute_type=args.compute_type,
        download_root=str(model_cache) if model_cache else None,
    )
    segments_iter, info = model.transcribe(
        str(media),
        language=args.language,
        word_timestamps=True,
        vad_filter=True,
        beam_size=5,
    )
    segments = []
    words = []
    for index, segment in enumerate(segments_iter, start=1):
        segment_words = []
        for word in segment.words or []:
            row = {
                "word": word.word,
                "start": round(float(word.start), 3),
                "end": round(float(word.end), 3),
                "probability": round(float(word.probability), 4),
            }
            segment_words.append(row)
            words.append({**row, "segment_id": index})
        segments.append(
            {
                "id": index,
                "start": round(float(segment.start), 3),
                "end": round(float(segment.end), 3),
                "text": segment.text.strip(),
                "words": segment_words,
            }
        )
    payload = {
        "schema_version": "1.0",
        "source": str(media),
        "media": ffprobe_media(media),
        "model": args.model,
        "model_cache": str(model_cache) if model_cache else None,
        "language": getattr(info, "language", args.language),
        "language_probability": getattr(info, "language_probability", None),
        "segments": segments,
        "word_timestamps": words,
    }
    safe_json_write(args.output.expanduser().resolve(), payload)
    print(json.dumps({"output": str(args.output), "segments": len(segments), "words": len(words)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
