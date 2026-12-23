#!/usr/bin/env python3
"""Parse Dvoretsky's Endgame Manual (scanned, no text layer) into per-chapter positions.

    python tools/book-board-parser/ocr_dvoretsky.py            # page OCR cache: tmp/dvoretsky/pages.json (about 40 min)
    python tools/book-board-parser/parse_dvoretsky.py <pdf> [--detect-only]

Chapters 1-15 are PDF pages 18-329 (printed page = PDF page - 4); chapter 16 (Solutions) is PDF pages 330-385.
Diagrams are located with OpenCV and read with ChessOCR (5.2 s apart, checkpointed). Each board's label ("N-K"),
its exercise label ("N/M") and side to move ("W", "B", "W?") come from the page OCR boxes left of the board.
Each exercise's solution page is the page of its "N/M." heading in the Solutions chapter.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import cv2
import numpy as np
import pypdfium2 as pdfium

import book_board_parser as parser

CHAPTERS = {
    1: ("Pawn Endgames", 18, 71), 2: ("Knight vs. Pawns", 72, 78), 3: ("Knight Endgames", 79, 85),
    4: ("Bishop vs. Pawns", 86, 94), 5: ("Opposite-Colored Bishops", 95, 108), 6: ("Bishops of the Same Color", 109, 121),
    7: ("Bishop vs. Knight", 122, 138), 8: ("Rook vs. Pawns", 139, 146), 9: ("Rook Endgames", 147, 228),
    10: ("Rook vs. Knight", 229, 238), 11: ("Rook vs. Bishop", 239, 253), 12: ("Queen Endgames", 254, 267),
    13: ("Queen vs. Rook", 268, 282), 14: ("Other Material Relations", 283, 298), 15: ("General Endgame Ideas", 299, 329),
}
SOLUTIONS = (330, 384)
BOOK_PAGE_OFFSET = -4
DPI = 200
OCR_SCALE = 1.5
RATIO = DPI / 72 / OCR_SCALE
DIAGRAM_FIXES = {
    "ch4-p087-01": "4-4", "ch7-p123-03": "7-4", "ch7-p136-02": "7-44",
    "ch9-p149-03": "9-8", "ch9-p175-01": "9-87", "ch9-p217-01": "9-191",
}
EXERCISE_FIXES = {"ch5-p106-01": "5/5", "ch7-p125-03": "7/4", "ch7-p129-03": "7/7"}
BOARD_FIXES = {
    "ch1-p044-05": (1134, 1619, 1636, 2121), "ch4-p092-01": (1130, 447, 1631, 948), "ch9-p208-03": (1130, 1427, 1631, 1928),
}
SOLUTION_PAGE_FIXES = {"9/18": 365}


def solution_pages(pages: dict) -> dict[str, int]:
    found: dict[str, int] = {}
    for n in range(SOLUTIONS[0], SOLUTIONS[1] + 1):
        for box, text in pages[str(n)]:
            m = re.match(r"^(\d{1,2})/(\d{1,3})[.,*]", text.strip())
            if m:
                found.setdefault(f"{m[1]}/{m[2]}", n)
    return {**found, **SOLUTION_PAGE_FIXES}


def label_board(tokens: list, board: parser.Rectangle) -> dict:
    left, right = board.x - 300, board.x - 5
    top, bottom = board.y - 40, board.y1 + 40
    found = {"label": None, "exercise": None, "side": None}
    for (x0, y0, x1, y1), text in sorted(tokens, key=lambda t: t[0][1]):
        x0, y0, x1, y1 = (round(v * RATIO) for v in (x0, y0, x1, y1))
        if x1 < left or x0 > right or (y0 + y1) / 2 < top or (y0 + y1) / 2 > bottom:
            continue
        t = text.strip()
        if re.fullmatch(r"\d{1,2}[-/]\d{1,3}", t):
            if not found["label"]:
                found["label"] = t.replace("/", "-")
            elif not found["exercise"] and t.replace("/", "-") != found["label"]:
                found["exercise"] = t.replace("-", "/")
        elif re.fullmatch(r"([WB])\s?[?7]?", t) and not found["side"]:
            found["side"] = "w" if t[0] == "W" else "b"
        elif re.fullmatch(r"\d{1,2}/\d{1,3}\s+([WB])\s?[?7]?", t):
            found["exercise"] = t.split()[0]
            found["side"] = "w" if t.split()[1][0] == "W" else "b"
    return found


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pdf")
    cli.add_argument("--output-root", default="tmp/dvoretsky")
    cli.add_argument("--ocr", default="tmp/dvoretsky/pages.json")
    cli.add_argument("--detect-only", action="store_true")
    cli.add_argument("--retry-errors", action="store_true")
    args = cli.parse_args()
    pages = json.loads(Path(args.ocr).read_text(encoding="utf-8"))
    solutions = solution_pages(pages)
    document = pdfium.PdfDocument(args.pdf)
    root = Path(args.output_root)
    for chapter, (name, first, last) in CHAPTERS.items():
        out = root / f"chapter-{chapter}"
        (out / "crops").mkdir(parents=True, exist_ok=True)
        records = []
        for master in range(first, last + 1):
            image = cv2.cvtColor(np.array(document[master - 1].render(scale=DPI / 72).to_pil().convert("RGB")), cv2.COLOR_RGB2BGR)
            for index, board in enumerate(parser.detect_boards(image, 175), 1):
                identifier = f"ch{chapter}-p{master:03d}-{index:02d}"
                if identifier in BOARD_FIXES:
                    x, y, x1, y1 = BOARD_FIXES[identifier]
                    board = parser.Rectangle(x, y, x1 - x, y1 - y)
                margin = round(min(board.width, board.height) * 0.035)
                crop = image[max(0, board.y - margin):board.y1 + margin, max(0, board.x - margin):board.x1 + margin]
                path = out / "crops" / f"master-{master:03d}-{index:02d}.png"
                cv2.imwrite(str(path), crop)
                info = label_board(pages[str(master)], board)
                exercise = EXERCISE_FIXES.get(identifier, info["exercise"])
                records.append({
                    "id": identifier, "chapter": chapter, "diagram": DIAGRAM_FIXES.get(identifier, info["label"]),
                    "exercise": exercise, "sideToMove": info["side"],
                    "solutionMasterPage": solutions.get(exercise) if exercise else None,
                    "bookPage": master + BOOK_PAGE_OFFSET, "masterPDFPage": master, "chapterPDFPage": master - first + 1,
                    "bbox": [board.x, board.y, board.x1, board.y1], "cropPath": str(path),
                })
        parser.write_json(out / "candidates.json", records)
        if args.detect_only:
            print(f"chapter {chapter} {name}: {len(records)} boards, {sum(bool(r['diagram']) for r in records)} labelled, {sum(bool(r['exercise']) for r in records)} exercises", flush=True)
            continue
        ns = argparse.Namespace(endpoint=parser.DEFAULT_ENDPOINT, delay_seconds=5.2, retry_errors=args.retry_errors)
        parser.recognize_records(records, ns, out / "recognition-checkpoint.json")
        parser.write_json(out / "positions.json", {"chapter": chapter, "positions": records})
        print(f"chapter {chapter}: {len(records)} boards, {sum('piecePlacement' in r for r in records)} recognized", flush=True)


if __name__ == "__main__":
    main()
