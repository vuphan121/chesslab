#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pypdfium2 as pdfium

from parse_naroditsky import BOOKS

EXERCISES = {
    "mastering-positional-chess": {
        44: (1, [1, 2]), 95: (2, [1, 2, 3]), 121: (3, [1, 2, 3]), 187: (4, [1, 2, 3, 4]), 205: (5, [1, 2]), 233: (6, [1, 2]),
    },
    "mastering-complex-endgames": {
        51: (2, [1, 2, 3]), 77: (2, [4, 5, 6]), 93: (3, [1, 2]), 115: (3, [3, 4]), 141: (3, [5, 6, 7]),
        171: (4, [1, 2, 3, 4]), 196: (5, [1, 2]), 214: (5, [3, 4]), 260: (5, [5, 6, 7]),
    },
}
ROW_MAJOR_PAGES = {"mastering-positional-chess": set(), "mastering-complex-endgames": {51, 77, 93, 115, 141, 196, 214, 260}}
SOLUTION_PAGES = {
    "mastering-positional-chess": {
        (1, 1): 234, (1, 2): 234, (2, 1): 234, (2, 2): 234, (2, 3): 235, (3, 1): 235, (3, 2): 235, (3, 3): 235,
        (4, 1): 236, (4, 2): 236, (4, 3): 236, (4, 4): 236, (5, 1): 237, (5, 2): 237, (6, 1): 237, (6, 2): 237,
    },
    "mastering-complex-endgames": {
        (2, 1): 294, (2, 2): 294, (2, 3): 294, (2, 4): 295, (2, 5): 295, (2, 6): 296, (3, 1): 296, (3, 2): 296,
        (3, 3): 297, (3, 4): 297, (3, 5): 297, (3, 6): 298, (3, 7): 298, (4, 1): 299, (4, 2): 299, (4, 3): 299,
        (4, 4): 300, (5, 1): 300, (5, 2): 301, (5, 3): 301, (5, 4): 301, (5, 5): 302, (5, 6): 302, (5, 7): 302,
    },
}
SOLUTION_APPENDIX = {
    "mastering-positional-chess": {1: (234, 234), 2: (234, 235), 3: (235, 235), 4: (236, 236), 5: (237, 237), 6: (237, 237)},
    "mastering-complex-endgames": {2: (294, 296), 3: (296, 299), 4: (299, 300), 5: (300, 302)},
}


CORRECTIONS = {
    ("mastering-positional-chess", "ch4-p177-01"): "rnbq1rk1/pp2p1bp/2pp1np1/5p2/2PP4/1P3NP1/PB2PPBP/RN1Q1RK1",
}


PRINTED_FROM_BLACK_SIDE = {("mastering-complex-endgames", 3, 5), ("mastering-complex-endgames", 3, 6)}


def rotate(placement: str) -> str:
    return "/".join(rank[::-1] for rank in placement.split("/")[::-1])


def reading_order(records, row_major_pages):
    def key(record):
        x0, y0 = record["bbox"][:2]
        if record["masterPDFPage"] in row_major_pages:
            return (record["masterPDFPage"], y0 // 200, x0)
        return (record["masterPDFPage"], 0, record["diagramNumber"])

    return sorted(records, key=key)


def main() -> None:
    cli = argparse.ArgumentParser()
    cli.add_argument("book", choices=BOOKS)
    args = cli.parse_args()
    book = BOOKS[args.book]
    root = Path("tmp") / args.book
    (root / "pdf").mkdir(parents=True, exist_ok=True)
    document = pdfium.PdfDocument(book["pdf"])
    chapters = []
    for number, (name, first, last) in book["chapters"].items():
        records = json.loads((root / f"chapter-{number}" / "positions.json").read_text(encoding="utf-8"))["positions"]
        appendix = SOLUTION_APPENDIX[args.book].get(number)
        lessons, exercises, seen = [], [], {}
        for record in reading_order(records, ROW_MAJOR_PAGES[args.book]):
            item = {key: record.get(key) for key in ("diagramNumber", "piecePlacement", "sideToMove", "bookPage", "masterPDFPage", "chapterPDFPage")}
            item["piecePlacement"] = CORRECTIONS.get((args.book, record["id"]), item["piecePlacement"])
            group = EXERCISES[args.book].get(record["masterPDFPage"])
            if group is None:
                lessons.append(item)
                continue
            chapter, labels = group
            index = seen.get(record["masterPDFPage"], 0)
            seen[record["masterPDFPage"]] = index + 1
            if chapter != number or index >= len(labels):
                raise SystemExit(f"page {record['masterPDFPage']}: unexpected exercise board")
            item["exercise"] = labels[index]
            if (args.book, number, labels[index]) in PRINTED_FROM_BLACK_SIDE:
                item["piecePlacement"] = rotate(item["piecePlacement"])
            item["solutionPage"] = last - first + 2 + SOLUTION_PAGES[args.book][(number, labels[index])] - appendix[0]
            exercises.append(item)
        for page, (chapter, labels) in EXERCISES[args.book].items():
            if chapter == number and seen.get(page) != len(labels):
                raise SystemExit(f"page {page}: expected {len(labels)} exercises, found {seen.get(page, 0)}")
        exercises.sort(key=lambda item: item["exercise"])
        chapters.append({"number": number, "name": name, "items": lessons + exercises})
        pages = list(range(first - 1, last))
        if appendix:
            pages += list(range(appendix[0] - 1, appendix[1]))
        part = pdfium.PdfDocument.new()
        part.import_pages(document, pages)
        part.save(root / "pdf" / f"chapter-{number}.pdf")
        print(f"chapter {number} {name}: {len(lessons)} lessons, {len(exercises)} exercises, {len(pages)} PDF pages")
    (root / "study.json").write_text(json.dumps({"chapters": chapters}, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
