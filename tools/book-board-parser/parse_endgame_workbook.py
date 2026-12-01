#!/usr/bin/env python3
"""Parse The 100 Endgames You Must Know Workbook (Jesus de la Villa): the 300 numbered exercises.

Exercise diagrams are the boards with a side-to-move square left of the bottom rank (hollow = White,
filled = Black); lettered theory diagrams have none. Exercises are numbered row by row, and each one's
"solution on page N" line is read from the text layer under its board. Placements come from ChessOCR
(5.2 s apart, checkpointed, resumable). --recognize-solutions also reads the boards reprinted in the
solutions chapter, as a second reading of each position. Nothing is written to Neon.

    python parse_endgame_workbook.py "book-sources/Endgames/The 100 Endgames You Must Know Workbook - Jesus de la Villa.pdf" [--detect-only]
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

DPI = 200
SCALE = DPI / 72
EXERCISE_COUNT = 300
SOLUTION_FIRST_PAGE, SOLUTION_LAST_PAGE = 91, 282
CHAPTERS: dict[int, tuple[str, int, int]] = {
    1: ("Basic endings", 13, 17),
    2: ("Knight vs. pawn", 18, 20),
    3: ("Queen vs. pawn", 21, 23),
    4: ("Rook vs. pawn", 24, 32),
    5: ("Rook vs. two pawns", 33, 36),
    6: ("Same-coloured bishops: bishop + pawn vs. bishop", 37, 39),
    7: ("Bishop vs. knight: one pawn on the board", 40, 43),
    8: ("Opposite-coloured bishops: bishop + two pawns vs. bishop", 44, 49),
    9: ("Rook + pawn vs. rook", 50, 61),
    10: ("Rook + two pawns vs. rook", 62, 66),
    11: ("Pawn endings", 67, 77),
    12: ("Other material relations", 78, 84),
    13: ("Appendix", 85, 90),
}


def render(document, page: int):
    return cv2.cvtColor(np.array(document[page - 1].render(scale=SCALE).to_pil().convert("RGB")), cv2.COLOR_RGB2BGR)


def turn_square(image, board: parser.Rectangle) -> str | None:
    left = max(0, board.x - round(board.width * 0.18))
    top = board.y1 - round(board.height * 0.16)
    region = image[top:board.y1 + round(board.height * 0.03), left:board.x - 3]
    if region.size == 0:
        return None
    mask = (cv2.cvtColor(region, cv2.COLOR_BGR2GRAY) < 110).astype(np.uint8) * 255
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in sorted(contours, key=cv2.contourArea, reverse=True):
        x, y, width, height = cv2.boundingRect(contour)
        if not (board.width * 0.04 <= width <= board.width * 0.11 and 0.8 <= width / height <= 1.25):
            continue
        fill = float((mask[y:y + height, x:x + width] > 0).mean())
        if fill > 0.85:
            return "b"
        if fill < 0.7:
            return "w"
    return None


def marked_boards(image) -> list[tuple[parser.Rectangle, str]]:
    marked = [(board, side) for board in parser.detect_boards(image, 240) if (side := turn_square(image, board))]
    marked.sort(key=lambda pair: pair[0].y)
    rows: list[list[tuple[parser.Rectangle, str]]] = []
    for pair in marked:
        if rows and abs(pair[0].y - rows[-1][0][0].y) < pair[0].height * 0.5:
            rows[-1].append(pair)
        else:
            rows.append([pair])
    return [pair for row in rows for pair in sorted(row, key=lambda p: p[0].x)]


def save_crop(image, board: parser.Rectangle, path: Path) -> None:
    margin = round(board.width * 0.02)
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), image[max(0, board.y - margin):board.y1 + margin, max(0, board.x - margin):board.x1 + margin])


def solution_reference(document, page: int, board: parser.Rectangle, lower: list[int]) -> int | None:
    floor = min([y for y in lower if y > board.y1] or [board.y1 + board.height])
    height = document[page - 1].get_size()[1]
    text = document[page - 1].get_textpage().get_text_bounded(
        left=board.x / SCALE - 30, right=board.x1 / SCALE + 8,
        top=height - board.y1 / SCALE, bottom=height - (floor - 3) / SCALE,
    )
    match = re.search(r"on\s+p\w+\s+(\d+)", text)
    return int(match.group(1)) if match else None


def exercise_records(document, root: Path) -> list[dict]:
    records: list[dict] = []
    for chapter, (_, first, last) in CHAPTERS.items():
        for page in range(first, last + 1):
            image = render(document, page)
            boards = marked_boards(image)
            for board, side in boards:
                number = len(records) + 1
                crop = root / "crops" / f"exercise-{number:03d}.png"
                save_crop(image, board, crop)
                records.append({
                    "id": f"exercise-{number:03d}", "exercise": number, "chapter": chapter, "sideToMove": side,
                    "masterPDFPage": page, "chapterPDFPage": page - first + 1,
                    "solutionMasterPage": solution_reference(document, page, board, [other.y for other, _ in boards]), "cropPath": str(crop),
                })
    return records


def solution_records(document, root: Path) -> list[dict]:
    records: list[dict] = []
    for page in range(SOLUTION_FIRST_PAGE, SOLUTION_LAST_PAGE + 1):
        image = render(document, page)
        for position, (board, side) in enumerate(marked_boards(image), 1):
            identifier = f"solution-{page:03d}-{position}"
            crop = root / "solution-crops" / f"{identifier}.png"
            save_crop(image, board, crop)
            records.append({"id": identifier, "masterPDFPage": page, "sideToMove": side, "cropPath": str(crop)})
    return records


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pdf")
    cli.add_argument("--output-root", default="tmp/endgame-workbook")
    cli.add_argument("--detect-only", action="store_true")
    cli.add_argument("--recognize-solutions", action="store_true")
    cli.add_argument("--retry-errors", action="store_true")
    args = cli.parse_args()
    root = Path(args.output_root)
    document = pdfium.PdfDocument(args.pdf)
    options = argparse.Namespace(endpoint=parser.DEFAULT_ENDPOINT, delay_seconds=5.2, retry_errors=args.retry_errors)

    if args.recognize_solutions:
        records = solution_records(document, root)
        print(f"{len(records)} solution boards found", flush=True)
        if not args.detect_only:
            parser.recognize_records(records, options, root / "solution-checkpoint.json")
        parser.write_json(root / "solution-positions.json", {"positions": records})
        print(f"{sum('piecePlacement' in r for r in records)} recognized")
        return

    records = exercise_records(document, root)
    missing = [r["exercise"] for r in records if not r["solutionMasterPage"]]
    print(f"{len(records)} exercises found (expected {EXERCISE_COUNT}); without a solution page: {missing}")
    for chapter in CHAPTERS:
        mine = [r["exercise"] for r in records if r["chapter"] == chapter]
        print(f"chapter {chapter}: {len(mine)} exercises ({mine[0]}-{mine[-1]})" if mine else f"chapter {chapter}: none")
    parser.write_json(root / "candidates.json", records)
    if args.detect_only:
        return
    if len(records) != EXERCISE_COUNT:
        raise SystemExit("exercise count is wrong; not sending anything to ChessOCR")
    parser.recognize_records(records, options, root / "recognition-checkpoint.json")
    chapters = [{"number": n, "name": name, "firstPage": first, "lastPage": last} for n, (name, first, last) in CHAPTERS.items()]
    parser.write_json(root / "positions.json", {"chapters": chapters, "positions": records})
    print(f"{sum('piecePlacement' in r for r in records)} recognized")


if __name__ == "__main__":
    main()
