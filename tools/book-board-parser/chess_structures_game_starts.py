#!/usr/bin/env python3
"""List the diagrams to drop from Chess Structures: every diagram inside an annotated game except the game's first.

A game starts at a "Player - Player" header (found by commentary_chess_structures.find_games from the cached page OCR).
Reading order on a page is left column then right column, top to bottom. A diagram belongs to the latest header at or
before it; the first diagram after the header is kept, later ones are written to game-diagrams-drop.json.
Diagrams before a chapter's first header (and exercises, which have no headers) are untouched.
"""

import json
import sys
from pathlib import Path

import commentary_chess_structures as cs
from parse_chess_structures import CHAPTERS

root = Path(sys.argv[1] if len(sys.argv) > 1 else "tmp/chess-structures")
pages = sorted((p for p in json.loads((root / "commentary/pages.json").read_text(encoding="utf-8")) if 14 <= p["page"] <= 438), key=lambda p: p["page"])
width = {p["page"]: p["width"] for p in pages}
headers = sorted((g["page"], g["column"], g["y"]) for g in cs.find_games(pages))

records = []
for chapter in CHAPTERS:
    path = root / f"chapter-{chapter}" / "positions.json"
    if path.exists():
        for r in json.loads(path.read_text(encoding="utf-8"))["positions"]:
            if r["masterPDFPage"] not in width:
                continue
            x0, y0, x1, y1 = r["bbox"]
            ratio = cs.cp.RATIO
            column = 0 if (x0 + x1) / 2 * ratio < width[r["masterPDFPage"]] * 0.5 else 1
            records.append((r["masterPDFPage"], column, y0 * ratio, chapter, r["diagramNumber"]))
records.sort()

seen: set[tuple] = set()
drop, kept_first = [], 0
for page, column, y, chapter, number in records:
    owner = max((h for h in headers if h <= (page, column, y)), default=None)
    if chapter >= 23 or owner is None or cs.chapter_of(owner[0]) != chapter:
        continue
    if owner in seen:
        drop.append({"chapter": chapter, "diagramNumber": number})
    else:
        seen.add(owner)
        kept_first += 1
(root / "game-diagrams-drop.json").write_text(json.dumps(drop, indent=1), encoding="utf-8")
print(f"{len(headers)} games, {kept_first} first diagrams kept, {len(drop)} mid-game diagrams to drop, {len(records)} diagrams total")
