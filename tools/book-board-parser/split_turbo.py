#!/usr/bin/env python3
"""Split a Turbo-Charge Your Tactics book into the chapter PDFs the reader streams.

An app chapter is one exercise chapter plus the solutions chapter after it, as original pages, so
an exercise opens on its own page and "View solution" jumps forward inside the same file. Page
ranges come from positions.json (parse_turbo.py). Writes pdf/chapter-N.pdf next to it.

    python tools/book-board-parser/split_turbo.py <volume 1|2> <pdf>
"""

import argparse
import json
from pathlib import Path

import pypdfium2 as pdfium


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("volume", type=int, choices=(1, 2))
    cli.add_argument("pdf")
    cli.add_argument("--root")
    args = cli.parse_args()
    root = Path(args.root or f"tmp/turbo{args.volume}")
    document = pdfium.PdfDocument(args.pdf)
    parsed = json.loads((root / "positions.json").read_text(encoding="utf-8"))
    (root / "pdf").mkdir(parents=True, exist_ok=True)
    for chapter in parsed["chapters"]:
        first, last = chapter["firstPage"], chapter["lastPage"]
        part = pdfium.PdfDocument.new()
        part.import_pages(document, list(range(first - 1, last)))
        path = root / "pdf" / f"chapter-{chapter['number']}.pdf"
        part.save(path)
        print(path, chapter["name"], len(part), "pages", path.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
