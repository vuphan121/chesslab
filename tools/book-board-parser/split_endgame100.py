#!/usr/bin/env python3
"""Split the 100 Endgame Patterns PDF into the per-chapter PDFs the reader streams (chapter-N.pdf, N = 1..15).

Ranges come from tmp/endgame100/structure.json (written by parse_endgame100.py).
"""

import json
import sys
from pathlib import Path

import pypdfium2 as pdfium

source, structure, output = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
output.mkdir(parents=True, exist_ok=True)
document = pdfium.PdfDocument(source)
for chapter in json.loads(structure.read_text(encoding="utf-8"))["chapters"]:
    part = pdfium.PdfDocument.new()
    part.import_pages(document, list(range(chapter["firstPage"] - 1, chapter["lastPage"])))
    path = output / f"chapter-{chapter['number']}.pdf"
    part.save(path)
    print(path, chapter["name"], chapter["lastPage"] - chapter["firstPage"] + 1, "pages", path.stat().st_size // 1024, "KB")
