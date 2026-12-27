#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

import pypdfium2 as pdfium

WIDTH = 1400
QUALITY = 75


def main() -> None:
    if len(sys.argv) < 4:
        sys.exit("usage: render_book_pages.py <chapter.pdf> <output-prefix> <page> [page ...]")
    source, prefix, pages = sys.argv[1], sys.argv[2], [int(value) for value in sys.argv[3:]]
    document = pdfium.PdfDocument(source)
    Path(prefix).parent.mkdir(parents=True, exist_ok=True)
    for number in pages:
        if not 1 <= number <= len(document):
            sys.exit(f"page {number} is outside {source} ({len(document)} pages)")
        page = document[number - 1]
        image = page.render(scale=WIDTH / page.get_width()).to_pil().convert("L")
        image.save(f"{prefix}-page-{number}.webp", "WEBP", quality=QUALITY)


if __name__ == "__main__":
    main()
