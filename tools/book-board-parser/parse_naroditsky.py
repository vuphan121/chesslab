#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import cv2
import pypdfium2 as pdfium

import book_board_parser as parser

BOOKS = {
    "mastering-positional-chess": {
        "title": "Mastering Positional Chess",
        "pdf": "book-sources/Naroditsky/Mastering Positional Chess - Daniel Naroditsky.pdf",
        "offset": -1,
        "chapters": {
            1: ("Prophylaxis", 16, 45),
            2: ("Defense in Worse Positions", 46, 95),
            3: ("Building and Breaking Fortresses", 96, 121),
            4: ("Positional Sacrifice", 122, 187),
            5: ("Paralysis in the Middlegame", 188, 205),
            6: ("Maneuvering", 206, 233),
        },
        "solutions": (234, 237),
    },
    "mastering-complex-endgames": {
        "title": "Mastering Complex Endgames",
        "pdf": "book-sources/Naroditsky/Mastering Complex Endgames - Daniel Naroditsky.pdf",
        "offset": -3,
        "chapters": {
            1: ("What Are Complex Endings?", 12, 28),
            2: ("Rook Endgames", 29, 77),
            3: ("Rook + Minor Piece(s) vs Rook + Minor Piece(s)", 78, 141),
            4: ("Queen Endgames", 142, 171),
            5: ("Queen + Minor Piece(s) vs Queen + Minor Piece(s)", 172, 277),
            6: ("Conclusion", 278, 293),
        },
        "solutions": (294, 304),
    },
}

UNMARKED_GAME_STARTS = {
    "mastering-positional-chess": {"p018-01": "w", "p019-01": "b", "p031-01": "b", "p036-01": "b", "p054-01": "b", "p058-01": "w", "p062-01": "w", "p068-01": "w", "p074-01": "w", "p077-01": "b", "p081-02": "w", "p086-01": "b", "p097-02": "w", "p102-01": "w", "p109-01": "w", "p123-01": "b", "p130-01": "w", "p135-01": "w", "p141-01": "w", "p144-01": "w", "p147-01": "w", "p155-01": "b", "p159-01": "w", "p171-01": "w", "p177-01": "b", "p188-01": "b", "p191-02": "w", "p196-02": "b", "p200-01": "w", "p211-01": "w", "p222-01": "w", "p228-01": "b"},
    "mastering-complex-endgames": {"p039-01": "b", "p197-01": "b", "p217-01": "b", "p266-01": "b"},
}


def detect_marker(image: Any, board: parser.Rectangle) -> str | None:
    width = board.width
    left = max(0, board.x - round(width * 0.32))
    region = image[max(0, board.y - round(width * 0.03)):board.y1, left:max(0, board.x - 3)]
    if region.size == 0:
        return None
    gray = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY)
    dark = (gray < 140).astype("uint8")
    contours, _ = cv2.findContours(dark, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    found = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if not (width * 0.04 <= w <= width * 0.13 and 0.75 <= w / h <= 1.3):
            continue
        patch = dark[y:y + h, x:x + w]
        edge = max(1, w // 10)
        sides = [patch[:edge].mean(), patch[-edge:].mean(), patch[:, :edge].mean(), patch[:, -edge:].mean()]
        if sorted(sides)[1] < 0.55:
            continue
        inner = patch[h // 3:h - h // 3, w // 3:w - w // 3].mean()
        if inner > 0.8:
            found.append((y, "b"))
        elif inner < 0.15:
            found.append((y, "w"))
    return min(found)[1] if found else None


def build_candidates(book: dict[str, Any], output: Path, chapter: int, first: int, last: int) -> list[dict[str, Any]]:
    pages = output / "pages"
    crops = output / "crops"
    pages.mkdir(parents=True, exist_ok=True)
    crops.mkdir(parents=True, exist_ok=True)
    document = pdfium.PdfDocument(book["pdf"])
    records = []
    for page in range(first, last + 1):
        path = pages / f"master-{page:03d}.png"
        document[page - 1].render(scale=200 / 72).to_pil().save(path)
        image = cv2.imread(str(path))
        boards = sorted(parser.detect_boards(image, 220), key=lambda b: (b.x > image.shape[1] / 2, b.y, b.x))
        for index, board in enumerate(boards, 1):
            margin = round(min(board.width, board.height) * 0.02)
            crop = image[max(0, board.y - margin):board.y1 + margin, max(0, board.x - margin):board.x1 + margin]
            crop_path = crops / f"ch{chapter}-master-{page:03d}-{index:02d}.png"
            cv2.imwrite(str(crop_path), crop)
            records.append({
                "id": f"ch{chapter}-p{page:03d}-{index:02d}", "chapter": chapter, "diagramNumber": len(records) + 1,
                "bookPage": page + book["offset"], "masterPDFPage": page, "chapterPDFPage": page - first + 1,
                "bbox": [board.x, board.y, board.x1, board.y1], "cropPath": str(crop_path),
                "sideToMove": detect_marker(image, board),
            })
    return records


def main() -> None:
    cli = argparse.ArgumentParser()
    cli.add_argument("book", choices=BOOKS)
    cli.add_argument("--detect-only", action="store_true")
    cli.add_argument("--retry-errors", action="store_true")
    args = cli.parse_args()
    book = BOOKS[args.book]
    root = Path("tmp") / args.book
    for chapter, (_, first, last) in book["chapters"].items():
        output = root / f"chapter-{chapter}"
        candidates = output / "candidates.json"
        records = json.loads(candidates.read_text(encoding="utf-8")) if candidates.exists() else build_candidates(book, output, chapter, first, last)
        parser.write_json(candidates, records)
        extra = UNMARKED_GAME_STARTS[args.book]
        for record in records:
            record["sideToMove"] = extra.get(record["id"].split("-", 1)[1], record["sideToMove"])
        marked = [r for r in records if r["sideToMove"]]
        if args.detect_only:
            pages: dict[int, str] = {}
            for record in records:
                pages[record["masterPDFPage"]] = pages.get(record["masterPDFPage"], "") + (record["sideToMove"] or "-")
            print(f"chapter {chapter}: {len(records)} boards, {len(marked)} marked", pages, flush=True)
            continue
        options = argparse.Namespace(endpoint=parser.DEFAULT_ENDPOINT, delay_seconds=5.2, retry_errors=args.retry_errors)
        parser.recognize_records(marked, options, output / "recognition-checkpoint.json")
        parser.write_json(output / "positions.json", {"chapter": chapter, "positions": marked})
        print(f"{args.book} chapter {chapter}: {len(marked)} marked boards, {sum('piecePlacement' in r for r in marked)} recognized", flush=True)


if __name__ == "__main__":
    main()
