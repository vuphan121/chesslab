#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pymupdf
import pypdfium2 as pdfium

CHECK_SCALE = 3


def pixels(document: pdfium.PdfDocument, index: int) -> np.ndarray:
    return np.asarray(document[index].render(scale=CHECK_SCALE).to_pil().convert("RGB"))


def pack(document: pymupdf.Document) -> bytes:
    return document.tobytes(garbage=4, deflate=True, use_objstms=True)


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("usage: split_book_pages.py <chapter.pdf> <output-prefix>")
    source, prefix = sys.argv[1], sys.argv[2]
    raw = Path(source).read_bytes()
    chapter = pymupdf.open(stream=raw)
    original = pdfium.PdfDocument(raw)
    Path(prefix).parent.mkdir(parents=True, exist_ok=True)
    untrimmed = []
    for index in range(len(chapter)):
        single = pymupdf.open()
        single.insert_pdf(chapter, from_page=index, to_page=index)
        plain = pack(single)
        expected = pixels(original, index)
        trimmed = pymupdf.open(stream=plain)
        trimmed.subset_fonts()
        data = pack(trimmed)
        if not np.array_equal(expected, pixels(pdfium.PdfDocument(data), 0)):
            data = plain
            untrimmed.append(index + 1)
            if not np.array_equal(expected, pixels(pdfium.PdfDocument(data), 0)):
                sys.exit(f"{source}: page {index + 1} looks different after splitting")
        Path(f"{prefix}-page-{index + 1}.pdf").write_bytes(data)
    first = original[0]
    manifest = {"pages": len(chapter), "aspect": round(first.get_height() / first.get_width(), 4)}
    Path(f"{prefix}-pages.json").write_text(json.dumps(manifest), encoding="utf-8")
    if untrimmed:
        print(f"{source}: kept untrimmed because trimming changes them: {untrimmed}")


if __name__ == "__main__":
    main()
