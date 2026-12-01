#!/usr/bin/env python3
"""Parse the Exercises chapter of 100 Endgame Patterns You Must Know (100 exercises plus solutions).

Exercise boards are on master pages 777-826, two per page, each with a side-to-move square. A solution
starts on the page whose text layer has its "Solution N" heading. Placements come from ChessOCR
(5.2 s apart, checkpointed). --recognize-solutions also reads the board that opens each solution, as a
second reading. Writes study.json and pdf/chapter-16.pdf (exercise pages followed by the solutions, so
"View solution" jumps inside one file). Nothing is written to Neon or B2.

    python parse_endgame100_exercises.py "book-sources/Endgames/100 Endgame Patterns You Must Know - Jesus de la Villa.pdf" [--detect-only]
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pypdfium2 as pdfium

import book_board_parser as parser
from parse_endgame_workbook import marked_boards, render, save_crop

CHAPTER = 16
CHAPTER_FIRST, EXERCISE_FIRST, EXERCISE_LAST, SOLUTION_FIRST, CHAPTER_LAST = 775, 777, 826, 827, 959
EXERCISE_COUNT = 100
SIDE_MISPRINTS = {98: "b"}


def solution_pages(document) -> dict[int, int]:
    pages: dict[int, int] = {}
    for page in range(SOLUTION_FIRST, CHAPTER_LAST + 1):
        for match in re.finditer(r"^\s*Solution\s+(\d+)\s*$", document[page - 1].get_textpage().get_text_range().replace("\r", ""), re.M):
            pages.setdefault(int(match.group(1)), page)
    return pages


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pdf")
    cli.add_argument("--output-root", default="tmp/eg100-ex")
    cli.add_argument("--detect-only", action="store_true")
    cli.add_argument("--recognize-solutions", action="store_true")
    cli.add_argument("--retry-errors", action="store_true")
    args = cli.parse_args()
    root = Path(args.output_root)
    document = pdfium.PdfDocument(args.pdf)
    options = argparse.Namespace(endpoint=parser.DEFAULT_ENDPOINT, delay_seconds=5.2, retry_errors=args.retry_errors)
    solutions = solution_pages(document)

    records = []
    for page in range(EXERCISE_FIRST, EXERCISE_LAST + 1):
        image = render(document, page)
        for board, side in marked_boards(image):
            number = len(records) + 1
            crop = root / "crops" / f"exercise-{number:03d}.png"
            save_crop(image, board, crop)
            records.append({
                "id": f"exercise-{number:03d}", "exercise": number, "sideToMove": side, "masterPDFPage": page,
                "chapterPDFPage": page - CHAPTER_FIRST + 1, "solutionMasterPage": solutions.get(number), "cropPath": str(crop),
            })
    missing = [r["exercise"] for r in records if not r["solutionMasterPage"]]
    print(f"{len(records)} exercises found (expected {EXERCISE_COUNT}); without a solution page: {missing}", flush=True)
    if len(records) != EXERCISE_COUNT or missing:
        raise SystemExit("detection is incomplete; not sending anything to ChessOCR")
    starts = [r["solutionMasterPage"] for r in records]
    if starts != sorted(starts):
        raise SystemExit("solution pages are out of order")

    second = []
    for record in records:
        page = record["solutionMasterPage"]
        text = document[page - 1].get_textpage().get_text_range()
        heading_count = len(re.findall(r"Solution\s+\d+\s*[\r\n]", text))
        boards = marked_boards(render(document, page))
        if heading_count == 1 and boards:
            board, side = boards[0]
            crop = root / "solution-crops" / f"solution-{record['exercise']:03d}.png"
            save_crop(render(document, page), board, crop)
            second.append({"id": f"solution-{record['exercise']:03d}", "exercise": record["exercise"], "sideToMove": side, "cropPath": str(crop)})
    print(f"{len(second)} solutions open with a marked board", flush=True)

    if args.detect_only:
        parser.write_json(root / "candidates.json", records)
        return
    if args.recognize_solutions:
        parser.recognize_records(second, options, root / "solution-checkpoint.json")
        parser.write_json(root / "solution-positions.json", {"positions": second})
        print(f"{sum('piecePlacement' in r for r in second)} solution boards recognized")
        return

    parser.recognize_records(records, options, root / "recognition-checkpoint.json")
    own_pages = SOLUTION_FIRST - CHAPTER_FIRST
    items = [{**r, "sideToMove": SIDE_MISPRINTS.get(r["exercise"], r["sideToMove"]), "solutionPage": r["solutionMasterPage"] - CHAPTER_FIRST + 1} for r in records]
    assert all(own_pages < item["solutionPage"] <= CHAPTER_LAST - CHAPTER_FIRST + 1 for item in items)
    parser.write_json(root / "study.json", {"chapter": CHAPTER, "items": items})
    part = pdfium.PdfDocument.new()
    part.import_pages(document, list(range(CHAPTER_FIRST - 1, CHAPTER_LAST)))
    (root / "pdf").mkdir(parents=True, exist_ok=True)
    path = root / "pdf" / f"chapter-{CHAPTER}.pdf"
    part.save(path)
    print(f"{sum('piecePlacement' in r for r in records)} recognized; wrote {path} ({path.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
