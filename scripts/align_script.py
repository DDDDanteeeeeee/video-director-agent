from __future__ import annotations

import argparse
import json
import re
from difflib import SequenceMatcher
from pathlib import Path

from common import ensure_file, safe_json_write


CHAR_PATTERN = re.compile(r"[A-Za-z0-9\u3400-\u9fff]")
SENTENCE_SPLIT = re.compile(r"(?<=[。！？!?；;])")


def normalized_chars(text: str) -> list[str]:
    return [char.casefold() for char in CHAR_PATTERN.findall(text)]


def flatten_asr_words(payload: dict) -> list[dict]:
    words = payload.get("word_timestamps") or [
        {**word, "segment_id": segment.get("id")}
        for segment in payload.get("segments", [])
        for word in segment.get("words", [])
    ]
    chars = []
    for word in words:
        token = normalized_chars(str(word.get("word", "")))
        if not token:
            continue
        start = float(word["start"])
        end = float(word["end"])
        span = max(end - start, 0.001)
        for index, char in enumerate(token):
            chars.append(
                {
                    "char": char,
                    "start": start + span * index / len(token),
                    "end": start + span * (index + 1) / len(token),
                    "probability": float(word.get("probability", 0.5)),
                }
            )
    return chars


def split_phrases(script: str, max_chars: int) -> list[str]:
    phrases = []
    for sentence in SENTENCE_SPLIT.split(script.replace("\r", "\n")):
        sentence = sentence.strip()
        if not sentence:
            continue
        pieces = re.split(r"(?<=[，,、：:])", sentence)
        buffer = ""
        for piece in pieces:
            piece = piece.strip()
            if not piece:
                continue
            candidate = buffer + piece
            if buffer and len(normalized_chars(candidate)) > max_chars:
                phrases.append(buffer)
                buffer = piece
            else:
                buffer = candidate
        if buffer:
            phrases.append(buffer)
    return phrases


def srt_time(seconds: float) -> str:
    total_ms = max(0, round(seconds * 1000))
    hours, rem = divmod(total_ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, millis = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Align supplied script phrases to real ASR word timestamps.")
    parser.add_argument("--script", type=Path, required=True)
    parser.add_argument("--transcript", type=Path, required=True)
    parser.add_argument("--json-out", type=Path, required=True)
    parser.add_argument("--srt-out", type=Path, required=True)
    parser.add_argument("--fps", type=float, default=30.0)
    parser.add_argument("--max-chars", type=int, default=18)
    parser.add_argument("--minimum-coverage", type=float, default=0.65)
    parser.add_argument("--allow-low-coverage", action="store_true")
    args = parser.parse_args()

    script_path = ensure_file(args.script, "script")
    transcript_path = ensure_file(args.transcript, "transcript")
    script = script_path.read_text(encoding="utf-8-sig").strip()
    transcript = json.loads(transcript_path.read_text(encoding="utf-8"))
    raw_chars = flatten_asr_words(transcript)
    if not raw_chars:
        raise RuntimeError("Transcript contains no word timestamps")

    canonical = normalized_chars(script)
    raw_string = "".join(item["char"] for item in raw_chars)
    canonical_string = "".join(canonical)
    mapping: dict[int, dict] = {}
    exact_positions: set[int] = set()
    matcher = SequenceMatcher(None, canonical_string, raw_string, autojunk=False)
    for tag, c0, c1, r0, r1 in matcher.get_opcodes():
        if tag not in {"equal", "replace"} or r1 <= r0:
            continue
        for offset in range(c1 - c0):
            mapped = r0 + min(int(offset * (r1 - r0) / max(c1 - c0, 1)), r1 - r0 - 1)
            mapping[c0 + offset] = raw_chars[mapped]
            if tag == "equal":
                exact_positions.add(c0 + offset)

    phrases = split_phrases(script, args.max_chars)
    cues = []
    canonical_cursor = 0
    total_matched = 0
    duration = max(item["end"] for item in raw_chars)
    for index, phrase in enumerate(phrases, start=1):
        needle = "".join(normalized_chars(phrase))
        start_index = canonical_string.find(needle, canonical_cursor)
        if start_index < 0:
            raise RuntimeError(f"Cannot map phrase into canonical script: {phrase!r}")
        end_index = start_index + len(needle)
        matched = [mapping[position] for position in range(start_index, end_index) if position in mapping]
        exact_count = sum(1 for position in range(start_index, end_index) if position in exact_positions)
        coverage = exact_count / max(len(needle), 1)
        total_matched += exact_count
        if matched:
            spoken_start = min(item["start"] for item in matched)
            spoken_end = max(item["end"] for item in matched)
        else:
            spoken_start = duration * start_index / max(len(canonical_string), 1)
            spoken_end = duration * end_index / max(len(canonical_string), 1)
        cues.append(
            {
                "id": f"cap-{index:03d}",
                "text": phrase.strip(),
                "spoken_start": round(spoken_start, 3),
                "spoken_end": round(spoken_end, 3),
                "start": round(max(0.0, spoken_start - 2 / args.fps), 3),
                "end": round(min(duration, spoken_end + 3 / args.fps), 3),
                "alignment_coverage": round(coverage, 4),
                "needs_review": coverage < args.minimum_coverage,
            }
        )
        canonical_cursor = end_index

    for previous, current in zip(cues, cues[1:]):
        if previous["end"] > current["start"]:
            boundary = round((previous["spoken_end"] + current["spoken_start"]) / 2, 3)
            previous["end"] = max(previous["start"] + 0.2, boundary)
            current["start"] = min(current["end"] - 0.2, boundary)

    total_coverage = total_matched / max(len(canonical), 1)
    payload = {
        "schema_version": "1.0",
        "timing_source": str(transcript_path),
        "script_source": str(script_path),
        "fps": args.fps,
        "coverage": round(total_coverage, 4),
        "minimum_coverage": args.minimum_coverage,
        "status": "pass" if total_coverage >= args.minimum_coverage else "needs-review",
        "cues": cues,
    }
    safe_json_write(args.json_out.expanduser().resolve(), payload)
    blocks = [
        f"{index}\n{srt_time(cue['start'])} --> {srt_time(cue['end'])}\n{cue['text']}"
        for index, cue in enumerate(cues, start=1)
    ]
    args.srt_out.expanduser().resolve().write_text("\n\n".join(blocks) + "\n", encoding="utf-8-sig")
    print(json.dumps({"coverage": payload["coverage"], "cues": len(cues), "status": payload["status"]}, ensure_ascii=False, indent=2))
    if total_coverage < args.minimum_coverage and not args.allow_low_coverage:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
