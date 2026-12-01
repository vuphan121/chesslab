#!/usr/bin/env python3
"""Split Chess Imbalances into the chapter PDFs the reader streams.

Chapters 1 to 10 are plain page ranges. The ebook prints each solution right under its question, so
chapter-11.pdf starts with one page per exercise holding only the header, diagram and question (cut at
the "Show/Hide Solution" button), followed by the original chapter pages, which "View solution" opens.
Writes pdf/chapter-N.pdf and study.json next to positions.json.

    python split_chess_imbalances.py "book-sources/Mauricio Flores Rios/Chess Imbalances A Grandmaster Guide - Mauricio Flores Rios.pdf"
"""

import json
import sys
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image

from parse_chess_imbalances import CHAPTERS, EXERCISE_CHAPTER, EXERCISE_COUNT, find_headers, reading_order

DPI = 150
SCALE = DPI / 72
FOOTER = 22
MARGIN = 36

root = Path(sys.argv[2] if len(sys.argv) > 2 else "tmp/chess-imbalances")
document = pdfium.PdfDocument(sys.argv[1])
parsed = json.loads((root / "positions.json").read_text(encoding="utf-8"))
(root / "pdf").mkdir(parents=True, exist_ok=True)

events = reading_order(document)
headers = find_headers(events)
exercises = {}
for index, header in headers.items():
    if header["exercise"] is None or header["page"] < CHAPTERS[EXERCISE_CHAPTER][1]:
        continue
    question = []
    for event in events[index + 2:]:
        if event["kind"] != "text":
            continue
        if event["text"].startswith("Show/Hide"):
            exercises[header["exercise"]] = {"startPage": header["page"], "startTop": header["top"], "endPage": event["page"], "endTop": event["top"], "question": " ".join(question)}
            break
        question.append(event["text"])
assert sorted(exercises) == list(range(1, EXERCISE_COUNT + 1)), sorted(exercises)


def cut(number: int, top: float | None, bottom: float | None) -> Image.Image:
    page = document[number - 1]
    height = page.get_size()[1]
    image = page.render(scale=SCALE).to_pil().convert("RGB")
    first = 0 if top is None else max(0, round((height - top - 8) * SCALE))
    last = round((height - (FOOTER if bottom is None else bottom + 8)) * SCALE)
    return image.crop((0, first, image.width, last))


def trim(image: Image.Image) -> Image.Image | None:
    box = image.convert("L").point(lambda value: 255 if value < 245 else 0).getbbox()
    return None if box is None else image.crop((0, box[1], image.width, box[3]))


pages = []
for number in range(1, EXERCISE_COUNT + 1):
    entry = exercises[number]
    if entry["startPage"] == entry["endPage"]:
        segments = [cut(entry["startPage"], entry["startTop"], entry["endTop"])]
    else:
        assert entry["endPage"] == entry["startPage"] + 1, (number, entry)
        segments = [cut(entry["startPage"], entry["startTop"], None), cut(entry["endPage"], None, entry["endTop"])]
    segments = [piece for piece in map(trim, segments) if piece is not None]
    width, height = (round(value * SCALE) for value in document[entry["startPage"] - 1].get_size())
    sheet = Image.new("RGB", (width, height), "white")
    offset = MARGIN
    for piece in segments:
        sheet.paste(piece, (0, offset))
        offset += piece.height + MARGIN // 2
    assert offset <= height, (number, offset, height)
    pages.append(sheet)
questions_path = root / "pdf" / "exercise-pages.pdf"
pages[0].save(questions_path, save_all=True, append_images=pages[1:], resolution=DPI)

for chapter, (name, first, last) in CHAPTERS.items():
    part = pdfium.PdfDocument.new()
    if chapter == EXERCISE_CHAPTER:
        questions = pdfium.PdfDocument(questions_path)
        part.import_pages(questions)
    part.import_pages(document, list(range(first - 1, last)))
    path = root / "pdf" / f"chapter-{chapter}.pdf"
    part.save(path)
    print(path, name, len(part), "pages", path.stat().st_size // 1024, "KB")

chapters = []
for chapter, (name, first, _) in CHAPTERS.items():
    items = [dict(record) for record in parsed["positions"] if record["chapter"] == chapter]
    if chapter == EXERCISE_CHAPTER:
        items.sort(key=lambda record: record["number"])
        for record in items:
            entry = exercises[record["number"]]
            record["chapterPDFPage"] = record["number"]
            record["solutionPage"] = EXERCISE_COUNT + entry["endPage"] - first + 1
            record["question"] = entry["question"]
    chapters.append({"number": chapter, "name": name, "items": items})
(root / "study.json").write_text(json.dumps({"chapters": chapters}, indent=1), encoding="utf-8")
