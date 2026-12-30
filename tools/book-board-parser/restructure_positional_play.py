#!/usr/bin/env python3
"""Turn every exercise set in the imported Positional Play book into exercises.

Reads the book JSON as stored (item ids are kept, so progress survives), the cached board records and
page images from parse_positional_play.py, and the source PDF. For each exercise set it reads the
side to move from the printed triangle beside the diagram, finds the page of each numbered solution
heading by OCR, drops the diagrams printed in the solutions, and puts the exercises last in their
chapter. Writes the new book JSON; nothing is uploaded.

    python tools/book-board-parser/restructure_positional_play.py live.json source.pdf out.json
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import chess
import cv2
import numpy as np
import pypdfium2 as pdfium
from rapidocr_onnxruntime import RapidOCR

ROOT = Path("tmp/positional-play")

SETS = {
    "pp-ch1": {"folder": 0, "start": 12, "exercises": [15], "solutions": (16, 21), "count": 5, "numbered": False},
    "pp-ch2": {"folder": 1, "start": 22, "exercises": list(range(47, 51)), "solutions": (51, 69), "count": 24, "numbered": True},
    "pp-ch3": {"folder": 2, "start": 70, "exercises": list(range(95, 99)), "solutions": (99, 117), "count": 24, "numbered": True},
    "pp-ch4": {"folder": 3, "start": 118, "exercises": list(range(129, 133)), "solutions": (133, 151), "count": 24, "numbered": True},
    "pp-ch5": {"folder": 4, "start": 152, "exercises": list(range(153, 178)), "solutions": (179, 306), "count": 150, "numbered": True},
}

HEADING = re.compile(r"^\W{0,2}(\d{1,3})\s*[.,]\s*[A-Z].*[a-z].*[-–—―]\s*[A-Z]")


def marker(record: dict) -> str:
    image = cv2.imread(str(ROOT / f"chapter-{record['folder']}" / "pages" / f"master-{record['masterPDFPage']:03d}.png"), cv2.IMREAD_GRAYSCALE)
    x0, y0, x1, y1 = record["bbox"]
    width = x1 - x0
    region = image[y1 - round(width * 0.2): y1 + round(width * 0.03), x1 + round(width * 0.02): x1 + round(width * 0.2)]
    mask = (region < 140).astype(np.uint8) * 255
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in sorted(contours, key=cv2.contourArea, reverse=True):
        x, y, w, h = cv2.boundingRect(contour)
        if not (width * 0.05 <= w <= width * 0.14 and width * 0.04 <= h <= width * 0.14):
            continue
        hull = cv2.convexHull(contour)
        points = hull.reshape(-1, 2)
        top = points[points[:, 1] <= y + h * 0.2][:, 0]
        bottom = points[points[:, 1] >= y + h * 0.8][:, 0]
        points_down = np.ptp(top) > np.ptp(bottom)
        inside = np.zeros_like(mask)
        cv2.drawContours(inside, [hull], -1, 255, -1)
        filled = (mask[inside > 0] > 0).mean()
        if points_down and filled > 0.7:
            return "b"
        if not points_down and filled < 0.7:
            return "w"
    return ""


def heading_pages(document, ocr: RapidOCR, first: int, last: int, count: int, cache: dict) -> dict[int, int]:
    found: dict[int, int] = {}
    for page in range(first, last + 1):
        key = str(page)
        if key not in cache:
            image = np.array(document[page - 1].render(scale=200 / 72).to_pil().convert("RGB"))
            middle = image.shape[1] // 2
            lines = []
            for column in (image[:, :middle], image[:, middle:]):
                result, _ = ocr(cv2.cvtColor(column, cv2.COLOR_RGB2BGR))
                lines.extend(row[1] for row in sorted(result or [], key=lambda row: row[0][0][1]))
            cache[key] = lines
        for line in cache[key]:
            match = HEADING.match(line.strip())
            if match:
                number = int(match.group(1))
                if 1 <= number <= count and number not in found and number > max(found, default=0) and number <= max(found, default=0) + 3:
                    found[number] = page
    return found


def placement_diff(a: str, b: str) -> int:
    def expand(value: str) -> str:
        return re.sub(r"\d", lambda m: "." * int(m.group()), value.split()[0]).replace("/", "")
    return sum(x != y for x, y in zip(expand(a), expand(b)))


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("book")
    cli.add_argument("source")
    cli.add_argument("output")
    args = cli.parse_args()

    book = json.loads(Path(args.book).read_text(encoding="utf-8"))
    document = pdfium.PdfDocument(args.source)
    ocr = RapidOCR()
    cache_path = ROOT / "fix" / "heading-ocr.json"
    cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}

    records: dict[int, list[dict]] = {}
    for spec in SETS.values():
        folder = spec["folder"]
        for record in json.loads((ROOT / f"chapter-{folder}" / "positions.json").read_text(encoding="utf-8"))["positions"]:
            records.setdefault(record["masterPDFPage"], []).append(dict(record, folder=folder))

    for chapter in book["chapters"]:
        spec = SETS[chapter["id"]]
        chapter["label"] = str(chapter["number"] - 1) if chapter["number"] > 1 else ""
        exercise_pages = set(spec["exercises"])
        first, last = spec["solutions"]
        exercises = [i for i in chapter["items"] if i["masterPDFPage"] in exercise_pages]
        if len(exercises) != spec["count"]:
            raise SystemExit(f"{chapter['id']}: expected {spec['count']} exercise items, found {len(exercises)}")

        by_page: dict[int, list[dict]] = {}
        for entry in exercises:
            by_page.setdefault(entry["masterPDFPage"], []).append(entry)
        for page, entries in by_page.items():
            boards = [r for r in records[page] if r.get("piecePlacement")]
            if len(boards) != len(entries):
                raise SystemExit(f"{chapter['id']} page {page}: {len(entries)} items but {len(boards)} boards")
            for entry, board in zip(entries, boards):
                entry["_marker"] = marker(board)

        if spec["numbered"]:
            pages = heading_pages(document, ocr, first, last, spec["count"], cache)
            cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            missing = [n for n in range(1, spec["count"] + 1) if n not in pages]
            print(f"{chapter['id']}: {len(pages)}/{spec['count']} solution headings, missing {missing}")
        else:
            solutions = [i for i in chapter["items"] if first <= i["masterPDFPage"] <= last]
            pages = {}
            for number, entry in enumerate(exercises, 1):
                best = min(solutions, key=lambda s: (placement_diff(s["fen"], entry["fen"]), s["masterPDFPage"]))
                difference = placement_diff(best["fen"], entry["fen"])
                print(f"{chapter['id']} exercise {number} ({entry['id']}): closest solution diagram on page {best['masterPDFPage']}, {difference} squares differ")
                pages[number] = best["masterPDFPage"] if difference <= 4 else first

        for number, entry in enumerate(exercises, 1):
            side = entry.pop("_marker")
            if not side:
                print(f"{chapter['id']} exercise {number}: NO TRIANGLE MARKER read")
                side = entry["sideToMove"]
            if side != entry["sideToMove"]:
                print(f"{chapter['id']} exercise {number}: side to move {entry['sideToMove']} -> {side}")
                fields = entry["fen"].split()
                fields[1] = side
                fields[2:] = ["-", "-", "0", "1"]
                entry["fen"], entry["sideToMove"] = " ".join(fields), side
                if entry.pop("line", None):
                    print(f"{chapter['id']} exercise {number}: solution line removed, it starts with the other side")
            entry["type"] = "puzzle"
            entry["prompt"] = f"Exercise {number}: find the best move."
            if number in pages:
                solution = pages[number] - spec["start"] + 1
                if entry.get("solutionPage") not in (None, solution):
                    print(f"{chapter['id']} exercise {number}: solution page {entry['solutionPage']} -> {solution}")
                entry["solutionPage"] = solution
            if not chess.Board(entry["fen"]).is_valid():
                print(f"{chapter['id']} exercise {number}: position is not legal: {entry['fen']}")

        if chapter["id"] != "pp-ch5":
            ids = {i["id"] for i in exercises}
            lessons = [i for i in chapter["items"] if i["id"] not in ids and not first <= i["masterPDFPage"] <= last]
            print(f"{chapter['id']}: {len(chapter['items'])} items -> {len(lessons)} lessons + {len(exercises)} exercises")
            chapter["items"] = lessons + exercises

    Path(args.output).write_text(json.dumps(book, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
