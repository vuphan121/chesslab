#!/usr/bin/env python3
"""Move-tree extractor for Chess Structures (model games with a start diagram).

Reuses commentary_parser's figurine painting, RapidOCR reading, SAN tokenizer
and python-chess tree builder. Differences from the Positional Play solutions:
a game starts at a header line "Player - Player" followed by "Place Year", its
start position is the first diagram below that header, and every game belongs
to the chapter whose page range contains it. Nothing is hand-read and nothing
is written to Neon; moves that python-chess rejects are counted, not repaired.

    python commentary_chess_structures.py book.pdf --ocr-only
    python commentary_chess_structures.py book.pdf --positions-root tmp/chess-structures
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

import pypdfium2 as pdfium

import commentary_parser as cp
from parse_chess_structures import BOOK_PAGE_OFFSET, CHAPTERS

PLAYERS = re.compile(r"^([A-Z][^0-9]{2,50}?)\s+[-–—]{1,3}\s+([A-Z][^0-9]{2,50})$")
PLACE_YEAR = re.compile(r"[A-Za-z].*(?:19|20)\s?\d\s?\d\s*(?:\(.*\))?$")
GAME_PAGES = (14, 438)


def chapter_of(page: int) -> int | None:
    for number, (_, first, last) in CHAPTERS.items():
        if first <= page <= last:
            return number
    return None


def find_games(pages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    games: list[dict[str, Any]] = []
    for page in pages:
        lines = page["lines"]
        for index, line in enumerate(lines):
            text = cp.normalize(line["text"]).strip()
            match = PLAYERS.match(text)
            if not match or index + 1 >= len(lines) or not PLACE_YEAR.search(lines[index + 1]["text"]):
                continue
            games.append({
                "players": f"{match.group(1)} - {match.group(2)}", "venue": lines[index + 1]["text"].strip(),
                "page": page["page"], "column": line["column"], "y": line["y"], "lines": [], "start": (page["page"], index + 2),
            })
    for number, game in enumerate(games):
        stop = games[number + 1]["start"] if number + 1 < len(games) else (10**6, 0)
        for page in pages:
            if not game["start"][0] <= page["page"] <= stop[0]:
                continue
            first = game["start"][1] if page["page"] == game["start"][0] else 0
            last = stop[1] - 2 if page["page"] == stop[0] else len(page["lines"])
            game["lines"] += [line["text"] for line in page["lines"][first:last] if not cp.JUNK.match(line["text"])]
    return games


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pdf")
    cli.add_argument("--positions-root", default="tmp/chess-structures")
    cli.add_argument("--output", default="tmp/chess-structures/commentary")
    cli.add_argument("--ocr-only", action="store_true")
    cli.add_argument("--repair", action="store_true")
    cli.add_argument("--max-distance", type=float, default=60.0)
    args = cli.parse_args()

    from rapidocr_onnxruntime import RapidOCR

    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    cache = out / "pages.json"
    cached = {p["page"]: p for p in json.loads(cache.read_text(encoding="utf-8"))} if cache.exists() else {}
    doc, ocr, templates = pdfium.PdfDocument(args.pdf), RapidOCR(), cp.load_templates()
    for number in range(GAME_PAGES[0], GAME_PAGES[1] + 1):
        if number not in cached:
            cached[number] = cp.read_page(doc, number, ocr, templates, args.max_distance)
            cache.write_text(json.dumps(list(cached.values()), ensure_ascii=False), encoding="utf-8")
            print("ocr page", number, flush=True)
    if args.ocr_only:
        return

    pages = [cached[n] for n in range(GAME_PAGES[0], GAME_PAGES[1] + 1)]
    page_map = {p["page"]: p for p in pages}
    positions: dict[int, list[dict[str, Any]]] = {}
    for chapter in CHAPTERS:
        path = Path(args.positions_root) / f"chapter-{chapter}" / "positions.json"
        if path.exists():
            for record in json.loads(path.read_text(encoding="utf-8"))["positions"]:
                record["chapter"] = chapter
                positions.setdefault(record["masterPDFPage"], []).append(record)
    results = []
    for number, game in enumerate(find_games(pages), 1):
        chapter = chapter_of(game["page"])
        text = cp.normalize("\n".join(game["lines"]))
        shim = cp.Game(number, game["players"], game["page"], game["column"], game["y"])
        side = cp.first_move_side(text)
        from_start = side == ("w", 1)
        record = None if from_start else cp.start_board(shim, page_map, positions)
        entry: dict[str, Any] = {"game": number, "chapter": chapter, "players": game["players"], "venue": game["venue"], "page": game["page"], "bookPage": game["page"] + BOOK_PAGE_OFFSET}
        if (record is None and not from_start) or side is None:
            entry["error"] = "no start diagram" if record is None else "no moves found"
            results.append(entry)
            continue
        turn, moveno = side
        placement = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR" if from_start else record["piecePlacement"]
        start_fen = f"{placement} {turn} KQkq - 0 1" if from_start else f"{placement} {turn} {cp.castling_rights(placement)} - 0 {moveno}"
        root, stats = cp.build_tree(text, start_fen)
        if stats["failed"] > 0 and args.repair:
            fixed, edits, _ = cp.repair_start(text, placement, turn, moveno, stats["failed"])
            if edits:
                root, stats = cp.build_tree(text, f"{fixed} {turn} {cp.castling_rights(fixed)} - 0 {moveno}")
                entry["startRepairs"] = edits
        entry.update({"diagramNumber": record["diagramNumber"] if record else 0, "fromStart": from_start, "startFen": root.fen, "stats": stats, "line": cp.tree_json(root)})
        results.append(entry)
    (out / "games.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"games": len(results), "errors": sum("error" in g for g in results), "moves": sum(g.get("stats", {}).get("moves", 0) for g in results), "failedMoves": sum(g.get("stats", {}).get("failed", 0) for g in results)}))


if __name__ == "__main__":
    main()
