#!/usr/bin/env python3
"""Split Chernev's Logical Chess: Move by Move into one chapter PDF per game (chapter-N.pdf, N = 1..33).

    python tools/book-board-parser/split_logical_chess.py <source.pdf> tmp/logical-chess

Game starts come from the printed contents (printed page = PDF page). A game often starts in the middle of a page
that also holds the end of the previous game; that page is then in both chapter PDFs (it is detected from the text
before the "Game N" heading). The three section openers ("The Queen's Pawn Opening", "The Chess Master Explains
his Ideas") have intro pages of their own, which are left to book_sections.py. Writes structure.json with each
game's title and page range (1-based source pages).
"""

import json
import re
import sys
from pathlib import Path

import pypdf
import pypdfium2 as pdfium

STARTS = [11, 19, 23, 29, 35, 39, 43, 47, 53, 61, 65, 70, 75, 80, 87, 93, 101, 111, 118, 124, 134, 141, 148, 159, 166, 176, 187, 197, 206, 217, 224, 231, 243]
INTRO_BEFORE = {17: 100, 24: 157}
LAST_PAGE = 254

TITLE_FIXES = {
    "Griinfeld": "Grünfeld",
    "O.Be rnstein": "O.Bernstein",
    "18 89": "1889",
    "18 95": "1895",
    "193 1": "1931",
    "19 29": "1929",
    "Van Vliet- Znosko": "Van Vliet - Znosko",
}


def clean_title(raw: str) -> str:
    for old, new in TITLE_FIXES.items():
        raw = raw.replace(old, new)
    raw = re.sub(r"\s+", " ", raw).strip()
    raw = re.sub(r"(?<=\w)-(?=\w)", " - ", raw, count=1) if " - " not in raw else raw
    return raw


def contents_titles(reader: pypdf.PdfReader) -> list[str]:
    text = (reader.pages[2].extract_text() or "") + "\n" + (reader.pages[3].extract_text() or "")
    titles = []
    for line in text.splitlines():
        m = re.match(r"^(\d{1,2}) (.+)$", line.strip())
        if m and 1 <= int(m.group(1)) <= 29 and int(m.group(1)) == len(titles) + 1:
            titles.append(clean_title(m.group(2)))
    for line in text.splitlines():
        line = line.strip()
        if re.match(r"^[A-Z][A-Za-z.]+ ?- ?[A-Za-z.]+, .+ \d{4}$", line) and len(titles) < 33 and line not in titles:
            titles.append(clean_title(line))
    return titles


def has_text_before_heading(text: str, number: int) -> bool:
    flat = re.sub(r"\s+", "", text)
    heading = re.search(rf"G\s?a\s?m\s?e\s?{number}\s*\n", text)
    if not heading:
        return False
    before = text[: heading.start()]
    lines = [ln for ln in before.splitlines() if ln.strip()]
    if lines and re.search(r"\d+\s*$", lines[0]) and len(lines[0]) < 50:
        lines = lines[1:]
    return len("".join(lines)) > 100 and bool(flat)


def main() -> None:
    source, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    (out / "pdf").mkdir(exist_ok=True)
    reader = pypdf.PdfReader(str(source))
    titles = contents_titles(reader)
    if len(titles) != 33:
        raise SystemExit(f"expected 33 contents titles, found {len(titles)}: {titles}")
    document = pdfium.PdfDocument(str(source))
    games = []
    for n, first in enumerate(STARTS, 1):
        if n < len(STARTS):
            nxt = STARTS[n]
            if n + 1 in INTRO_BEFORE:
                last = INTRO_BEFORE[n + 1] - 1
            else:
                shared = has_text_before_heading(reader.pages[nxt - 1].extract_text() or "", n + 1)
                last = nxt if shared else nxt - 1
        else:
            last = LAST_PAGE
        part = pdfium.PdfDocument.new()
        part.import_pages(document, list(range(first - 1, last)))
        path = out / "pdf" / f"chapter-{n}.pdf"
        part.save(path)
        games.append({"number": n, "title": titles[n - 1], "firstPage": first, "lastPage": last})
        print(f"game {n:2d} pages {first}-{last} ({last - first + 1}) {titles[n - 1]}")
    (out / "structure.json").write_text(json.dumps({"games": games}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
