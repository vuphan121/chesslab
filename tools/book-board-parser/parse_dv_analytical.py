#!/usr/bin/env python3
"""Parse Dvoretsky's Analytical Manual (DjVu converted to a scanned PDF, one book page per PDF page) into per-chapter positions.

    ddjvu -format=pdf <book>.djvu tmp/dvam/source.pdf
    python tools/book-board-parser/parse_dv_analytical.py tmp/dvam/source.pdf [--detect-only]

Printed page = PDF page + 1. Boards are found with OpenCV and read with ChessOCR (5.2 s apart, checkpointed). Each board's
side to move is the "W" / "B" letter next to it, read by RapidOCR on a strip around the board. Every board is imported as a
lesson: the book's questions ("W ?" with stars) are answered in the text beside them, so there is no separate solution page.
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

CHAPTERS = [
    (1, "Combinative Fireworks", 12), (2, "Chess Botany - The Trunk", 25), (3, "Chess Botany - The Shrub", 32),
    (4, "Chess Botany - Variational Debris", 38), (5, "Irrational Complications", 49),
    (6, "Surprises in Calculating Variations", 61), (7, "More Surprises in Calculating Variations", 69),
    (8, "Two Computer Analyses", 86), (9, "Zwischenzugs in the Endgame", 93), (10, "Play Like a Computer", 98),
    (11, "Challenging Studies", 105), (12, "Studies for Practical Players", 112), (13, "Playing Out Endgame Studies", 118),
    (14, "Two Endgames of Anatoly Karpov", 127), (15, "First Steps as a Trainer", 148), (16, "Questions about a Game", 153),
    (17, "Castling on Opposite Sides", 162), (18, "A Training Polygon", 170), (19, "Open Warfare", 182),
    (20, "Should He Have Sacrificed?", 208), (21, "An Invitation to Analysis", 218), (22, "Chaos on Board", 227),
    (23, "Snatch a Pawn or Attack?", 242), (24, "A Battle of Opposites", 259), (25, "At the Grandmaster Level", 273),
    (26, "Experience versus Youth", 304), (27, "How to Play a Pawn Down", 322), (28, "Immersion in a Classic", 328),
    (29, "Justified Greed", 347), (30, "Unjustified Greed", 355), (31, "Winning by Losing", 365),
    (32, "The Battle of Heavy Pieces", 376), (33, "A Historical Serial", 390),
]
PART_PAGES = {85, 147, 206, 320}
LAST_BOOK_PAGE = 417
PAGE_OFFSET = -1
DPI = 250


def chapter_range(index: int) -> tuple[int, int]:
    start = CHAPTERS[index][2]
    end = CHAPTERS[index + 1][2] - 1 if index + 1 < len(CHAPTERS) else LAST_BOOK_PAGE
    if end in PART_PAGES:
        end -= 1
    return start, end


def read_side(ocr, image, board) -> str | None:
    x0, y0, x1, y1 = board.x, board.y, board.x1, board.y1
    pad = round(board.width * 0.55)
    region = image[max(0, y0 - 20):min(image.shape[0], y1 + round(board.height * 0.3)), max(0, x0 - pad):min(image.shape[1], x1 + pad)]
    result, _ = ocr(region)
    best = None
    for box, text, _score in result or []:
        t = text.strip()
        cx = (box[0][0] + box[2][0]) / 2 + max(0, x0 - pad)
        if re.fullmatch(r"[WB]\s?[?7]?", t) and not (x0 - 5 < cx < x1 + 5 and False):
            best = "w" if t[0] == "W" else "b"
            break
    return best


def main() -> None:
    cli = argparse.ArgumentParser()
    cli.add_argument("pdf")
    cli.add_argument("--out", default="tmp/dvam")
    cli.add_argument("--detect-only", action="store_true")
    cli.add_argument("--retry-errors", action="store_true")
    args = cli.parse_args()
    from rapidocr_onnxruntime import RapidOCR
    ocr = RapidOCR()
    root = Path(args.out)
    document = pdfium.PdfDocument(args.pdf)
    all_records = []
    sides_path = root / "sides.json"
    sides = json.loads(sides_path.read_text()) if sides_path.exists() else {}
    for index, (number, name, _start) in enumerate(CHAPTERS):
        first, last = chapter_range(index)
        out = root / f"chapter-{number}"
        (out / "crops").mkdir(parents=True, exist_ok=True)
        records = []
        for book_page in range(first, last + 1):
            master = book_page + PAGE_OFFSET
            image = cv2.cvtColor(np.array(document[master - 1].render(scale=DPI / 72).to_pil().convert("RGB")), cv2.COLOR_RGB2BGR)
            for k, board in enumerate(parser.detect_boards(image, 150), 1):
                margin = round(min(board.width, board.height) * 0.035)
                crop = image[max(0, board.y - margin):board.y1 + margin, max(0, board.x - margin):board.x1 + margin]
                path = out / "crops" / f"master-{master:03d}-{k:02d}.png"
                cv2.imwrite(str(path), crop)
                rid = f"ch{number}-p{master:03d}-{k:02d}"
                if rid not in sides:
                    sides[rid] = read_side(ocr, image, board)
                records.append({
                    "id": rid, "chapter": number, "sideToMove": sides[rid], "bookPage": book_page, "masterPDFPage": master,
                    "chapterPDFPage": master - (first + PAGE_OFFSET) + 1, "bbox": [board.x, board.y, board.x1, board.y1], "cropPath": str(path),
                })
            if book_page % 10 == 0:
                sides_path.write_text(json.dumps(sides))
        sides_path.write_text(json.dumps(sides))
        parser.write_json(out / "candidates.json", records)
        all_records.append((number, name, out, records))
        print(f"chapter {number} {name}: pages {first}-{last}, {len(records)} boards, {sum(r['sideToMove'] is None for r in records)} no side", flush=True)
    if args.detect_only:
        return
    for number, name, out, records in all_records:
        ns = argparse.Namespace(endpoint=parser.DEFAULT_ENDPOINT, delay_seconds=5.2, retry_errors=args.retry_errors)
        parser.recognize_records(records, ns, out / "recognition-checkpoint.json")
        parser.write_json(out / "positions.json", {"chapter": number, "positions": records})
        print(f"chapter {number}: {len(records)} boards, {sum('piecePlacement' in r for r in records)} recognized", flush=True)


if __name__ == "__main__":
    main()
