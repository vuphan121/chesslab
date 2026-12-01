#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pypdfium2 as pdfium

import book_board_parser as parser
import parse_aagaard

PDF = "book-sources/Grandmaster Preparation/Grandmaster Preparation Attack and Defence - Jacob Aagaard.pdf"
ROOT = Path("tmp/attack-and-defence")
OPENER = re.compile(r"^Chapter\s+(\d{1,2}|\?)$")
END = "Name Index"
BOOK_PAGE_OFFSET = -2
NAMES = (
    "Include all the Pieces in the Attack", "Momentum", "Colour", "Quantity beats Quality", "Attack the Weakest Square",
    "Attack the Strongest Square", "Evolution/Revolution", "Kill Zone", "Only Move", "Comparison", "Prophylaxis",
    "Active Defence", "Multiple Exercises from the Same Game",
)


def find_chapters(path: str = PDF) -> dict[int, tuple[str, int, int]]:
    document = pdfium.PdfDocument(path)
    openers: list[tuple[int, int]] = []
    end = len(document) + 1
    for index in range(len(document)):
        lines = [line.strip() for line in document[index].get_textpage().get_text_range().splitlines() if line.strip()]
        if not lines:
            continue
        match = OPENER.match(lines[0])
        if match:
            number = len(openers) + 1
            if match.group(1) not in ("?", str(number)):
                raise SystemExit(f"page {index + 1}: expected chapter {number}, found {lines[0]}")
            openers.append((number, index + 1))
        elif openers and END in lines:
            end = index + 1
            break
    chapters = {}
    if len(openers) != len(NAMES):
        raise SystemExit(f"found {len(openers)} chapter openers, expected {len(NAMES)}")
    for position, (number, first) in enumerate(openers):
        last = (openers[position + 1][1] if position + 1 < len(openers) else end) - 1
        while not document[last - 1].get_textpage().get_text_range().strip():
            last -= 1
        chapters[number] = (NAMES[number - 1], first, last)
    return chapters


def main() -> None:
    cli = argparse.ArgumentParser()
    cli.add_argument("--chapters")
    cli.add_argument("--retry-errors", action="store_true")
    cli.add_argument("--detect-only", action="store_true")
    args = cli.parse_args()
    found = find_chapters()
    ROOT.mkdir(parents=True, exist_ok=True)
    (ROOT / "chapters.json").write_text(json.dumps(found, indent=1), encoding="utf-8")
    for number, (name, first, last) in found.items():
        print(f"chapter {number}: pages {first}-{last} {name}")
    chapters = [int(c) for c in args.chapters.split(",")] if args.chapters else list(found)
    for chapter in chapters:
        _, first, last = found[chapter]
        output = ROOT / f"chapter-{chapter}"
        current = argparse.Namespace(
            pdf=PDF, chapter=chapter, first_master_page=first, last_master_page=last, output=str(output),
            book_page_offset=BOOK_PAGE_OFFSET, diagram_start=1, dpi=200, minimum_board_edge=175, crop_margin=0.035,
            endpoint=parser.DEFAULT_ENDPOINT, delay_seconds=5.2, retry_errors=args.retry_errors,
        )
        candidates = output / "candidates.json"
        records = json.loads(candidates.read_text(encoding="utf-8")) if candidates.exists() else parser.build_candidates(current)
        parser.write_json(candidates, records)
        if args.detect_only:
            pages: dict[int, list[str]] = {}
            for record in records:
                pages.setdefault(record["masterPDFPage"], []).append(record["sideToMove"] or "-")
            print(f"chapter {chapter}: {len(records)} boards", {p: "".join(s) for p, s in pages.items()}, flush=True)
            continue
        parser.recognize_records(records, current, output / "recognition-checkpoint.json")
        parser.write_json(output / "positions.json", {"chapter": chapter, "positions": records})
        print(f"chapter {chapter}: {len(records)} boards, {sum('piecePlacement' in r for r in records)} recognized", flush=True)


if __name__ == "__main__":
    main()
