#!/usr/bin/env python3
"""Split a How to Study Chess on Your Own workbook into the chapter PDFs the reader streams.

Each chapter is its plain page range followed by one question page per exercise (heading, diagram and
question, cut just above the solution marker), because the books print each solution right under its
question. An exercise opens on its question page; "View solution" jumps to the original page.
Writes pdf/chapter-N.pdf and study.json next to positions.json.

    python split_study_workbook.py <volume 1|2|3> <pdf>
"""

import argparse
import json
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image

DPI = 130
SCALE = DPI / 72
FOOTER = 30
MARGIN = 36


def cut(document, number: int, top: float | None, bottom: float | None, headroom: float = 8) -> Image.Image:
    page = document[number - 1]
    height = page.get_size()[1]
    image = page.render(scale=SCALE).to_pil().convert("RGB")
    first = 0 if top is None else max(0, round((height - top - headroom) * SCALE))
    last = round((height - (FOOTER if bottom is None else bottom + 6)) * SCALE)
    return image.crop((0, first, image.width, max(last, first + 1)))


def trim(image: Image.Image) -> Image.Image | None:
    box = image.convert("L").point(lambda value: 255 if value < 245 else 0).getbbox()
    return None if box is None else image.crop((0, box[1], image.width, box[3]))


def question_pages(document, entry: dict, headroom: float) -> list[Image.Image]:
    start, end = entry["startPage"], entry["endPage"]
    if start == end:
        segments = [cut(document, start, entry["startTop"], entry["endTop"], headroom)]
    else:
        segments = [
            cut(document, start, entry["startTop"], None, headroom),
            *(cut(document, n, None, None) for n in range(start + 1, end)),
            cut(document, end, None, entry["endTop"]),
        ]
    width, height = (round(value * SCALE) for value in document[start - 1].get_size())
    sheets, sheet, offset = [], None, 0
    for piece in filter(None, map(trim, segments)):
        if piece.height > height - 2 * MARGIN:
            raise SystemExit(f"{entry['id']}: question block is taller than a page")
        if sheet is None or offset + piece.height > height - MARGIN:
            sheet = Image.new("RGB", (width, height), "white")
            sheets.append(sheet)
            offset = MARGIN
        sheet.paste(piece, (0, offset))
        offset += piece.height + MARGIN // 2
    return sheets


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("volume", type=int, choices=(1, 2, 3))
    cli.add_argument("pdf")
    cli.add_argument("--root")
    args = cli.parse_args()
    root = Path(args.root or f"tmp/workbook{args.volume}")
    document = pdfium.PdfDocument(args.pdf)
    parsed = json.loads((root / "positions.json").read_text(encoding="utf-8"))
    (root / "pdf").mkdir(parents=True, exist_ok=True)
    chapters = []
    for chapter in parsed["chapters"]:
        number, first, last = chapter["number"], chapter["firstPage"], chapter["lastPage"]
        items = sorted((dict(r) for r in parsed["positions"] if r["chapter"] == number), key=lambda r: r["boardIndex"])
        length = last - first + 1
        sheets: list[Image.Image] = []
        for record in items:
            pages = question_pages(document, record, 1 if args.volume == 3 else 8)
            record["chapterPDFPage"] = length + len(sheets) + 1
            record["solutionPage"] = record["solutionMasterPage"] - first + 1
            sheets += pages
        part = pdfium.PdfDocument.new()
        part.import_pages(document, list(range(first - 1, last)))
        extra = root / "pdf" / f"questions-{number}.pdf"
        sheets[0].save(extra, save_all=True, append_images=sheets[1:], resolution=DPI)
        part.import_pages(pdfium.PdfDocument(extra))
        path = root / "pdf" / f"chapter-{number}.pdf"
        part.save(path)
        print(path, chapter["name"], len(part), "pages", len(sheets), "question pages", path.stat().st_size // 1024, "KB")
        chapters.append({"number": number, "name": chapter["name"], "items": items})
    (root / "study.json").write_text(json.dumps({"chapters": chapters}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
