#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys

import build_attack_defence as build
import parse_endgame_play as endgame

build.PDF = endgame.base.PDF
build.ROOT = endgame.base.ROOT
build.find_chapters = endgame.find_chapters
build.TITLE_HEADING = re.compile(
    r"^(\d{1,2})\s?\.(?:$|\s?[A-Z][A-Za-z.' ]{2,30},(?: [A-Z][A-Za-z ]{3,30})? ?[12] ?[09] ?\d ?\d$"
    r"|\s?Aagaard,? [12] ?[09] ?\d ?\d$)"
)

LESSON_PAGES = {26, 42, 84}
find_exercise_groups = build.exercise_groups


def exercise_groups(chapter: int, first: int):
    examples, exercises = find_exercise_groups(chapter, first)
    return examples, [record for record in exercises if record["masterPDFPage"] not in LESSON_PAGES]


build.exercise_groups = exercise_groups


SOLUTION_MASTER_PAGES = {(5, 46): 147}


def apply_solution_pages() -> None:
    path = build.ROOT / "study.json"
    study = json.loads(path.read_text(encoding="utf-8"))
    ranges = endgame.find_chapters()
    for chapter in study["chapters"]:
        for item in chapter["items"]:
            page = SOLUTION_MASTER_PAGES.get((chapter["number"], item.get("exercise")))
            if page:
                item["solutionPage"] = page - ranges[chapter["number"]][1] + 1
    path.write_text(json.dumps(study, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    build.main()
    if "--check-only" not in sys.argv:
        apply_solution_pages()
