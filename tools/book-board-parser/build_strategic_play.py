#!/usr/bin/env python3
from __future__ import annotations

import json
import sys

import build_attack_defence as build
import parse_strategic_play as strategic

build.PDF = strategic.base.PDF
build.ROOT = strategic.base.ROOT
build.find_chapters = strategic.find_chapters

SOLUTION_MASTER_PAGES = {(1, 9): 57, (4, 10): 224}


def apply_solution_pages() -> None:
    path = build.ROOT / "study.json"
    study = json.loads(path.read_text(encoding="utf-8"))
    ranges = strategic.find_chapters()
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
