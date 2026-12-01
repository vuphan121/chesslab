#!/usr/bin/env python3
from __future__ import annotations

import argparse
import collections
import json
import re
from pathlib import Path
from typing import Any

import chess
import pypdfium2 as pdfium

import commentary_parser as cp
from parse_attack_defence import PDF, ROOT, find_chapters
from solutions_aagaard import join_rows, tidy_text

HEADER = re.compile(r"^(\d{1,3})\s*[.,]?\s+([A-Z][^0-9]{2,60}?)\s*[-–—]{1,3}\s*([A-Z].{2,80})$")
TITLE_HEADING = re.compile(r"^Exercise\s*(\d{1,2})$")
FULL_GAMES = "The Full Games"
EXAMPLE_COUNT = 6
SKIP_AHEAD = 3


def page_lines(document, page: int) -> list[str]:
    return [line.strip() for line in document[page - 1].get_textpage().get_text_range().splitlines() if line.strip()]


def full_games_page(document, first: int, last: int) -> int:
    for page in range(first, last + 1):
        if FULL_GAMES in page_lines(document, page):
            return page
    raise SystemExit(f"no '{FULL_GAMES}' page found")


def candidates(chapter: int) -> list[dict[str, Any]]:
    return json.loads((ROOT / f"chapter-{chapter}" / "candidates.json").read_text(encoding="utf-8"))


