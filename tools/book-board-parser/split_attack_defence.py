#!/usr/bin/env python3
from __future__ import annotations

import pypdfium2 as pdfium

from parse_attack_defence import PDF, ROOT, find_chapters


def main() -> None:
    output = ROOT / "pdf"
    output.mkdir(parents=True, exist_ok=True)
    document = pdfium.PdfDocument(PDF)
    for number, (name, first, last) in find_chapters().items():
        part = pdfium.PdfDocument.new()
        part.import_pages(document, list(range(first - 1, last)))
        path = output / f"chapter-{number}.pdf"
        part.save(path)
        print(path, name, last - first + 1, "pages", path.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
