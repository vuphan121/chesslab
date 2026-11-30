#!/usr/bin/env python3
"""Parse the three How to Study Chess on Your Own workbooks (Davorin Kuljasevic).

All three are digital PDFs with embedded square diagram images. Every exercise is laid out as
diagram, question, solution marker, solution, so every item is a puzzle: the last diagram before a
marker is its start position.

- Volume 1: marker "Show/Hide Solution", heading "Exercise N - type" before the diagram. Only the
  first marker after a heading counts (simulations have one marker per step).
- Volume 2: marker "Show/Hide Solution", heading "type - Exercise N" before the diagram.
- Volume 3: marker "SOLUTION"; the exercise number is printed after it, so each marker with a new
  diagram is one exercise.

A chapter starts where a "Chapter N" line is followed by its title. Chapters without exercises are
left out.
Placements come from ChessOCR (5.2 s apart, checkpointed). Each is checked with python-chess: the
move sequence printed in the question, and the first moves of the solution, must be legal on it.
Writes positions.json; nothing is written to Neon or B2.

    python parse_study_workbook.py <volume 1|2|3> <pdf> [--detect-only]
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import chess
import numpy as np
import pypdfium2 as pdfium

import book_board_parser as parser
from parse_chess_imbalances import MOVE, castle_aware, pdfium_c

TITLES = {
    2: "Visualization Bootcamp",
    3: "Tactics Training",
    4: "Middlegame Training",
    5: "Endgame Training",
}
EXPECTED = {1: {3: 40, 4: 40, 5: 40}, 2: {2: 20, 3: 40, 4: 40, 5: 40}, 3: {2: 20, 3: 35, 4: 60, 5: 45}}
MARKER = {1: "Show/Hide Solution", 2: "Show/Hide Solution", 3: "SOLUTION"}
HEADING = {1: re.compile(r"^(?:Exercise )?(\d{1,2}) – (?:Find|Tactical|Middlegame|Endgame) .+$"), 2: re.compile(r"^.+? – Exercise (\d{1,2})$")}
CAPTION = re.compile(r"^(White|Black) to move$")
ASKED = re.compile(r"\b(White|Black) to (?:play|move)\b|\b(?:for|as) (White|Black)\b|\b(White|Black)’s position", re.I)
NUMBERED = re.compile(r"(?<![A-Za-z0-9])(\d{1,3})\s?(\.\.\.|\.)\s?(?=[KQRBNa-hO0])")


def reading_order(document) -> list[dict]:
    events: list[dict] = []
    for number in range(1, len(document) + 1):
        page = document[number - 1]
        text_page = page.get_textpage()
        items = []
        for image in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE], max_depth=3):
            width, height = image.get_px_size()
            if width == height and width >= 300:
                top = image.get_bounds()[3]
                items.append((top, {"page": number, "kind": "board", "image": image, "top": top}))
        for match in re.finditer(r"[^\r\n]+", text_page.get_text_range()):
            line = match.group(0).strip()
            if line and line != str(number):
                top = text_page.get_charbox(match.start())[3]
                items.append((top, {"page": number, "kind": "text", "text": line, "top": top}))
        events.extend(item for _, item in sorted(items, key=lambda pair: -pair[0]))
    return events


def chapter_ranges(events: list[dict], pages: int) -> dict[int, tuple[int, int]]:
    lines = [e for e in events if e["kind"] == "text"]
    starts: dict[int, int] = {}
    wanted = 2
    for position, event in enumerate(lines[:-1]):
        if wanted <= 5 and event["text"] == f"Chapter {wanted}" and lines[position + 1]["text"].startswith(TITLES[wanted].split()[0]):
            starts[wanted] = event["page"]
            wanted += 1
    if len(starts) != 4:
        raise SystemExit(f"found only chapter starts {starts}")
    first_line: dict[int, str] = {}
    for event in lines:
        first_line.setdefault(event["page"], event["text"])
    end = next((p for p in sorted(first_line) if p > starts[5] and first_line[p].startswith("Index of names")), pages + 1)
    return {n: (starts[n], (starts[n + 1] if n < 5 else end) - 1) for n in starts}


def chapter_of(ranges: dict[int, tuple[int, int]], page: int) -> int | None:
    return next((n for n, (first, last) in ranges.items() if first <= page <= last), None)


def text_of(events: list[dict], start: int, stop: int) -> list[str]:
    return [e["text"] for e in events[start:stop] if e["kind"] == "text"]


def question_text(lines: list[str], volume: int) -> str:
    text = " ".join(line for line in lines if not CAPTION.match(line))
    if volume == 3:
        text = re.sub(r"^.*?EXERCISE \d{1,2}:\s*", "", text)
    return text


def select(events: list[dict], ranges: dict[int, tuple[int, int]], volume: int) -> list[dict]:
    markers = [i for i, e in enumerate(events) if e.get("text") == MARKER[volume]]
    records, counts, previous = [], {}, -1
    for position, marker in enumerate(markers):
        start, previous = previous + 1, marker
        board = next((i for i in range(marker - 1, start - 1, -1) if events[i]["kind"] == "board"), None)
        chapter = chapter_of(ranges, events[marker]["page"])
        if board is None or chapter not in EXPECTED[volume]:
            continue
        heading, first = None, board
        if volume in HEADING:
            found = [i for i in range(start, marker) if HEADING[volume].match(events[i].get("text", ""))]
            if not found:
                continue
            first = found[-1]
            heading = events[first]["text"]
            if first > board:
                continue
        counts[chapter] = counts.get(chapter, 0) + 1
        lines = text_of(events, board + 1, marker)
        caption = next((m.group(1)[0].lower() for m in map(CAPTION.match, lines[:2]) if m), None)
        stop = markers[position + 1] if position + 1 < len(markers) else len(events)
        records.append({
            "id": f"ch{chapter}-exercise-{counts[chapter]}", "chapter": chapter, "number": counts[chapter],
            "kind": "exercise", "heading": heading or f"Exercise {counts[chapter]}",
            "question": question_text(lines, volume),
            "captionSide": caption, "boardIndex": board,
            "masterPDFPage": events[board]["page"], "chapterPDFPage": events[board]["page"] - ranges[chapter][0] + 1,
            "startPage": events[first]["page"], "startTop": events[first]["top"],
            "endPage": events[marker]["page"], "endTop": events[marker]["top"],
            "solutionMasterPage": events[marker]["page"],
            "solutionText": text_of(events, marker + 1, min(stop, marker + 60)),
            "_image": events[board]["image"],
        })
    return records


def crop_board(image):
    if image.size == (360, 360):
        return image.crop((29, 13, 343, 328))
    dark = np.asarray(image.convert("L")) < 110
    columns = np.nonzero(dark.mean(axis=0) > 0.6)[0]
    rows = np.nonzero(dark.mean(axis=1) > 0.6)[0]
    if len(columns) < 2 or len(rows) < 2:
        raise SystemExit(f"no board border found in a {image.size} diagram")
    return image.crop((int(columns[0]) + 1, int(rows[0]) + 1, int(columns[-1]), int(rows[-1])))


def normalise(text: str) -> str:
    return re.sub(r"([0O])-\s+", r"\g<1>-", text.replace("…", "..."))


def play_line(placement: str, text: str) -> tuple[str | None, int, int]:
    text = normalise(text)
    start = NUMBERED.search(text)
    if not start:
        return None, 0, 0
    side = "w" if start.group(2) == "." else "b"
    board = chess.Board(f"{placement} {side} - - 0 {start.group(1)}")
    played = total = 0
    cursor = start.start()
    while True:
        found = MOVE.search(text, cursor)
        if not found or (played and re.search(r"[^\s\d.!?+#=–—±µ²³∞-]", text[cursor:found.start()])):
            break
        total += 1
        try:
            board.push(castle_aware(board, found.group(3)))
        except ValueError:
            break
        played += 1
        cursor = found.end()
    return side, played, total


def check(item: dict) -> None:
    placement = item.get("piecePlacement")
    if not placement:
        return
    asked = ASKED.search(item["question"])
    asked_side = next((g[0].lower() for g in asked.groups() if g), None) if asked else None
    sequence = play_line(placement, item["question"])
    solutions = [play_line(placement, line) for line in item["solutionText"][:25] if NUMBERED.match(normalise(line))]
    solved = next((s for s in solutions if s[1]), None)
    if item["captionSide"]:
        side, source = item["captionSide"], "caption"
    elif "sequence" in item["question"] and sequence[1] >= 2:
        side, source = sequence[0], "sequence"
    elif asked_side:
        side, source = asked_side, "question"
    elif sequence[1]:
        side, source = sequence[0], "question move"
    elif solved:
        side, source = solved[0], "solution move"
    else:
        side, source = "w", "default"
    item["sideToMove"], item["sideSource"] = side, source
    item["sequencePlayed"], item["sequenceTotal"] = (sequence[1], sequence[2]) if "sequence" in item["question"] else (None, None)
    confirmed = (sequence[1] > 0 and sequence[0] == side) or any(s[1] and s[0] == side for s in solutions)
    item["confirmedByMove"] = confirmed
    item["legal"] = chess.Board(f"{placement} {side} - - 0 1").is_valid()


def doubts(item: dict) -> list[str]:
    found = []
    if not item.get("piecePlacement"):
        return [item.get("error") or "not read"]
    if not item["legal"]:
        found.append("illegal position")
    if not item["confirmedByMove"]:
        found.append("no printed move confirms the board")
    if item["sequencePlayed"] is not None and item["sequencePlayed"] < min(item["sequenceTotal"], 3):
        found.append(f"question sequence stops after {item['sequencePlayed']} moves")
    return found


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("volume", type=int, choices=(1, 2, 3))
    cli.add_argument("pdf")
    cli.add_argument("--output-root")
    cli.add_argument("--detect-only", action="store_true")
    cli.add_argument("--retry-errors", action="store_true")
    cli.add_argument("--recheck", action="store_true", help="redo the checks from the checkpoint without calling ChessOCR")
    args = cli.parse_args()
    root = Path(args.output_root or f"tmp/workbook{args.volume}")
    document = pdfium.PdfDocument(args.pdf)
    events = reading_order(document)
    ranges = chapter_ranges(events, len(document))
    records = select(events, ranges, args.volume)
    (root / "crops").mkdir(parents=True, exist_ok=True)
    for item in records:
        crop = root / "crops" / f"{item['id']}.png"
        image = item.pop("_image").get_bitmap(render=False).to_pil().convert("RGB")
        crop_board(image).resize((628, 630)).save(crop)
        item["cropPath"] = str(crop)
    counts = {n: sum(r["chapter"] == n for r in records) for n in EXPECTED[args.volume]}
    print(f"chapters {ranges}")
    print(f"{len(records)} exercises {counts}, expected {EXPECTED[args.volume]}", flush=True)
    if args.detect_only:
        parser.write_json(root / "candidates.json", records)
        for item in records:
            print(item["id"], item["masterPDFPage"], item["captionSide"], item["heading"][:60], "|", item["question"][:90])
        return
    if counts != EXPECTED[args.volume]:
        raise SystemExit("exercise detection is off; not sending anything to ChessOCR")
    if not args.recheck:
        options = argparse.Namespace(endpoint=parser.DEFAULT_ENDPOINT, delay_seconds=5.2, retry_errors=args.retry_errors)
        parser.recognize_records(records, options, root / "recognition-checkpoint.json")
    else:
        import json
        saved = json.loads((root / "recognition-checkpoint.json").read_text(encoding="utf-8"))
        for item in records:
            item.update(saved.get(item["id"], {}))
    for item in records:
        check(item)
    chapters = [{"number": n, "name": TITLES[n], "firstPage": ranges[n][0], "lastPage": ranges[n][1]} for n in EXPECTED[args.volume]]
    parser.write_json(root / "positions.json", {"chapters": chapters, "positions": records})
    read = [r for r in records if r.get("piecePlacement")]
    print(f"{len(read)} of {len(records)} recognized; {sum(r['confirmedByMove'] for r in read)} confirmed by a printed move")
    for item in records:
        problems = doubts(item)
        if problems:
            print("check", item["id"], item["masterPDFPage"], item.get("sideSource"), item.get("sideToMove"), "; ".join(problems))


if __name__ == "__main__":
    main()
