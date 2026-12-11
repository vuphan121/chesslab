#!/usr/bin/env python3
"""Group the Attack and Defence boards by chapter, add labels from the page OCR and write the chapter PDFs.

    python tools/book-board-parser/assemble_dv_attack_defence.py <source.pdf>

Needs tmp/dvaa/boards.json (parse_dv_attack_defence.py) and tmp/dvaa/pages.json (ocr_pages.py).
Writes tmp/dvaa/chapter-N/positions.json, tmp/dvaa/pdf/chapter-N.pdf and tmp/dvaa/structure.json.

Spread S (a PDF page) holds book pages 2S-4 (left) and 2S-3 (right). A chapter PDF is its own spreads; chapters 1, 4
and 11 also get the spreads of their exercise solutions (book pages 269-272, 273-275, 276-281), so an exercise's
solutionPage is inside the chapter PDF. Exercise boards are the ones captioned "N." under an "Exercises" heading;
the matching solution heading "N. Players..." is found in order in the chapter's solution pages.
"""
import json
import re
import sys
from pathlib import Path

import cv2
import numpy as np
import pypdfium2 as pdfium

from side_letter import side_below

ROOT = Path("tmp/dvaa")
RATIO = 200 / 72 / 1.5
CHAPTERS = [
    (1, "The Technique of Analysis and Decision-Taking", 11), (2, "Wandering in the Jungle", 38),
    (3, "Visual Imagination and Chess Analysis", 46), (4, "How Chess Intuition Develops", 53),
    (5, "Chess in the Style of Jazz", 76), (6, "Practical Chances in Chess", 100),
    (7, "Is it Worth Complicating?", 110), (8, "Thoughts about a Book", 127),
    (9, "Missed Brilliancy Prizes", 151), (10, "A Controversial Position", 176),
    (11, "Attacking after Castling on Opposite Wings", 182), (12, "Training Session: Making Difficult Choices", 199),
    (13, "Virtuoso Defence", 216), (14, "Errors and What Lies Behind Them", 231),
    (15, "Analysis of a Game", 238), (16, "Some Achievements of Our Pupils", 251),
]
BOOK_END = 268
SOLUTIONS = {1: (269, 272), 4: (273, 275), 11: (276, 281)}


def spread_of(page: int) -> int:
    return (page + 4) // 2


def main() -> None:
    boards = json.loads((ROOT / "boards.json").read_text(encoding="utf-8"))
    pages = json.loads((ROOT / "pages.json").read_text(encoding="utf-8"))
    source = pdfium.PdfDocument(sys.argv[1])
    (ROOT / "pdf").mkdir(exist_ok=True)

    def tokens(spread):
        out = []
        for (x0, y0, x1, y1), text in pages[str(spread)]:
            out.append((x0 * RATIO, y0 * RATIO, x1 * RATIO, y1 * RATIO, text.strip()))
        return out

    def book_page(spread, x, width):
        return 2 * spread - 4 if x < width / 2 else 2 * spread - 3

    solution_heading = {}
    for chapter, (first, last) in SOLUTIONS.items():
        found = {}
        for spread in range(spread_of(first), spread_of(last) + 1):
            width = boards[0]["spreadWidth"]
            for x0, y0, x1, y1, text in tokens(spread):
                m = re.match(r"^(\d{1,2})\.\s*[A-Z]", text)
                if m and first <= book_page(spread, x0, width) <= last and int(m[1]) not in found:
                    found[int(m[1])] = spread
        solution_heading[chapter] = found
        print(f"chapter {chapter} solutions found: {len(found)}", flush=True)

    structure = {}
    for index, (number, name, start) in enumerate(CHAPTERS):
        end = CHAPTERS[index + 1][2] - 1 if index + 1 < len(CHAPTERS) else BOOK_END
        first_spread, last_spread = spread_of(start), spread_of(end)
        sol_first = sol_last = None
        spreads = list(range(first_spread, last_spread + 1))
        if number in SOLUTIONS:
            sol_first, sol_last = spread_of(SOLUTIONS[number][0]), spread_of(SOLUTIONS[number][1])
            spreads += list(range(sol_first, sol_last + 1))
        part = pdfium.PdfDocument.new()
        part.import_pages(source, [s - 1 for s in spreads])
        part.save(ROOT / "pdf" / f"chapter-{number}.pdf")
        main_pages = last_spread - first_spread + 1
        structure[str(number)] = {"name": name, "firstPage": first_spread, "lastPage": last_spread, "mainPages": main_pages,
                                  "solutionFirst": sol_first}
        records = []
        exercises_from = None
        for spread in range(first_spread, last_spread + 1):
            toks = tokens(spread)
            image = cv2.cvtColor(np.array(source[spread - 1].render(scale=200 / 72).to_pil().convert("RGB")), cv2.COLOR_RGB2BGR)
            width = boards[0]["spreadWidth"]
            heading = [t for t in toks if t[4].lower().rstrip(".") in ("exercises", "exercise")]
            for board in [b for b in boards if b["masterPDFPage"] == spread]:
                x0, y0, x1, y1 = board["bbox"]
                page = book_page(spread, (x0 + x1) / 2, width)
                if not start <= page <= end:
                    continue
                side = None
                exercise = None
                for tx0, ty0, tx1, ty1, text in toks:
                    cy = (ty0 + ty1) / 2
                    cx = (tx0 + tx1) / 2
                    if not (x0 - 60 <= cx <= x1 + 60 and y1 - 10 <= cy <= y1 + 140):
                        continue
                    m = re.match(r"^(\d{1,2})\.\s*(.*)$", text)
                    if m and number in SOLUTIONS and re.match(r"^(white|black|evaluate|how|what|who|find)", m[2].lower()):
                        exercise = int(m[1])
                        low = m[2].lower()
                        side = "w" if low.startswith("white") else "b" if low.startswith("black") else side
                        if side is None and low:
                            side = "w"
                    elif re.fullmatch(r"[WB]", text) and side is None:
                        side = text.lower()
                if side is None:
                    side = side_below(image, board["bbox"])
                records.append({
                    "id": f"ch{number}-s{spread:03d}-{board['id'][-2:]}", "chapter": number, "exercise": exercise,
                    "sideToMove": side, "piecePlacement": board.get("piecePlacement"),
                    "solutionSpread": solution_heading.get(number, {}).get(exercise) if exercise else None,
                    "bookPage": page, "masterPDFPage": spread,
                    "chapterPDFPage": spread - first_spread + 1, "bbox": board["bbox"],
                })
        records.sort(key=lambda r: (r["masterPDFPage"], r["bbox"][0] >= boards[0]["spreadWidth"] / 2, r["bbox"][1]))
        out = ROOT / f"chapter-{number}"
        out.mkdir(exist_ok=True)
        (out / "positions.json").write_text(json.dumps({"chapter": number, "positions": records}, indent=1), encoding="utf-8")
        print(f"chapter {number} {name}: spreads {first_spread}-{last_spread}, {len(records)} boards, "
              f"{sum(bool(r['exercise']) for r in records)} exercises, {sum(r['sideToMove'] is None for r in records)} no side", flush=True)
    (ROOT / "structure.json").write_text(json.dumps(structure, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
