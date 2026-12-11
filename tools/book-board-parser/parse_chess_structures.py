#!/usr/bin/env python3
"""Parse Chess Structures - A Grandmaster Guide (Mauricio Flores Rios), chapter by chapter.

Resumable offline batch runner built on book_board_parser. Master PDF page =
printed page + 2. Single-column pages, so the default top-to-bottom board order
is already reading order. Boards are located with OpenCV and read by ChessOCR;
nothing is hand-read and nothing is written to Neon.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import book_board_parser as parser

BOOK_PAGE_OFFSET = -2
BOOK_PAGE_OFFSET_LATE = 0

CHAPTERS: dict[int, tuple[str, int, int]] = {
    0: ("Introduction", 11, 13),
    1: ("The Isolani", 14, 37),
    2: ("Hanging Pawns", 38, 52),
    3: ("Caro-Kann Formation", 53, 70),
    4: ("Slav Formation", 71, 87),
    5: ("The Carlsbad Formation", 88, 104),
    6: ("Stonewall", 105, 123),
    7: ("Gruenfeld Centre", 124, 139),
    8: ("Najdorf Type I", 140, 156),
    9: ("Najdorf Type II", 157, 179),
    10: ("The Hedgehog", 180, 206),
    11: ("The Maroczy", 207, 225),
    12: ("Asymmetric Benoni", 226, 241),
    13: ("Symmetric Benoni", 242, 260),
    14: ("KID Type I", 261, 280),
    15: ("KID Type II", 281, 296),
    16: ("KID Type III", 297, 322),
    17: ("Open KID", 323, 337),
    18: ("KID Complex", 338, 352),
    19: ("French Type I", 353, 363),
    20: ("French Type II", 364, 382),
    21: ("French Type III", 383, 399),
    22: ("Various Structures", 400, 423),
    23: ("Exercises", 424, 436),
    24: ("Solutions", 437, 459),
}


def chapter_args(args: argparse.Namespace, chapter: int, first: int, last: int, recognize: bool) -> argparse.Namespace:
    return argparse.Namespace(
        pdf=args.pdf, chapter=chapter, first_master_page=first, last_master_page=last,
        output=str(Path(args.output_root) / f"chapter-{chapter}"),
        book_page_offset=BOOK_PAGE_OFFSET if chapter < 12 else BOOK_PAGE_OFFSET_LATE, diagram_start=1, dpi=200, minimum_board_edge=175, crop_margin=0.035,
        recognize=recognize, endpoint=parser.DEFAULT_ENDPOINT, delay_seconds=5.2, retry_errors=args.retry_errors,
        validate_api=None, validate_book_id="chess-structures", env_file="backend/.env",
    )


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pdf")
    cli.add_argument("--output-root", default="tmp/chess-structures")
    cli.add_argument("--chapters", default=",".join(str(c) for c in CHAPTERS))
    cli.add_argument("--retry-errors", action="store_true")
    cli.add_argument("--detect-only", action="store_true", help="locate boards and write candidates only; no ChessOCR calls")
    args = cli.parse_args()
    for chapter in (int(c) for c in args.chapters.split(",")):
        _, first, last = CHAPTERS[chapter]
        current = chapter_args(args, chapter, first, last, not args.detect_only)
        output = Path(current.output)
        candidates = output / "candidates.json"
        records = json.loads(candidates.read_text(encoding="utf-8")) if candidates.exists() else parser.build_candidates(current)
        parser.write_json(candidates, records)
        if args.detect_only:
            print(f"chapter {chapter}: {len(records)} boards detected", flush=True)
            continue
        parser.recognize_records(records, current, output / "recognition-checkpoint.json")
        parser.write_json(output / "positions.json", {"chapter": chapter, "positions": records})
        print(f"chapter {chapter}: {len(records)} boards, {sum('piecePlacement' in r for r in records)} recognized", flush=True)


if __name__ == "__main__":
    main()
