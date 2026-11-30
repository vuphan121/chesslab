#!/usr/bin/env python3
"""Build the intro, appendix and other non-chapter sections of a Book Study book.

The View PDF page only serves one chapter or section at a time, so every source page that is not in a
chapter PDF has to be in a section PDF. This tool works that out itself: it renders every source page
and every chapter-PDF page, matches them, and cuts the unmatched source pages into sections. Sections
are named from the source's top-level bookmarks when it has real ones, otherwise "Front matter",
"Between chapters A and B" or "End matter". Never pick the page ranges by hand.

    python tools/book-board-parser/book_sections.py <book-id> <source.pdf> --chapters tmp/<book>/pdf/chapter-{n}.pdf --numbers 1-9

--chapters may be repeated when chapters live in more than one folder; for each number the first
pattern whose file exists is used. The source PDF is then backed up to agent-files (backup_book_sources.py).
Writes tmp/book-sections/<book-id>/sections.json and one PDF per
section, then upload them with: go run ./cmd/uploadbooksections (from backend/).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

import pypdfium2 as pdfium

from backup_book_sources import BackupError, backup

SCALE = 0.35


def fingerprint(document, index: int) -> tuple[str, bool]:
    image = document[index].render(scale=SCALE, grayscale=True).to_pil().convert("L")
    low, high = image.getextrema()
    digest = hashlib.sha1(f"{image.size}".encode() + image.tobytes()).hexdigest()
    return digest, high - low < 8


def numbers(spec: str) -> list[int]:
    found: list[int] = []
    for part in spec.split(","):
        first, _, last = part.partition("-")
        found.extend(range(int(first), int(last or first) + 1))
    return found


def match_chapter(chapter_prints: list[str], source_index: dict[str, list[int]]) -> list[int | None]:
    matched: list[int | None] = [None] * len(chapter_prints)
    for position, value in enumerate(chapter_prints):
        candidates = source_index.get(value, [])
        if len(candidates) == 1:
            matched[position] = candidates[0]
    for step, order in ((1, range(1, len(matched))), (-1, range(len(matched) - 2, -1, -1))):
        for position in order:
            neighbour = matched[position - step]
            if matched[position] is None and neighbour is not None and neighbour + step in source_index.get(chapter_prints[position], []):
                matched[position] = neighbour + step
    return matched


def top_bookmarks(document) -> dict[int, str]:
    entries = []
    for item in document.get_toc():
        destination = item.get_dest()
        index = destination.get_index() if destination else None
        if index is not None and item.level == 0:
            entries.append((index, " ".join(item.get_title().split())))
    if len(entries) > len(document) / 2:
        return {}
    found: dict[int, str] = {}
    for index, name in entries:
        if name and "�" not in name:
            found.setdefault(index, name)
    return found


def uncovered_runs(total: int, covered: dict[int, int]) -> list[tuple[int, int, int]]:
    runs, start, after = [], None, 0
    for index in range(total + 1):
        if index < total and index not in covered:
            start = index if start is None else start
            continue
        if start is not None:
            runs.append((start, index - 1, after))
            start = None
        if index < total:
            after = covered[index]
    return runs


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40].strip("-")


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("book_id")
    cli.add_argument("source")
    cli.add_argument("--chapters", action="append", required=True, help="chapter PDF path with {n} for the chapter number")
    cli.add_argument("--numbers", required=True, help="chapter numbers the book has, e.g. 1-9 or 1-3,16")
    cli.add_argument("--output-root", default="tmp/book-sections")
    args = cli.parse_args()

    source = pdfium.PdfDocument(args.source)
    total = len(source)
    prints, blank = [], []
    for index in range(total):
        value, empty = fingerprint(source, index)
        prints.append(value)
        blank.append(empty)
    source_index: dict[str, list[int]] = {}
    for index, value in enumerate(prints):
        source_index.setdefault(value, []).append(index)

    covered: dict[int, int] = {}
    for number in numbers(args.numbers):
        path = next((Path(p.format(n=number)) for p in args.chapters if Path(p.format(n=number)).exists()), None)
        if path is None:
            raise SystemExit(f"chapter {number}: no chapter PDF found")
        chapter = pdfium.PdfDocument(path)
        matched = match_chapter([fingerprint(chapter, i)[0] for i in range(len(chapter))], source_index)
        hits = [m for m in matched if m is not None]
        if not hits:
            raise SystemExit(f"chapter {number}: none of {len(chapter)} pages match the source PDF")
        print(f"chapter {number}: source pages {min(hits) + 1}-{max(hits) + 1}, {len(hits)} of {len(chapter)} chapter pages matched")
        for index in hits:
            covered[index] = number

    bookmarks = top_bookmarks(source)
    root = Path(args.output_root) / args.book_id
    shutil.rmtree(root, ignore_errors=True)
    root.mkdir(parents=True)
    sections, used, skipped_blank = [], set(), []
    last_chapter = max(covered.values())
    first_covered = min(covered)
    for first, last, after in uncovered_runs(total, covered):
        cuts = sorted({first, *(i for i in bookmarks if first < i <= last)})
        for position, begin in enumerate(cuts):
            end = cuts[position + 1] - 1 if position + 1 < len(cuts) else last
            if all(blank[begin:end + 1]):
                skipped_blank.extend(range(begin + 1, end + 2))
                continue
            if begin in bookmarks:
                name = bookmarks[begin]
            elif end < first_covered:
                name = "Front matter"
            elif after == last_chapter:
                name = "End matter"
            else:
                name = f"After chapter {after}"
            key = base = slug(name) or "section"
            suffix = 2
            while key in used:
                key, suffix = f"{base}-{suffix}", suffix + 1
            used.add(key)
            position_after = 0 if end < first_covered else after
            part = pdfium.PdfDocument.new()
            part.import_pages(source, list(range(begin, end + 1)))
            part.save(root / f"section-{key}.pdf")
            sections.append({"key": key, "title": name, "afterChapter": position_after, "firstPage": begin + 1, "lastPage": end + 1})

    in_sections = {page for s in sections for page in range(s["firstPage"], s["lastPage"] + 1)}
    missing = set(range(1, total + 1)) - in_sections - {i + 1 for i in covered} - set(skipped_blank)
    if missing:
        raise SystemExit(f"pages not served by any chapter or section: {sorted(missing)}")
    (root / "sections.json").write_text(json.dumps({"sections": sections}, indent=1), encoding="utf-8")
    for s in sections:
        size = (root / f"section-{s['key']}.pdf").stat().st_size // 1024
        print(f"  section after chapter {s['afterChapter']}: pages {s['firstPage']}-{s['lastPage']} {size} KB  {s['title']}")
    print(f"{args.book_id}: {total} source pages = {len(covered)} in chapters, {len(in_sections)} in {len(sections)} sections, {len(skipped_blank)} blank skipped")
    try:
        backup([Path(args.source)])
    except BackupError as error:
        raise SystemExit(f"sections were built, but BACKUP FAILED: {error}") from error


if __name__ == "__main__":
    main()
