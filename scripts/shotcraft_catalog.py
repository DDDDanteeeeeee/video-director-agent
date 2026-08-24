from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from common import safe_json_write


DEMO_PATTERN = re.compile(r"(?:demos|template)/[^\s`'\"()（）]+?\.(?:tsx|ts|jsx|js)")
DEMO_DIR_PATTERN = re.compile(r"(?:demos|template)/[^\s`'\"()]+/")
SOURCE_FILE_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9_.-]+\.(?:tsx|ts|jsx|js)")


def tokens(value: str) -> list[str]:
    return [item.casefold() for item in re.findall(r"[A-Za-z0-9][A-Za-z0-9._-]*|[\u3400-\u9fff]{2,}", value)]


def load_items(root: Path) -> tuple[dict, list[dict]]:
    library = root / "gallery" / "api" / "library.json"
    if not library.is_file():
        raise FileNotFoundError(f"Video Shotcraft library not found: {library}")
    payload = json.loads(library.read_text(encoding="utf-8"))
    items = (payload.get("items") or payload.get("cards")) if isinstance(payload, dict) else payload
    if not isinstance(items, list):
        raise ValueError("Unsupported Video Shotcraft library format")
    return payload, items


def enrich(root: Path, item: dict) -> dict:
    source = root / str(item.get("source", ""))
    card_text = source.read_text(encoding="utf-8") if source.is_file() else ""
    demos = set(DEMO_PATTERN.findall(card_text))
    lines = card_text.splitlines()
    for index, line in enumerate(lines):
        if DEMO_PATTERN.search(line):
            continue
        directories = DEMO_DIR_PATTERN.findall(line)
        if not directories:
            continue
        for directory in directories:
            suffix = line.split(directory, 1)[1]
            filenames = SOURCE_FILE_PATTERN.findall(suffix)
            if not filenames:
                next_line = lines[index + 1].strip() if index + 1 < len(lines) else ""
                if next_line.startswith("(") or next_line.startswith("（"):
                    filenames = SOURCE_FILE_PATTERN.findall(next_line)
            for filename in filenames:
                demos.add(directory + filename)
    demos = sorted(demos)
    resolved_demos = [root / demo for demo in demos]
    return {
        "name": item.get("name"),
        "category": item.get("category"),
        "summary": item.get("summary"),
        "use": item.get("use"),
        "duration": item.get("duration"),
        "energy": item.get("energy"),
        "tags": item.get("tags", []),
        "recipe_source": str(source.resolve()) if source.is_file() else str(source),
        "recipe_exists": source.is_file(),
        "demo_sources": [str(path.resolve()) for path in resolved_demos],
        "missing_demo_sources": [str(path) for path in resolved_demos if not path.is_file()],
        "styles": [
            {
                "key": style.get("key"),
                "label": style.get("label"),
                "description": style.get("description"),
                "use": style.get("use"),
            }
            for style in item.get("styles", [])
        ],
    }


def score(item: dict, query_tokens: list[str], category: str | None) -> int:
    if category and item.get("category") != category:
        return -1
    fields = [
        str(item.get("name", "")),
        str(item.get("summary", "")),
        str(item.get("use", "")),
        str(item.get("intention", "")),
        " ".join(str(tag) for tag in item.get("tags", [])),
        " ".join(
            f"{style.get('key', '')} {style.get('label', '')} {style.get('description', '')} {style.get('use', '')}"
            for style in item.get("styles", [])
        ),
    ]
    haystack = " ".join(fields).casefold()
    name = str(item.get("name", "")).casefold()
    total = 0
    for term in query_tokens:
        if term == name:
            total += 20
        elif term in name:
            total += 8
        elif term in haystack:
            total += 3
    return total


def main() -> int:
    parser = argparse.ArgumentParser(description="Resolve exact Video Shotcraft recipes and demo sources.")
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--query", default="")
    parser.add_argument("--category")
    parser.add_argument("--name")
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--audit", action="store_true", help="Validate every recipe and its explicitly referenced demo sources")
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()

    root = args.root.expanduser().resolve()
    payload, items = load_items(root)
    if args.audit:
        results = [enrich(root, item) for item in items]
    elif args.name:
        matches = [item for item in items if str(item.get("name", "")).casefold() == args.name.casefold()]
        if not matches:
            raise RuntimeError(f"No exact Video Shotcraft recipe named {args.name!r}")
        results = [enrich(root, item) for item in matches]
    else:
        query_tokens = tokens(args.query)
        ranked = [(score(item, query_tokens, args.category), item) for item in items]
        ranked = [(value, item) for value, item in ranked if value >= 0 and (value > 0 or not query_tokens)]
        ranked.sort(key=lambda row: (-row[0], str(row[1].get("name", ""))))
        results = [{"score": value, **enrich(root, item)} for value, item in ranked[: max(args.limit, 1)]]

    output = {
        "library": str((root / 'gallery' / 'api' / 'library.json').resolve()),
        "library_items": len(items),
        "categories": payload.get("categories", {}) if isinstance(payload, dict) else {},
        "results": results,
        "selection_rule": "Read recipe_source and every selected demo source before adapting; preserve recipe invariants and replace only content/brand skin.",
    }
    if args.audit:
        failures = [
            {
                "name": result["name"],
                "recipe_exists": result["recipe_exists"],
                "missing_demo_sources": result["missing_demo_sources"],
            }
            for result in results
            if not result["recipe_exists"] or result["missing_demo_sources"]
        ]
        output = {
            "status": "pass" if not failures else "fail",
            "library": output["library"],
            "library_items": len(items),
            "failures": failures,
        }
    if args.json_out:
        safe_json_write(args.json_out.expanduser().resolve(), output)
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0 if results and (not args.audit or not output["failures"]) else 2


if __name__ == "__main__":
    raise SystemExit(main())