def exercise_groups(chapter: int, first: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    marked = [r for r in candidates(chapter) if r["sideToMove"] and r["masterPDFPage"] != first]
    per_page = collections.Counter(r["masterPDFPage"] for r in marked)
    found = [r for r in marked if per_page[r["masterPDFPage"]] >= 2]
    stray = [r["masterPDFPage"] for r in marked if per_page[r["masterPDFPage"]] < 2]
    if stray:
        print(f"chapter {chapter}: single turn-marked boards left as lessons on pages {stray}")
    if chapter != 13:
        return [], found
    examples = [r for r in found if r["masterPDFPage"] == found[0]["masterPDFPage"]]
    if len(examples) != EXAMPLE_COUNT:
        raise SystemExit(f"expected {EXAMPLE_COUNT} example positions, found {len(examples)}")
    return examples, found[EXAMPLE_COUNT:]


def ocr_pages(pages: list[int]) -> dict[int, dict[str, Any]]:
    cache = ROOT / "commentary" / "pages.json"
    cache.parent.mkdir(parents=True, exist_ok=True)
    cached = {p["page"]: p for p in json.loads(cache.read_text(encoding="utf-8"))} if cache.exists() else {}
    missing = [page for page in pages if page not in cached]
    if missing:
        from rapidocr_onnxruntime import RapidOCR

        ocr, templates, document = RapidOCR(), cp.load_templates(), pdfium.PdfDocument(PDF)
        for page in missing:
            cached[page] = cp.read_page(document, page, ocr, templates, 60.0)
            cache.write_text(json.dumps(list(cached.values()), ensure_ascii=False), encoding="utf-8")
            print("ocr page", page, flush=True)
    return {page: cached[page] for page in pages}


def solution_text(pages: dict[int, dict[str, Any]], boards: list[dict[str, Any]], document) -> dict[int, dict[str, Any]]:
    trimmed = {}
    for number, page in pages.items():
        marked = [r["bbox"] for r in boards if r["masterPDFPage"] == number]
        if marked:
            scale = page["width"] / (document[number - 1].get_size()[0] * 200 / 72)
            cut = min(y0 - (x1 - x0) * 0.16 for x0, y0, x1, _ in marked) * scale
            page = {**page, "lines": [line for line in page["lines"] if line["y"] < cut]}
        trimmed[number] = page
    return trimmed


def split_solutions(pages: dict[int, dict[str, Any]], total: int) -> dict[int, cp.Game]:
    games: dict[int, cp.Game] = {}
    current: cp.Game | None = None
    expected = 1
    for number in sorted(pages):
        for row in join_rows(pages[number]):
            text = row.strip()
            match = HEADER.match(text) or TITLE_HEADING.match(text)
            if match and expected <= int(match.group(1)) <= min(total, expected + SKIP_AHEAD):
                index = int(match.group(1))
                players = f"{match.group(2).strip()} - {match.group(3).strip()}" if match.re is HEADER else ""
                current = cp.Game(index, players, number, 0, 0)
                games[index] = current
                expected = index + 1
                continue
            if current is not None and not cp.JUNK.match(row):
                current.lines.append(row)
    return games


def text_headings(document, pages: list[int], total: int) -> dict[int, int]:
    found: dict[int, int] = {}
    pattern = re.compile(r"^(\d{1,2})\s?\.\s*[A-Z].{2,70}[-–—].{2,}|^Exercise\s*(\d{1,2})$")
    expected = 1
    for page in pages:
        for line in page_lines(document, page):
            match = pattern.match(line)
            if match:
                index = int(match.group(1) or match.group(2))
                if expected <= index <= min(total, expected + SKIP_AHEAD):
                    found[index] = page
                    expected = index + 1
    return found


def author_line(game: cp.Game, record: dict[str, Any], placement: str | None) -> dict[str, Any]:
    entry: dict[str, Any] = {}
    text = tidy_text("\n".join(game.lines))
    side = cp.first_move_side(text)
    if side:
        entry["firstMover"] = side[0]
    if placement is None or side is None:
        return entry
    turn = record["sideToMove"]
    try:
        root, stats = cp.build_tree(text, f"{placement} {turn} {cp.castling_rights(placement)} - 0 {side[1]}", True)
    except ValueError:
        return entry
    entry.update({"startFen": root.fen, "stats": stats, "line": cp.tree_json(root)})
    return entry


def example_pages(pages: dict[int, dict[str, Any]], examples: list[dict[str, Any]], document) -> list[int]:
    from rapidocr_onnxruntime import RapidOCR
    import cv2

    ocr = RapidOCR()
    image = cv2.imread(str(ROOT / "chapter-13" / "pages" / f"master-{examples[0]['masterPDFPage']:03d}.png"))
    found = []
    for record in examples:
        x0, y0, x1, y1 = record["bbox"]
        width = x1 - x0
        crop = image[y1 + round(width * 0.09):min(image.shape[0], y1 + round(width * 0.24)), x0:x1]
        result, _ = ocr(cv2.resize(crop, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC))
        caption = " ".join(row[1] for row in result or [])
        number = re.search(r"\d{1,2}", caption)
        if not number:
            raise SystemExit(f"example diagram {record['diagramNumber']}: no move number in caption '{caption}'")
        move = int(number.group(0))
        start = re.compile(rf"^{move}\s?\.")
        page = next((p for p in sorted(pages) if any(start.match(row.strip()) for row in join_rows(pages[p]))), None)
        if page is None:
            raise SystemExit(f"example diagram {record['diagramNumber']}: move {move} not found in the annotated game")
        print(f"example diagram {record['diagramNumber']}: '{caption}' -> page {page}")
        found.append(page)
    return found


def main() -> None:
    cli = argparse.ArgumentParser()
    cli.add_argument("--check-only", action="store_true")
    args = cli.parse_args()
    document = pdfium.PdfDocument(PDF)
    chapters, report = [], []
    total_puzzles = 0
    for number, (name, first, last) in find_chapters().items():
        examples, exercises = exercise_groups(number, first)
        end = full_games_page(document, first, last) - 1 if number == 13 else last
        boards = exercises + examples
        solution_pages = list(range(exercises[0]["masterPDFPage"], end + 1))
        headings = text_headings(document, [p for p in solution_pages if p not in {r["masterPDFPage"] for r in boards}], len(exercises))
        print(f"chapter {number}: {len(exercises)} exercises, {len(examples)} examples, text layer has {len(headings)} solution headings", flush=True)
        if args.check_only:
            missing = sorted(set(range(1, len(exercises) + 1)) - set(headings))
            if missing:
                print(f"  missing in text layer: {missing}")
            continue
        games = split_solutions(solution_text(ocr_pages(solution_pages), boards, document), len(exercises))
        placements = {r["diagramNumber"]: r.get("piecePlacement") for r in json.loads((ROOT / f"chapter-{number}" / "positions.json").read_text(encoding="utf-8"))["positions"]}
        by_diagram: dict[int, dict[str, Any]] = {}
        previous = None
        for index, record in enumerate(exercises, 1):
            entry: dict[str, Any] = {"exercise": index}
            game = games.get(index)
            page = game.page if game else headings.get(index)
            if game and index in headings and headings[index] != game.page:
                report.append(f"chapter {number} exercise {index}: heading on page {game.page} (page OCR, used), text layer has {headings[index]}")
            if page is None:
                report.append(f"chapter {number} exercise {index}: no solution heading, using the previous exercise's page")
                page = previous
            previous = page
            entry["solutionPage"] = page - first + 1
            if game:
                line = author_line(game, record, placements.get(record["diagramNumber"]))
                if line.get("firstMover") and line["firstMover"] != record["sideToMove"]:
                    report.append(f"chapter {number} exercise {index}: marker says {record['sideToMove']}, solution text starts with {line['firstMover']}")
                entry.update(line)
            by_diagram[record["diagramNumber"]] = entry
        if examples:
            annotated = ocr_pages(list(range(examples[0]["masterPDFPage"] + 1, exercises[0]["masterPDFPage"])))
            for record, page in zip(examples, example_pages(annotated, examples, document)):
                by_diagram[record["diagramNumber"]] = {"test": True, "solutionPage": page - first + 1}
        items = []
        for record in json.loads((ROOT / f"chapter-{number}" / "positions.json").read_text(encoding="utf-8"))["positions"]:
            entry = {key: record.get(key) for key in ("diagramNumber", "piecePlacement", "sideToMove", "bookPage", "masterPDFPage", "chapterPDFPage")}
            entry.update(by_diagram.get(record["diagramNumber"], {}))
            if not entry["sideToMove"] and entry["piecePlacement"] and chess.Board(f"{entry['piecePlacement']} w - - 0 1").status() & chess.STATUS_OPPOSITE_CHECK:
                entry["sideToMove"] = "b"
            items.append(entry)
        total_puzzles += len(by_diagram)
        chapters.append({"number": number, "name": name, "items": items})
    if args.check_only:
        return
    (ROOT / "study.json").write_text(json.dumps({"chapters": chapters}, ensure_ascii=False), encoding="utf-8")
    (ROOT / "build-report.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    items = [i for c in chapters for i in c["items"]]
    clean = sum(1 for i in items if i.get("stats", {}).get("moves") and i["stats"]["failed"] <= 0.1 * i["stats"]["moves"])
    print(f"{len(chapters)} chapters, {len(items)} diagrams, {total_puzzles} puzzles, {clean} clean author lines, "
          f"{sum(not i['piecePlacement'] for i in items)} unrecognized, {len(report)} report lines")


if __name__ == "__main__":
    main()
