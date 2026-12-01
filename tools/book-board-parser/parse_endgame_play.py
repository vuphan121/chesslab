#!/usr/bin/env python3
from __future__ import annotations

import parse_attack_defence as base

base.PDF = "book-sources/Grandmaster Preparation/Grandmaster Preparation Endgame Play - Jacob Aagaard.pdf"
base.ROOT = base.Path("tmp/endgame-play")
base.NAMES = (
    "Pawn Endings", "Simple Minor Piece Endings", "Simple Rook Endings", "Opposite-Coloured Bishops",
    "Challenging Rook Endings", "Endings with Queens", "Complex Minor Piece Endings", "Complex Rook Endings",
    "Rook and Bishop Endings", "Tactical Endings", "Fortresses", "Strategic Endings",
)
base.BOOK_PAGE_OFFSET = -2
RANGES = (
    (21, 38), (39, 52), (53, 79), (81, 111), (113, 151), (153, 172),
    (173, 200), (201, 235), (237, 261), (263, 286), (287, 324), (325, 370),
)


def find_chapters(path: str = base.PDF) -> dict[int, tuple[str, int, int]]:
    document = base.pdfium.PdfDocument(path)
    for number, (first, _) in enumerate(RANGES, 1):
        text = document[first - 1].get_textpage().get_text_range()
        if "Chapter" not in text:
            raise SystemExit(f"page {first} does not open chapter {number}")
    return {number: (base.NAMES[number - 1], first, last) for number, (first, last) in enumerate(RANGES, 1)}


base.find_chapters = find_chapters


if __name__ == "__main__":
    base.main()
