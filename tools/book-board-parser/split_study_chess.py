#!/usr/bin/env python3
"""Split How to Study Chess on Your Own into the chapter PDFs the reader streams.

Each chapter is its plain page range. The ebook prints each exercise's solution right under its
question, so a chapter with exercises gets one extra page per exercise at the end, holding only the
header, diagram and question (cut at the "Show/Hide Solution" button). "View solution" jumps back to
the original page. Preview questions need no extra page: their answers are later in the chapter.
A chapter with no positions is skipped, so book_sections.py serves its pages as a section.
Writes pdf/chapter-N.pdf and study.json next to positions.json.

    python split_study_chess.py "book-sources/How to Study Chess on Your Own/How To Study Chess On Your Own - Davorin Kuljasevic.pdf"
"""

import json
import sys
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image

from parse_study_chess import CHAPTERS

DPI = 150
SCALE = DPI / 72
FOOTER = 30
MARGIN = 36

root = Path(sys.argv[2] if len(sys.argv) > 2 else "tmp/study-chess")
document = pdfium.PdfDocument(sys.argv[1])
parsed = json.loads((root / "positions.json").read_text(encoding="utf-8"))
(root / "pdf").mkdir(parents=True, exist_ok=True)


def cut(number: int, top: float | None, bottom: float | None) -> Image.Image:
    page = document[number - 1]
    height = page.get_size()[1]
    image = page.render(scale=SCALE).to_pil().convert("RGB")
    first = 0 if top is None else max(0, round((height - top - 8) * SCALE))
    last = round((height - (FOOTER if bottom is None else bottom + 6)) * SCALE)
    return image.crop((0, first, image.width, max(last, first + 1)))


def trim(image: Image.Image) -> Image.Image | None:
    box = image.convert("L").point(lambda value: 255 if value < 245 else 0).getbbox()
    return None if box is None else image.crop((0, box[1], image.width, box[3]))


def question_pages(entry: dict) -> list[Image.Image]:
    start, end = entry["startPage"], entry["endPage"]
    if start == end:
        segments = [cut(start, entry["startTop"], entry["endTop"])]
    else:
        segments = [cut(start, entry["startTop"], None), *(cut(n, None, None) for n in range(start + 1, end)), cut(end, None, entry["endTop"])]
    width, height = (round(value * SCALE) for value in document[start - 1].get_size())
    sheets, sheet, offset = [], None, 0
    for piece in filter(None, map(trim, segments)):
        if sheet is None or offset + piece.height > height - MARGIN:
            sheet = Image.new("RGB", (width, height), "white")
            sheets.append(sheet)
            offset = MARGIN
        sheet.paste(piece, (0, offset))
        offset += piece.height + MARGIN // 2
    return sheets


chapters = []
for chapter, (name, first, last) in CHAPTERS.items():
    items = [dict(record) for record in parsed["positions"] if record["chapter"] == chapter]
    if not items:
        continue
    items.sort(key=lambda record: record["boardIndex"])
    length = last - first + 1
    sheets: list[Image.Image] = []
    for record in items:
        if record["kind"] == "preview":
            record["solutionPage"] = record["solutionMasterPage"] - first + 1
        if record["kind"] == "exercise":
            record["chapterPDFPage"] = length + len(sheets) + 1
            record["solutionPage"] = record["solutionMasterPage"] - first + 1
            sheets += question_pages(record)
    part = pdfium.PdfDocument.new()
    part.import_pages(document, list(range(first - 1, last)))
    if sheets:
        extra_path = root / "pdf" / f"questions-{chapter}.pdf"
        sheets[0].save(extra_path, save_all=True, append_images=sheets[1:], resolution=DPI)
        part.import_pages(pdfium.PdfDocument(extra_path))
    path = root / "pdf" / f"chapter-{chapter}.pdf"
    part.save(path)
    print(path, name, len(part), "pages", len(sheets), "question pages", path.stat().st_size // 1024, "KB")
    chapters.append({"number": chapter, "name": name, "items": items})
(root / "study.json").write_text(json.dumps({"chapters": chapters}, indent=1), encoding="utf-8")
