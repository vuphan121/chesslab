#!/usr/bin/env python3
"""Split the Chess Structures PDF into the per-chapter PDFs the reader streams (chapter-N.pdf, N = 1..24)."""

import sys
from pathlib import Path

import pypdfium2 as pdfium

from parse_chess_structures import CHAPTERS

source, output = Path(sys.argv[1]), Path(sys.argv[2])
output.mkdir(parents=True, exist_ok=True)
document = pdfium.PdfDocument(source)
for number, (name, first, last) in CHAPTERS.items():
    if number == 0:
        continue
    part = pdfium.PdfDocument.new()
    part.import_pages(document, list(range(first - 1, last)))
    path = output / f"chapter-{number}.pdf"
    part.save(path)
    print(path, name, last - first + 1, "pages", path.stat().st_size // 1024, "KB")
