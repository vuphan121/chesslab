#!/usr/bin/env python3
"""Parse How to Study Chess on Your Own (Davorin Kuljasevic).

The book is a digital PDF like Chess Imbalances: diagrams are embedded 360x360 images and moves are
in the text layer. Puzzles are the chapter Preview questions and the numbered exercises (including
the Tactics Test and the positional mini test). Lessons are the first diagram of every numbered game
and "Example N.M" section, skipping diagrams captioned "analysis diagram".
The k-th "(back to the PREVIEW)" marker of a chapter answers its k-th Preview question.
Placements come from ChessOCR (5.2 s apart, checkpointed) and are checked with python-chess.
Writes positions.json; nothing is written to Neon or B2.

    python parse_study_chess.py "book-sources/How to Study Chess on Your Own/How To Study Chess On Your Own - Davorin Kuljasevic.pdf" [--detect-only]
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import chess
import pypdfium2 as pdfium

import book_board_parser as parser
from parse_chess_imbalances import next_move_side, replay_opening
from parse_chess_imbalances import pdfium_c

CHAPTERS: dict[int, tuple[str, int, int]] = {
    1: ("Do you study with the right mindset?", 11, 75),
    2: ("Fifteen study methods", 76, 166),
    3: ("Identify your study priorities", 167, 209),
    4: ("Choose the right resources for your study plan", 210, 243),
    5: ("Study your openings deeply", 244, 315),
    6: ("‘Dynamize’ your tactical training", 316, 372),
    7: ("Make your endgame study more enjoyable", 373, 443),
    8: ("Systemize your middlegame knowledge", 444, 503),
    9: ("Get organized – create a study plan", 504, 525),
}
PREVIEW_COUNT = 56
EXERCISE_COUNT = 34
GAME_COUNT = 71
GAME = re.compile(r"^Game (\d{1,2})$")
EXAMPLE = re.compile(r"^Example (\d\.\d{1,2})$")
EXERCISE = re.compile(r"^Exercise (\d\.\d{1,2})$")
PREVIEW = re.compile(r"^Chapter (\d) – Preview$")
SECTION_END = re.compile(r"^(?:Chapter \d.*|Tactics Test|Positional mini test.*|Exercise \d\.\d{1,2}.*)$")
CAPTION = re.compile(r"^(White|Black) to move$")
YEAR = re.compile(r"(?:18|19|20)\d\d|\(practice\)")


def reading_order(document) -> list[dict]:
    events: list[dict] = []
    for number in range(CHAPTERS[1][1], CHAPTERS[9][2] + 1):
        page = document[number - 1]
        text_page = page.get_textpage()
        items = []
        for image in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE], max_depth=3):
            if image.get_px_size() == (360, 360):
                bounds = image.get_bounds()
                items.append((bounds[3], {"page": number, "kind": "board", "image": image}))
        for match in re.finditer(r"[^\r\n]+", text_page.get_text_range()):
            line = match.group(0).strip()
            if line and line != str(number):
                top = text_page.get_charbox(match.start())[3]
                items.append((top, {"page": number, "kind": "text", "text": line, "top": top}))
        events.extend(item for _, item in sorted(items, key=lambda pair: -pair[0]))
    return events


def chapter_of(page: int) -> int:
    return max(number for number, (_, first, _) in CHAPTERS.items() if page >= first)


def text_at(events: list[dict], index: int) -> str:
    return events[index]["text"] if 0 <= index < len(events) and events[index]["kind"] == "text" else ""


def texts(events: list[dict], start: int, stop: int) -> list[str]:
    return [e["text"] for e in events[start:stop] if e["kind"] == "text"]


def after_text(events: list[dict], index: int, chapter: int) -> list[str]:
    lines: list[str] = []
    for event in events[index + 1:]:
        if len(lines) >= 80 or chapter_of(event["page"]) != chapter:
            break
        if event["kind"] == "text":
            if GAME.match(event["text"]):
                break
            lines.append(event["text"])
    return lines


def caption_side(events: list[dict], index: int) -> str | None:
    found = CAPTION.match(text_at(events, index + 1))
    return found.group(1)[0].lower() if found else None


def title(lines: list[str]) -> str:
    if not lines:
        return ""
    if len(lines) > 2 and YEAR.search(lines[2]) and not YEAR.search(lines[1]):
        return f"{lines[0]} – {lines[1]}, {lines[2]}"
    if len(lines) > 1 and YEAR.search(lines[1]):
        return f"{lines[0]}, {lines[1]}"
    return lines[0]


def record(events: list[dict], index: int, chapter: int, kind: str, label: str, **extra) -> dict:
    event = events[index]
    return {
        "id": f"ch{chapter}-{kind}-{label}", "chapter": chapter, "kind": kind, "label": label,
        "masterPDFPage": event["page"], "chapterPDFPage": event["page"] - CHAPTERS[chapter][1] + 1,
        "boardIndex": index, "captionSide": caption_side(events, index), "_image": event["image"], **extra,
    }


def select_previews(events: list[dict]) -> list[dict]:
    previews: dict[int, list[dict]] = {}
    answers: dict[int, list[int]] = {}
    inside = 0
    for index, event in enumerate(events):
        chapter = chapter_of(event["page"])
        if event["kind"] == "text":
            if PREVIEW.match(event["text"]):
                inside = chapter
            elif event["text"] == f"Chapter {chapter}":
                inside = 0
            if "back to the PREVIEW" in event["text"]:
                answers.setdefault(chapter, []).append(index)
        elif inside:
            mine = previews.setdefault(chapter, [])
            stop = next(i for i in range(index + 1, len(events)) if "go to the ANSWER" in text_at(events, i))
            lines = texts(events, index + 1, stop)
            question = " ".join(line for line in lines if not CAPTION.match(line))
            mine.append(record(events, index, chapter, "preview", str(len(mine) + 1), question=question))
    records = []
    for chapter, mine in previews.items():
        if len(mine) != len(answers.get(chapter, [])):
            raise SystemExit(f"chapter {chapter}: {len(mine)} preview questions but {len(answers.get(chapter, []))} answers")
        for item, marker in zip(mine, answers[chapter]):
            pixels = item["_image"].get_bitmap(render=False).to_pil().tobytes()
            nearby = [
                i for i in range(max(0, marker - 4), marker + 5)
                if events[i]["kind"] == "board" and events[i]["image"].get_bitmap(render=False).to_pil().tobytes() == pixels
            ]
            start = min([marker, *nearby])
            item["answerMatchesDiagram"] = bool(nearby)
            item["solutionMasterPage"] = events[start]["page"]
            item["solutionText"] = after_text(events, marker, chapter)
            records.append(item)
    return records


def select_exercises(events: list[dict]) -> list[dict]:
    records, seen = [], set()
    for index, event in enumerate(events):
        found = EXERCISE.match(event.get("text", ""))
        if not found or found.group(1) in seen:
            continue
        label = found.group(1)
        board = next((i for i in range(index + 1, index + 8) if events[i]["kind"] == "board"), None)
        if board is None:
            continue
        seen.add(label)
        hide = next(i for i in range(board, len(events)) if text_at(events, i).startswith("Show/Hide"))
        heading = texts(events, index + 1, board)
        lines = texts(events, board + 1, hide)
        chapter = chapter_of(events[board]["page"])
        records.append(record(
            events, board, chapter, "exercise", label,
            heading=title(heading), question=" ".join(line for line in lines if not CAPTION.match(line)),
            startPage=event["page"], startTop=event["top"], endPage=events[hide]["page"], endTop=events[hide]["top"],
            solutionMasterPage=events[hide]["page"], solutionText=after_text(events, hide, chapter),
        ))
    for hide, event in enumerate(events):
        found = EXERCISE.match(text_at(events, hide + 1))
        if not event.get("text", "").startswith("Show/Hide") or not found or found.group(1) in seen:
            continue
        label = found.group(1)
        header = next(i for i in range(hide, -1, -1) if text_at(events, i) == f"Example {label}")
        board = next(i for i in range(header, hide) if events[i]["kind"] == "board")
        seen.add(label)
        lead = texts(events, header + 1, board)
        chapter = chapter_of(events[board]["page"])
        records.append(record(
            events, board, chapter, "exercise", label,
            heading=title(lead), question=" ".join(texts(events, board + 1, hide)), textBefore=lead,
            startPage=events[header]["page"], startTop=events[header]["top"], endPage=events[hide]["page"], endTop=events[hide]["top"],
            solutionMasterPage=events[hide]["page"], solutionText=after_text(events, hide, chapter),
        ))
    return records


def select_lessons(events: list[dict]) -> tuple[list[dict], list[str]]:
    records, empty = [], []
    section = None
    for index, event in enumerate(events):
        if event["kind"] == "text":
            line = event["text"]
            game, example = GAME.match(line), EXAMPLE.match(line)
            if game or example or SECTION_END.match(line):
                if section:
                    empty.append(f"{section['kind']} {section['label']}")
                section = {"kind": "game" if game else "example", "label": (game or example).group(1), "index": index} if game or example else None
        elif section and text_at(events, index + 1) != "analysis diagram":
            chapter = chapter_of(event["page"])
            lead = texts(events, section["index"] + 1, index)
            records.append(record(
                events, index, chapter, section["kind"], section["label"],
                heading=title(lead), textBefore=lead, textAfter=after_text(events, index, chapter),
                headerPage=events[section["index"]]["page"],
            ))
            section = None
    return records, empty


def legal_side(placement: str, side: str) -> bool:
    return chess.Board(f"{placement} {side} - - 0 1").is_valid()


def check(item: dict) -> None:
    placement = item.get("piecePlacement")
    if not placement:
        return
    after = item.get("textAfter") or item.get("solutionText") or []
    opening = replay_opening(item["textBefore"], placement) if item.get("textBefore") else None
    if opening is not None:
        item["replayMatches"] = opening.board_fen() == placement
        item["replayFEN"] = opening.fen()
    side, move = next_move_side(placement, after)
    item["moveSide"], item["firstLegalMove"] = side, move
    if item["captionSide"]:
        item["sideToMove"], item["sideSource"] = item["captionSide"], "caption"
    elif item.get("replayMatches"):
        item["sideToMove"], item["sideSource"] = ("w" if opening.turn else "b"), "replay"
    elif side:
        item["sideToMove"], item["sideSource"] = side, "next move"
    else:
        item["sideToMove"], item["sideSource"] = "w", "default"
    item["legal"] = legal_side(placement, item["sideToMove"])


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pdf")
    cli.add_argument("--output-root", default="tmp/study-chess")
    cli.add_argument("--detect-only", action="store_true")
    cli.add_argument("--retry-errors", action="store_true")
    args = cli.parse_args()
    root = Path(args.output_root)
    document = pdfium.PdfDocument(args.pdf)
    events = reading_order(document)
    previews = select_previews(events)
    exercises = select_exercises(events)
    lessons, empty = select_lessons(events)
    puzzle_boards = {item["boardIndex"] for item in exercises}
    lessons = [item for item in lessons if item["boardIndex"] not in puzzle_boards]
    records = sorted([*previews, *exercises, *lessons], key=lambda item: item["boardIndex"])
    (root / "crops").mkdir(parents=True, exist_ok=True)
    for item in records:
        crop = root / "crops" / f"{item['id']}.png"
        image = item.pop("_image").get_bitmap(render=False).to_pil().convert("RGB")
        image.crop((29, 13, 343, 328)).resize((628, 630)).save(crop)
        item["cropPath"] = str(crop)
    for chapter in CHAPTERS:
        mine = [r for r in records if r["chapter"] == chapter]
        print(f"chapter {chapter}: " + ", ".join(f"{sum(r['kind'] == kind for r in mine)} {kind}" for kind in ("preview", "game", "example", "exercise")))
    print(f"{len(records)} diagrams selected; sections without a diagram: {empty}", flush=True)
    games = sum(r["kind"] == "game" for r in records)
    if args.detect_only:
        for item in records:
            print(item["id"], item["masterPDFPage"], item.get("headerPage", ""), item["captionSide"], (item.get("heading") or item.get("question", ""))[:90])
        parser.write_json(root / "candidates.json", records)
        return
    if len(previews) != PREVIEW_COUNT or len(exercises) != EXERCISE_COUNT or games > GAME_COUNT:
        raise SystemExit(f"detection is off ({len(previews)} previews, {len(exercises)} exercises, {games} games); not sending anything to ChessOCR")
    options = argparse.Namespace(endpoint=parser.DEFAULT_ENDPOINT, delay_seconds=5.2, retry_errors=args.retry_errors)
    parser.recognize_records(records, options, root / "recognition-checkpoint.json")
    for item in records:
        check(item)
    parser.write_json(root / "positions.json", {"chapters": [{"number": n, "name": name, "firstPage": a, "lastPage": b} for n, (name, a, b) in CHAPTERS.items()], "positions": records})
    read = [r for r in records if r.get("piecePlacement")]
    replayed = [r for r in read if "replayMatches" in r]
    print(f"{len(read)} of {len(records)} recognized; opening replay matches {sum(r['replayMatches'] for r in replayed)} of {len(replayed)}")
    for item in records:
        disagree = item.get("moveSide") and item.get("moveSide") != item.get("sideToMove")
        if not item.get("piecePlacement") or not item.get("legal") or item.get("replayMatches") is False or disagree or not (item.get("firstLegalMove") or item.get("replayMatches")):
            print("check", item["id"], item["masterPDFPage"], {k: item.get(k) for k in ("error", "legal", "replayMatches", "sideSource", "sideToMove", "moveSide", "firstLegalMove")})


if __name__ == "__main__":
    main()
