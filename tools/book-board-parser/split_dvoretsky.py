#!/usr/bin/env python3
"""Cut Dvoretsky's Endgame Manual into chapter PDFs (chapter-N.pdf, N = 1..15).

    python tools/book-board-parser/split_dvoretsky.py <source.pdf> tmp/dvoretsky/pdf

Each chapter PDF is the chapter's own pages followed by that chapter's part of the Solutions chapter (PDF pages
330-384, "Chapter One" ... "Chapter Fifteen" headings), so an exercise's View solution can open its solution inside
the chapter PDF. The part for chapter N runs from its heading page to the next heading's page (a heading page can
hold the end of the previous part). Writes structure.json: per chapter the page count of its own pages
("mainPages") and the first Solutions page it includes ("solutionFirst"), which the importer uses to turn a
solution's source page into a page inside the chapter PDF.
"""
import json
import sys
from pathlib import Path

import pypdfium2 as pdfium

from parse_dvoretsky import CHAPTERS, SOLUTIONS

SOLUTION_STARTS = {1: 330, 2: 343, 3: 345, 4: 347, 5: 349, 6: 352, 7: 355, 8: 358, 9: 360, 10: 369, 11: 370, 12: 372, 13: 374, 14: 375, 15: 376}


def main() -> None:
    source = pdfium.PdfDocument(sys.argv[1])
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    structure = {}
    for number, (name, first, last) in CHAPTERS.items():
        s_first = SOLUTION_STARTS[number]
        s_last = SOLUTION_STARTS.get(number + 1, SOLUTIONS[1] + 1)
        s_last = min(s_last, SOLUTIONS[1])
        pages = list(range(first, last + 1)) + list(range(s_first, s_last + 1))
        part = pdfium.PdfDocument.new()
        part.import_pages(source, [p - 1 for p in pages])
        part.save(out / f"chapter-{number}.pdf")
        structure[number] = {"name": name, "firstPage": first, "lastPage": last, "mainPages": last - first + 1,
                             "solutionFirst": s_first, "solutionLast": s_last}
        print(f"chapter {number} {name}: {len(pages)} pages")
    (out.parent / "structure.json").write_text(json.dumps(structure, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
