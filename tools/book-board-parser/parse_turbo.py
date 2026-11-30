#!/usr/bin/env python3
"""Parse the two Turbo-Charge Your Tactics books (Oleksiyenko and Grabinsky).

Both are scans with an OCR text layer. An exercise chapter holds numbered diagrams, six to a page in
two columns, each with a side-to-move triangle (outline up = White, filled down = Black). The next
chapter holds their solutions. Volume 1 exercises 20-22 have no triangle on the page, so UNMARKED
gives their side from the first move of the printed solution. CORRECTIONS lists squares ChessOCR
misread, each confirmed on the page: volume 2 exercise 84 has a White queen on b6. Chapter page ranges come from the "Chapter N / Exercises a-b" and
"Solutions a-b" title pages, and the number of diagrams found has to equal b - a + 1.

Each solution page is found by matching the exercise diagram against every diagram in the solutions
chapter. Placements come from ChessOCR (5.2 s apart, checkpointed). Writes positions.json; nothing
is written to Neon or B2.

    python tools/book-board-parser/parse_turbo.py <volume 1|2> <pdf> [--detect-only|--retry-errors|--recheck]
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

import book_board_parser as parser
from parse_aagaard import _detect_boards, side_turn_marker

DPI = 200
MINIMUM_EDGE = 175
MINIMUM_MATCH = 0.5
UNMARKED = {1: {20: "w", 21: "b", 22: "b"}, 2: {}}
CORRECTIONS = {1: {}, 2: {84: {"b6": "Q"}}}
EXPECTED = {1: (8, 270), 2: (7, 197)}
TITLE = re.compile(r"^Chapter\s*\w+\s*[\r\n]+\s*(Exercises|Solutions)\s*(\d+)\s*[-–—]\s*(\d+)")
BACK = re.compile(r"^(Part\s*I+\b|Parti|Epilogue|Name Index|Chapter\s*\w+\s*[\r\n]+\s*Chess Engines)")
MOVE_NUMBER = re.compile(r"(?m)^\s*([0-9OlI]{1,3})\s?(\.\.\.|…|\.)(?=[^\s.])(\S+)")


def chapter_ranges(document) -> list[dict]:
    titles, breaks = [], []
    for index in range(len(document)):
        text = document[index].get_textpage().get_text_range().strip()
        found = TITLE.match(text)
        if found:
            titles.append((index + 1, found.group(1), int(found.group(2)), int(found.group(3))))
        elif BACK.match(text):
            breaks.append(index + 1)
    chapters = []
    for position in range(0, len(titles), 2):
        first, kind, low, high = titles[position]
        solutions, solved, solved_low, solved_high = titles[position + 1]
        if (kind, solved, low, high) != ("Exercises", "Solutions", solved_low, solved_high):
            raise SystemExit(f"title pages do not pair up at page {first}: {titles[position:position + 2]}")
        after = titles[position + 2][0] if position + 2 < len(titles) else len(document) + 1
        end = min([after, *(b for b in breaks if b > solutions)]) - 1
        chapters.append({
            "number": position // 2 + 1, "name": f"Exercises {low}–{high}", "low": low, "high": high,
            "firstPage": first, "solutionsPage": solutions, "lastPage": end,
        })
    return chapters


def render(document, number: int) -> np.ndarray:
    return cv2.cvtColor(np.asarray(document[number - 1].render(scale=DPI / 72).to_pil().convert("RGB")), cv2.COLOR_RGB2BGR)


def inner_square(image: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    dark = gray < 140
    columns = np.nonzero(dark.mean(axis=0) > 0.7)[0]
    rows = np.nonzero(dark.mean(axis=1) > 0.7)[0]
    if len(columns) >= 2 and len(rows) >= 2:
        gray = gray[rows[0]:rows[-1] + 1, columns[0]:columns[-1] + 1]
    return gray


def signature(image: np.ndarray) -> np.ndarray:
    small = cv2.resize(inner_square(image), (128, 128), interpolation=cv2.INTER_AREA).astype(np.float32)
    small = cv2.GaussianBlur(small, (3, 3), 0)
    return (small - small.mean()) / (small.std() + 1e-6)


def boards_on(image: np.ndarray, minimum: int) -> list:
    found = [r for r in _detect_boards(image, minimum) if r.width < image.shape[1] * 0.6]
    return [parser.Rectangle(r.x, r.y, r.height, r.height) if r.width > r.height * 1.05 else r for r in found]


def column_order(image: np.ndarray, boards: list) -> list:
    middle = image.shape[1] / 2
    return sorted(boards, key=lambda r: (r.x + r.width / 2 > middle, r.y))


def exercises(document, chapter: dict, root: Path) -> list[dict]:
    records = []
    for page in range(chapter["firstPage"], chapter["solutionsPage"]):
        image = render(document, page)
        for board in column_order(image, boards_on(image, MINIMUM_EDGE)):
            side, _, reason = side_turn_marker(image, board)
            margin = round(board.width * 0.012)
            crop = image[max(0, board.y - margin):board.y1 + margin, max(0, board.x - margin):board.x1 + margin]
            path = root / "crops" / f"candidate-{page:03d}-{board.x}-{board.y}.png"
            cv2.imwrite(str(path), crop)
            records.append({
                "chapter": chapter["number"],
                "masterPDFPage": page, "chapterPDFPage": page - chapter["firstPage"] + 1,
                "bbox": [board.x, board.y, board.x1, board.y1], "cropPath": str(path),
                "markerSide": side, "markerDetection": reason,
            })
    return records


def solution_boards(document, chapter: dict) -> list[tuple[int, np.ndarray]]:
    found = []
    for page in range(chapter["solutionsPage"], chapter["lastPage"] + 1):
        image = render(document, page)
        for board in column_order(image, boards_on(image, 120)):
            found.append((page, signature(image[board.y:board.y1, board.x:board.x1])))
    return found


def locate(records: list[dict], boards: list, chapter: dict) -> None:
    block = np.stack([b[1] for b in boards])
    for record in records:
        wanted = signature(cv2.imread(record["cropPath"]))
        scores = (block * wanted).mean(axis=(1, 2))
        best = int(scores.argmax())
        record["solutionMasterPage"] = boards[best][0]
        record["solutionPage"] = boards[best][0] - chapter["firstPage"] + 1
        record["solutionScore"] = round(float(scores[best]), 3)
        others = [float(s) for i, s in enumerate(scores) if i != best]
        record["solutionMargin"] = round(float(scores[best]) - max(others, default=0.0), 3)
        record["solutionOrder"] = best


def numbered(records: list[dict], chapter: dict, root: Path) -> list[dict]:
    kept = [r for r in records if r["solutionScore"] >= MINIMUM_MATCH]
    for position, record in enumerate(kept):
        number = chapter["low"] + position
        path = root / "crops" / f"exercise-{number:03d}.png"
        Path(record["cropPath"]).replace(path)
        record.update(id=f"exercise-{number}", number=number, cropPath=str(path))
    for record in records:
        if record["solutionScore"] < MINIMUM_MATCH:
            print(f"  ignored a non-board on page {record['masterPDFPage']} (solution match {record['solutionScore']})")
    return kept


def solution_text(document, record: dict, following: dict | None, last_page: int) -> str:
    end = following["solutionMasterPage"] if following else min(record["solutionMasterPage"] + 2, last_page)
    end = max(end, record["solutionMasterPage"])
    text = "\n".join(document[n - 1].get_textpage().get_text_range() for n in range(record["solutionMasterPage"], end + 1))
    digits = "".join({"0": "[0O]", "1": "[1lI]"}.get(d, d) for d in str(record["number"]))
    heading = re.search(rf"(?m)(?:^|\s){digits}\s?[.,]\s*(?=[A-Z])", text)
    return text[heading.start():] if heading else ""


def check(record: dict, unmarked: dict[int, str]) -> None:
    found = MOVE_NUMBER.search(record.get("solutionText", ""))
    record["textSide"] = None if not found else ("w" if found.group(2) == "." else "b")
    record["firstMoveText"] = found.group(0).strip() if found else None
    if record["markerSide"]:
        record["sideToMove"], record["sideSource"] = record["markerSide"], "triangle"
    else:
        record["sideToMove"] = unmarked.get(record["number"])
        record["sideSource"] = "printed solution" if record["sideToMove"] else None


def correct(record: dict, corrections: dict[int, dict[str, str]]) -> None:
    changes = corrections.get(record["number"])
    if changes and record.get("piecePlacement"):
        board = chess.BaseBoard(record["piecePlacement"])
        for square, symbol in changes.items():
            board.set_piece_at(chess.parse_square(square), chess.Piece.from_symbol(symbol))
        record["piecePlacement"], record["corrected"] = board.board_fen(), changes


def doubts(record: dict) -> list[str]:
    problems = []
    if not record.get("piecePlacement"):
        problems.append(record.get("error") or "not read")
    if not record["sideToMove"]:
        problems.append("no side-to-move triangle")
    if record["textSide"] and record["markerSide"] and record["textSide"] != record["markerSide"]:
        problems.append(f"triangle says {record['markerSide']}, solution starts {record['firstMoveText']!r}")
    if record["solutionScore"] < 0.97:
        problems.append(f"weak solution match {record['solutionScore']}")
    if not record.get("solutionText"):
        problems.append("solution heading not found on the matched page")
    if record.get("piecePlacement") and record["sideToMove"]:
        if not chess.Board(f"{record['piecePlacement']} {record['sideToMove']} - - 0 1").is_valid():
            problems.append("illegal position")
    return problems


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("volume", type=int, choices=(1, 2))
    cli.add_argument("pdf")
    cli.add_argument("--output-root")
    cli.add_argument("--detect-only", action="store_true")
    cli.add_argument("--retry-errors", action="store_true")
    cli.add_argument("--recheck", action="store_true", help="redo the checks from the checkpoint without calling ChessOCR")
    args = cli.parse_args()
    root = Path(args.output_root or f"tmp/turbo{args.volume}")
    (root / "crops").mkdir(parents=True, exist_ok=True)
    document = pdfium.PdfDocument(args.pdf)
    chapters = chapter_ranges(document)
    chapter_count, total = EXPECTED[args.volume]
    records, counts_ok = [], len(chapters) == chapter_count
    for chapter in chapters:
        found = exercises(document, chapter, root)
        locate(found, solution_boards(document, chapter), chapter)
        found = numbered(found, chapter, root)
        wanted = chapter["high"] - chapter["low"] + 1
        print(f"chapter {chapter['number']} {chapter['name']}: exercises from page {chapter['firstPage']}, solutions {chapter['solutionsPage']}-{chapter['lastPage']}, {len(found)} of {wanted} diagrams", flush=True)
        counts_ok = counts_ok and len(found) == wanted
        for position, record in enumerate(found):
            following = found[position + 1] if position + 1 < len(found) else None
            record["solutionText"] = solution_text(document, record, following, chapter["lastPage"])
        records += found
    if not counts_ok or len(records) != total:
        parser.write_json(root / "candidates.json", records)
        raise SystemExit(f"exercise detection is off ({len(records)} of {total}); not sending anything to ChessOCR")
    if args.detect_only:
        parser.write_json(root / "candidates.json", records)
    elif not args.recheck:
        options = argparse.Namespace(endpoint=parser.DEFAULT_ENDPOINT, delay_seconds=5.2, retry_errors=args.retry_errors)
        parser.recognize_records(records, options, root / "recognition-checkpoint.json")
    else:
        saved = json.loads((root / "recognition-checkpoint.json").read_text(encoding="utf-8"))
        for record in records:
            record.update(saved.get(record["id"], {}))
    for record in records:
        check(record, UNMARKED[args.volume])
        correct(record, CORRECTIONS[args.volume])
    if not args.detect_only:
        parser.write_json(root / "positions.json", {"chapters": chapters, "positions": records})
        print(f"{sum(bool(r.get('piecePlacement')) for r in records)} of {len(records)} recognized")
    backwards = [r["number"] for a, r in zip(records, records[1:]) if r["chapter"] == a["chapter"] and r["solutionOrder"] <= a["solutionOrder"]]
    print("solutions out of order:", backwards)
    for record in records:
        problems = doubts(record)
        if args.detect_only:
            problems = [p for p in problems if p != "not read"]
        if problems:
            print("check", record["number"], record["masterPDFPage"], record["solutionMasterPage"], "; ".join(problems))


if __name__ == "__main__":
    main()
