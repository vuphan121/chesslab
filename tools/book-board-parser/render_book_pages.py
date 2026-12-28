#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

import pypdfium2 as pdfium

WIDTH = 1200
QUALITY = 60


def main() -> None:
    if len(sys.argv) < 4:
        sys.exit("usage: render_book_pages.py <chapter.pdf> <output-prefix> all|<page> [page ...]")
    source, prefix, wanted = sys.argv[1], sys.argv[2], sys.argv[3:]
    document = pdfium.PdfDocument(source)
    everything = wanted == ["all"]
    pages = range(1, len(document) + 1) if everything else [int(value) for value in wanted]
    Path(prefix).parent.mkdir(parents=True, exist_ok=True)
    for number in pages:
        if not 1 <= number <= len(document):
            sys.exit(f"page {number} is outside {source} ({len(document)} pages)")
        page = document[number - 1]
        image = page.render(scale=WIDTH / page.get_width()).to_pil().convert("L")
        image.save(f"{prefix}-page-{number}.webp", "WEBP", quality=QUALITY)
    if everything:
        first = document[0]
        manifest = {"pages": len(document), "aspect": round(first.get_height() / first.get_width(), 4)}
        Path(f"{prefix}-pages.json").write_text(json.dumps(manifest), encoding="utf-8")


if __name__ == "__main__":
    main()
