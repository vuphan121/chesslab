#!/usr/bin/env python3
from __future__ import annotations

import parse_attack_defence as base

base.PDF = "book-sources/Grandmaster Preparation/Grandmaster Preparation Strategic Play - Jacob Aagaard.pdf"
base.ROOT = base.Path("tmp/strategic-play")
base.NAMES = ("Squares", "Pieces", "Prophylaxis", "Dynamics", "Fighting the Tide")
base.OPENER = base.re.compile(r"^Chapter\s?([1-5])$")
base.BOOK_PAGE_OFFSET = -1


def find_chapters(path: str = base.PDF) -> dict[int, tuple[str, int, int]]:
    ranges = ((34, 91), (92, 143), (144, 193), (194, 258), (260, 302))
    document = base.pdfium.PdfDocument(path)
    for number, (first, _) in enumerate(ranges, 1):
        text = document[first - 1].get_textpage().get_text_range()
        if base.NAMES[number - 1] not in text:
            raise SystemExit(f"page {first} does not open chapter {number}")
    return {number: (base.NAMES[number - 1], first, last) for number, (first, last) in enumerate(ranges, 1)}


base.find_chapters = find_chapters


if __name__ == "__main__":
    base.main()
