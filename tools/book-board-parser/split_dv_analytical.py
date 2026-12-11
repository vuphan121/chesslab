#!/usr/bin/env python3
"""Cut Dvoretsky's Analytical Manual into chapter PDFs (chapter-N.pdf, N = 1..33).

    python tools/book-board-parser/split_dv_analytical.py tmp/dvam/source.pdf tmp/dvam/pdf

Chapter ranges come from the printed contents (printed page = PDF page + 1); the Part title pages (85, 147, 206, 320)
are left out of the chapters and picked up by book_sections.py. Writes structure.json next to the pdf folder.
"""
import json
import sys
from pathlib import Path

import pypdfium2 as pdfium

from parse_dv_analytical import CHAPTERS, PAGE_OFFSET, chapter_range


def main() -> None:
    source = pdfium.PdfDocument(sys.argv[1])
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    structure = {}
    for index, (number, name, _start) in enumerate(CHAPTERS):
        first, last = chapter_range(index)
        pages = [p + PAGE_OFFSET - 1 for p in range(first, last + 1)]
        part = pdfium.PdfDocument.new()
        part.import_pages(source, pages)
        part.save(out / f"chapter-{number}.pdf")
        structure[str(number)] = {"name": name, "mainPages": len(pages)}
        print(f"chapter {number} {name}: {len(pages)} pages")
    (out.parent / "structure.json").write_text(json.dumps(structure, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
