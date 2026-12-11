#!/usr/bin/env python3
"""Extract, for every Positional Play exercise, who moves first in the author's
solution and how the game ended, from the cached OCR pages written by
commentary_parser.py (nothing is re-OCRed, nothing is hand-read).

The side to move in an exercise diagram is the side that plays the first move of
the solution, and that side usually won the game. Output: exercise-turns.json
with one record per game: firstMover ("w"/"b"), result ("1-0", "0-1", "1/2-1/2"
or ""), winner ("w"/"b"/"d"/""), resultSource ("score" or "prose" or "").
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import commentary_parser as cp

SCORE = re.compile(r"(?<![\d/])(1\s*[-–—]\s*0|0\s*[-–—]\s*1|(?:1/2|½)\s*[-–—]\s*(?:1/2|½))(?![\d/])")
PROSE_DRAW = re.compile(r"\bdrew\b|\bdraw(?:n)?\b|\bhalf a point\b|\bperpetual\b", re.I)
PROSE_WIN = re.compile(r"\b(White|Black)\s+(?:went on to |eventually |later )?(?:won|wins|win|converted|prevailed)\b", re.I)


def normalise_score(raw: str) -> str:
    raw = re.sub(r"\s+", "", raw).replace("–", "-").replace("—", "-").replace("½", "1/2")
    return raw


def scan(lines: list[str]) -> tuple[str, str, str]:
    for line in reversed(lines):
        match = SCORE.search(line)
        if match:
            result = normalise_score(match.group(1))
            return result, {"1-0": "w", "0-1": "b"}.get(result, "d"), "score"
    tail = " ".join(lines[-4:])
    wins = PROSE_WIN.findall(tail)
    if wins:
        return "", wins[-1][0][0].lower(), "prose"
    if PROSE_DRAW.search(tail):
        return "1/2-1/2", "d", "prose"
    return "", "", ""


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--commentary", default="tmp/positional-play/commentary/pages.json")
    cli.add_argument("--output", default="tmp/positional-play/commentary/exercise-turns.json")
    args = cli.parse_args()
    pages = sorted(json.loads(Path(args.commentary).read_text(encoding="utf-8")), key=lambda p: p["page"])
    records = []
    for game in cp.split_games(pages, 1):
        first = cp.first_move_side(cp.normalize("\n".join(game.lines)))
        result, winner, source = scan(game.lines)
        records.append({
            "exercise": game.number, "players": game.players, "page": game.page,
            "firstMover": first[0] if first else "", "result": result, "winner": winner, "resultSource": source,
        })
    Path(args.output).write_text(json.dumps(records, ensure_ascii=False, indent=1), encoding="utf-8")
    known = [r for r in records if r["firstMover"] and r["winner"] in ("w", "b")]
    agree = sum(r["firstMover"] == r["winner"] for r in known)
    print(json.dumps({
        "games": len(records), "noFirstMover": sum(not r["firstMover"] for r in records),
        "scoreFound": sum(r["resultSource"] == "score" for r in records),
        "proseOnly": sum(r["resultSource"] == "prose" for r in records),
        "noResult": sum(not r["winner"] for r in records),
        "firstMoverWhite": sum(r["firstMover"] == "w" for r in records),
        "winnerIsFirstMover": f"{agree}/{len(known)}",
    }))


if __name__ == "__main__":
    main()
