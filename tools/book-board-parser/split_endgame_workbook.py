#!/usr/bin/env python3
"""Split the 100 Endgames Workbook into the chapter PDFs the reader streams.

Each chapter-N.pdf holds the chapter's own pages followed by the pages with its solutions, so
"View solution" can jump inside the same file. Writes pdf/chapter-N.pdf and study.json (positions plus
chapter-local solution pages) next to positions.json.

    python split_endgame_workbook.py "book-sources/Endgames/The 100 Endgames You Must Know Workbook - Jesus de la Villa.pdf"
"""

import json
import sys
from pathlib import Path

import pypdfium2 as pdfium

from parse_endgame_workbook import SOLUTION_LAST_PAGE

SIDE_MISPRINTS = {91: "w"}

root = Path(sys.argv[2] if len(sys.argv) > 2 else "tmp/endgame-workbook")
parsed = json.loads((root / "positions.json").read_text(encoding="utf-8"))
document = pdfium.PdfDocument(sys.argv[1])
(root / "pdf").mkdir(parents=True, exist_ok=True)
chapters = []
for index, chapter in enumerate(parsed["chapters"]):
    mine = [p for p in parsed["positions"] if p["chapter"] == chapter["number"]]
    solution_first = mine[0]["solutionMasterPage"]
    following = [p for p in parsed["positions"] if p["chapter"] == chapter["number"] + 1]
    solution_last = following[0]["solutionMasterPage"] if following else SOLUTION_LAST_PAGE
    own_pages = chapter["lastPage"] - chapter["firstPage"] + 1
    pages = list(range(chapter["firstPage"] - 1, chapter["lastPage"])) + list(range(solution_first - 1, solution_last))
    part = pdfium.PdfDocument.new()
    part.import_pages(document, pages)
    path = root / "pdf" / f"chapter-{chapter['number']}.pdf"
    part.save(path)
    items = [{**p, "sideToMove": SIDE_MISPRINTS.get(p["exercise"], p["sideToMove"]), "solutionPage": own_pages + p["solutionMasterPage"] - solution_first + 1} for p in mine]
    assert all(own_pages < p["solutionPage"] <= len(pages) for p in items)
    chapters.append({"number": chapter["number"], "name": chapter["name"], "items": items})
    print(path, chapter["name"], len(pages), "pages", path.stat().st_size // 1024, "KB")
(root / "study.json").write_text(json.dumps({"chapters": chapters}, indent=1), encoding="utf-8")
