#!/usr/bin/env python3
"""Parse Chess Imbalances - A Grandmaster Guide (Mauricio Flores Rios).

The book is a digital PDF: diagrams are embedded 360x360 images and moves are in the text layer.
Lessons are chosen the way Chess Structures chose them: the first diagram of every annotated game,
plus the diagrams a chapter shows before its first game. Chapter 11 gives one puzzle per exercise.
Placements come from ChessOCR (5.2 s apart, checkpointed). Each one is then checked with
python-chess: games that print their moves from move 1 are replayed and compared with the diagram,
and the moves printed after a diagram must be legal in it, which also gives the side to move.
Writes positions.json; nothing is written to Neon or B2.

    python parse_chess_imbalances.py "book-sources/Mauricio Flores Rios/Chess Imbalances A Grandmaster Guide - Mauricio Flores Rios.pdf" [--detect-only]
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import chess
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c

import book_board_parser as parser

CHAPTERS: dict[int, tuple[str, int, int]] = {
    1: ("Preliminaries", 12, 29),
    2: ("Bishop against Knight", 30, 126),
    3: ("Opposite-Colored Bishops", 127, 266),
    4: ("The Bishop Pair", 267, 368),
    5: ("Rook against Two Minor Pieces", 369, 449),
    6: ("Pawn Sacrifices", 450, 530),
    7: ("Exchange Sacrifices", 531, 632),
    8: ("Piece Sacrifices", 633, 681),
    9: ("Queen against Anything", 682, 783),
    10: ("Imbalances in Practice", 784, 826),
    11: ("Exercises", 827, 876),
}
EXERCISE_CHAPTER = 11
EXERCISE_COUNT = 30
HEADER = re.compile(r"^(?:(\d{1,2})\.\s+)?([A-Z][^\d:]{1,45}?)\s+–\s+([A-Z][^\d:]{1,45}?)$")
VENUE = re.compile(r"(?:18|19|20)\d\d(?:\s*\([^)]*\))?$")
SECTION = re.compile(r"^[A-Z][^:]{2,50}?\s+–\s+Example\s+\d+$")
RESULT = re.compile(r"^(?:1\s?[–-]\s?0|0\s?[–-]\s?1|½\s?[–-]\s?½)$")
MOVE = re.compile(r"(?:(\d{1,3})(\.\.\.|\.)\s*)?(?<![A-Za-z0-9-])((?:[0O]-[0O](?:-[0O])?|[KQRBN][a-h]?[1-8]?x?[a-h][1-8]|[a-h](?:x[a-h])?[1-8](?:=[QRBN])?)(?![A-Za-z0-9]))")
STARTS_WITH_MOVE = re.compile(r"^(\d{1,3})(\.\.\.|\.)\s*(?=[KQRBNa-hO0])")


def reading_order(document) -> list[dict]:
    events: list[dict] = []
    for number in range(CHAPTERS[1][1], CHAPTERS[EXERCISE_CHAPTER][2] + 1):
        page = document[number - 1]
        text_page = page.get_textpage()
        items = []
        for image in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE], max_depth=3):
            if image.get_px_size() == (360, 360):
                bounds = image.get_bounds()
                items.append((bounds[3], {"page": number, "kind": "board", "image": image, "bounds": bounds}))
        for match in re.finditer(r"[^\r\n]+", text_page.get_text_range()):
            line = match.group(0).strip()
            if line and line != str(number):
                top = text_page.get_charbox(match.start())[3]
                items.append((top, {"page": number, "kind": "text", "text": line, "top": top}))
        events.extend(item for _, item in sorted(items, key=lambda pair: -pair[0]))
    return events


def find_headers(events: list[dict]) -> dict[int, dict]:
    headers: dict[int, dict] = {}
    for index, event in enumerate(events):
        if event["kind"] != "text":
            continue
        if SECTION.match(event["text"]):
            headers[index] = {"exercise": None, "players": event["text"], "venue": "", "page": event["page"], "top": event["top"]}
            continue
        match = HEADER.match(event["text"])
        if not match:
            continue
        following = next((e for e in events[index + 1:index + 4] if e["kind"] == "text"), None)
        if following and len(following["text"]) < 70 and (match.group(1) or VENUE.search(following["text"])):
            headers[index] = {"exercise": int(match.group(1)) if match.group(1) else None, "players": event["text"] if not match.group(1) else f"{match.group(2)} – {match.group(3)}", "venue": following["text"], "page": event["page"], "top": event["top"]}
    return headers


def chapter_of(page: int) -> int:
    return max(number for number, (_, first, _) in CHAPTERS.items() if page >= first)


def select(events: list[dict], headers: dict[int, dict]) -> list[dict]:
    records: list[dict] = []
    game, taken, counts, chapter = None, True, {}, 0
    for index, event in enumerate(events):
        if chapter_of(event["page"]) != chapter:
            chapter, game = chapter_of(event["page"]), None
        if index in headers:
            game, taken = {**headers[index], "index": index}, False
        if event["kind"] != "board":
            continue
        if game is None and chapter == EXERCISE_CHAPTER:
            continue
        if game is not None and taken:
            continue
        taken = True
        counts[chapter] = counts.get(chapter, 0) + 1
        before = [] if game is None or not game["venue"] else [e["text"] for e in events[game["index"] + 2:index] if e["kind"] == "text"]
        after = []
        for position in range(index + 1, len(events)):
            if position in headers or len(after) >= 120 or chapter_of(events[position]["page"]) != chapter:
                break
            if events[position]["kind"] == "text":
                after.append(events[position]["text"])
        number = game["exercise"] if game and chapter == EXERCISE_CHAPTER else counts[chapter]
        records.append({
            "id": f"ch{chapter}-diagram-{number}", "chapter": chapter, "number": number,
            "kind": "exercise" if chapter == EXERCISE_CHAPTER else ("game" if game and game["venue"] else "example"),
            "players": game["players"] if game else "", "venue": game["venue"] if game else "",
            "masterPDFPage": event["page"], "chapterPDFPage": event["page"] - CHAPTERS[chapter][1] + 1,
            "headerPage": game["page"] if game else None, "headerTop": game["top"] if game else None,
            "boardBounds": [round(value, 1) for value in event["bounds"]], "textBefore": before, "textAfter": after, "_image": event["image"],
        })
    return records


def replay_opening(lines: list[str], placement: str) -> chess.Board | None:
    moves = list(MOVE.finditer(re.sub(r"([0O])-\s+", r"\g<1>-", " ".join(lines))))
    straight = chess.Board()
    for match in moves:
        number, dots, san = match.groups()
        if number and (int(number) != straight.fullmove_number or (dots == ".") != straight.turn):
            continue
        try:
            straight.push_san(san.replace("0", "O"))
        except ValueError:
            continue
    if straight.board_fen() == placement:
        return straight
    states = {chess.Board().fen(): (chess.Board(), 0)}
    for match in moves:
        number, dots, san = match.groups()
        additions = {}
        for board, played in states.values():
            if number and (int(number) != board.fullmove_number or (dots == ".") != board.turn):
                continue
            after = board.copy(stack=False)
            try:
                after.push_san(san.replace("0", "O"))
            except ValueError:
                continue
            additions[after.fen()] = (after, played + 1)
        states.update(additions)
        if len(states) > 3000:
            states = dict(sorted(states.items(), key=lambda pair: -pair[1][1])[:3000])
    matching = [entry for entry in states.values() if entry[0].board_fen() == placement]
    if matching:
        return max(matching, key=lambda entry: entry[1])[0]
    furthest = max(states.values(), key=lambda entry: entry[1])
    return furthest[0] if furthest[1] >= 6 else None


def next_move_side(placement: str, lines: list[str]) -> tuple[str | None, str]:
    for line in lines[:60]:
        start = STARTS_WITH_MOVE.match(line)
        if not start:
            continue
        side = "w" if start.group(2) == "." else "b"
        board = chess.Board(f"{placement} {side} - - 0 {start.group(1)}")
        first = MOVE.match(line)
        if not first:
            continue
        try:
            move = castle_aware(board, first.group(3))
        except ValueError:
            continue
        return side, board.san(move)
    return None, ""


def castle_aware(board: chess.Board, san: str) -> chess.Move:
    san = san.replace("0", "O")
    if san.startswith("O-O"):
        home = "e1" if board.turn else "e8"
        board.castling_rights = board.castling_rights | chess.BB_SQUARES[chess.parse_square(("a" if san == "O-O-O" else "h") + home[1])]
    return board.parse_san(san)


def prompted_side(lines: list[str]) -> str | None:
    question = " ".join(lines[: next((i for i, line in enumerate(lines) if line.startswith("Show/Hide")), 0)])
    found = re.search(r"(?:best (?:move|continuation|plan|defen[cs]e) for|find|how (?:can|should|did|does)) (White|Black)", question, re.I)
    return found.group(1)[0].lower() if found else None


def check(record: dict) -> None:
    placement = record.get("piecePlacement")
    if not placement:
        return
    opening = replay_opening(record["textBefore"], placement) if record["textBefore"] else None
    if opening is not None:
        record["replayMatches"] = opening.board_fen() == placement
        record["replayFEN"] = opening.fen()
    side, move = next_move_side(placement, record["textAfter"])
    record["moveSide"], record["firstLegalMove"] = side, move
    record["promptSide"] = prompted_side(record["textAfter"]) if record["kind"] == "exercise" else None
    if record.get("replayMatches"):
        record["sideToMove"], record["sideSource"] = ("w" if opening.turn else "b"), "replay"
    elif side:
        record["sideToMove"], record["sideSource"] = side, "next move"
    elif record["promptSide"]:
        record["sideToMove"], record["sideSource"] = record["promptSide"], "question"
    else:
        record["sideToMove"], record["sideSource"] = "w", "default"
    board = chess.Board(f"{placement} {record['sideToMove']} - - 0 1")
    record["legal"] = board.is_valid()


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pdf")
    cli.add_argument("--output-root", default="tmp/chess-imbalances")
    cli.add_argument("--detect-only", action="store_true")
    cli.add_argument("--retry-errors", action="store_true")
    args = cli.parse_args()
    root = Path(args.output_root)
    document = pdfium.PdfDocument(args.pdf)
    events = reading_order(document)
    records = select(events, find_headers(events))
    (root / "crops").mkdir(parents=True, exist_ok=True)
    for record in records:
        crop = root / "crops" / f"{record['id']}.png"
        image = record.pop("_image").get_bitmap(render=False).to_pil().convert("RGB")
        image.crop((29, 13, 343, 328)).resize((628, 630)).save(crop)
        record["cropPath"] = str(crop)
    for chapter in CHAPTERS:
        mine = [r for r in records if r["chapter"] == chapter]
        print(f"chapter {chapter}: " + ", ".join(f"{sum(r['kind'] == kind for r in mine)} {kind}" for kind in ("game", "example", "exercise") if any(r["kind"] == kind for r in mine)))
    exercises = sorted(r["number"] for r in records if r["kind"] == "exercise")
    print(f"{len(records)} diagrams selected; missing exercises: {sorted(set(range(1, EXERCISE_COUNT + 1)) - set(exercises))}", flush=True)
    if args.detect_only:
        parser.write_json(root / "candidates.json", records)
        return
    if exercises != list(range(1, EXERCISE_COUNT + 1)):
        raise SystemExit("exercise detection is incomplete; not sending anything to ChessOCR")
    options = argparse.Namespace(endpoint=parser.DEFAULT_ENDPOINT, delay_seconds=5.2, retry_errors=args.retry_errors)
    parser.recognize_records(records, options, root / "recognition-checkpoint.json")
    for record in records:
        check(record)
    parser.write_json(root / "positions.json", {"chapters": [{"number": n, "name": name, "firstPage": a, "lastPage": b} for n, (name, a, b) in CHAPTERS.items()], "positions": records})
    read = [r for r in records if r.get("piecePlacement")]
    replayed = [r for r in read if "replayMatches" in r]
    print(f"{len(read)} of {len(records)} recognized; opening replay matches {sum(r['replayMatches'] for r in replayed)} of {len(replayed)}")
    for record in records:
        if not record.get("piecePlacement") or not record.get("legal") or record.get("replayMatches") is False or not (record.get("firstLegalMove") or record.get("replayMatches")):
            print("check", record["id"], record["masterPDFPage"], record["players"], {k: record.get(k) for k in ("error", "legal", "replayMatches", "firstLegalMove", "sideSource")})


if __name__ == "__main__":
    main()
