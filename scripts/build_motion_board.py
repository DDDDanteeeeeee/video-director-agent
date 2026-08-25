from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from board_contract import inspect_image, relative_run_path, resolve_run_path
from common import safe_json_write


def text_font(size: int) -> ImageFont.ImageFont:
    candidates = (
        Path("C:/Windows/Fonts/msyh.ttc"),
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("/System/Library/Fonts/PingFang.ttc"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    )
    for candidate in candidates:
        if candidate.is_file():
            return ImageFont.truetype(str(candidate), size=size)
    return ImageFont.load_default()


def fit_thumbnail(source: Image.Image, width: int, height: int) -> Image.Image:
    image = source.convert("RGB")
    scale = min(width / image.width, height / image.height)
    resized = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (width, height), "#07111F")
    canvas.paste(resized, ((width - resized.width) // 2, (height - resized.height) // 2))
    return canvas


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a reviewable motion-board overview from real panel images.")
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--columns", type=int, default=3)
    args = parser.parse_args()

    plan_path = args.plan.expanduser().resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8-sig"))
    board = plan.get("motion_board")
    if not isinstance(board, dict) or not board.get("panels"):
        raise ValueError("motion_board.panels must be populated before building the overview")

    rows = []
    for index, panel in enumerate(board["panels"], start=1):
        image_path = resolve_run_path(plan_path, str(panel.get("image") or ""))
        evidence = inspect_image(image_path)
        panel["sha256"] = evidence["sha256"]
        panel["width"] = evidence["width"]
        panel["height"] = evidence["height"]
        panel["review_status"] = "pending"
        rows.append((index, panel, image_path))

    columns = max(1, min(args.columns, 5))
    thumb_w, thumb_h, label_h, gap, margin = 560, 315, 104, 24, 32
    count_rows = math.ceil(len(rows) / columns)
    width = margin * 2 + columns * thumb_w + (columns - 1) * gap
    height = margin * 2 + count_rows * (thumb_h + label_h) + (count_rows - 1) * gap
    canvas = Image.new("RGB", (width, height), "#061327")
    draw = ImageDraw.Draw(canvas)
    title_font = text_font(27)
    body_font = text_font(21)

    for position, panel, image_path in rows:
        zero = position - 1
        x = margin + (zero % columns) * (thumb_w + gap)
        y = margin + (zero // columns) * (thumb_h + label_h + gap)
        with Image.open(image_path) as source:
            canvas.paste(fit_thumbnail(source, thumb_w, thumb_h), (x, y))
        draw.rectangle((x, y, x + thumb_w - 1, y + thumb_h + label_h - 1), outline="#1E79B7", width=2)
        headline = f"{position:02d}  {panel.get('beat_id')} / {panel.get('state')}"
        draw.text((x + 16, y + thumb_h + 12), headline, fill="#F4F8FC", font=title_font)
        note = str(panel.get("note") or "")[:68]
        draw.text((x + 16, y + thumb_h + 52), note, fill="#91A9BC", font=body_font)

    output = args.output.expanduser().resolve() if args.output else plan_path.parent.parent / "review" / "motion-board" / "overview.png"
    output.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output, format="PNG", optimize=True)
    sheet = inspect_image(output)
    board["sheet"] = relative_run_path(plan_path, output)
    board["sheet_sha256"] = sheet["sha256"]
    board["revision"] = int(board.get("revision") or 0) + 1
    board["status"] = "ready-for-review"
    board["approval_note"] = ""
    board["approval"] = None
    safe_json_write(plan_path, plan)
    print(json.dumps({"status": "ready-for-review", "overview": str(output), "panels": len(rows), "revision": board["revision"]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
