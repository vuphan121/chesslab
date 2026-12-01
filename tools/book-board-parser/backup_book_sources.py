#!/usr/bin/env python3
"""Back up book source files to the private agent-files repository.

book_sections.py, which every Book Study book has to run, calls this for the book's source PDF, so a
parsed book is backed up without a separate step. It can also be run by hand; with no arguments it
backs up every book in book-sources/.

Every book sits in a category folder, book-sources/<Category>/<file>, named like the category the
Book Study picker shows it under. The backup keeps the same layout.

    python tools/book-board-parser/backup_book_sources.py [book.pdf ...]

It copies new or changed files into chesslab/book-sources/ of a local agent-files clone (next to this
checkout, or AGENT_FILES_DIR), updates its README table and SHA256SUMS, commits only that folder,
pushes, and checks that the pushed files match. It refuses to push if the repository can be read
without signing in, because these are purchased books.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
FOLDER = "chesslab/book-sources"
BOOK_TYPES = {".pdf", ".djvu", ".epub"}
GITHUB_FILE_LIMIT = 100 * 1000 * 1000


class BackupError(RuntimeError):
    pass


def git(clone: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(clone), "-c", "core.quotepath=off", *args], capture_output=True, text=True, encoding="utf-8")
    if done.returncode != 0:
        raise BackupError(f"git {args[0]} failed: {done.stderr.strip() or done.stdout.strip()}")
    return done.stdout


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def require_private(remote: str) -> None:
    found = re.search(r"github\.com[:/]([^/]+)/(.+?)(?:\.git)?$", remote.strip())
    if not found:
        raise BackupError("the agent-files remote is not a GitHub repository, so its visibility cannot be checked")
    try:
        urllib.request.urlopen(f"https://api.github.com/repos/{found.group(1)}/{found.group(2)}", timeout=30)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return
        raise BackupError(f"could not check that the backup repository is private (HTTP {error.code})") from error
    except urllib.error.URLError as error:
        raise BackupError(f"could not check that the backup repository is private ({error.reason})") from error
    raise BackupError("the backup repository can be read without signing in; not pushing purchased books to it")


def categorised(source: Path) -> str:
    path = source.resolve()
    root = (REPO_ROOT / "book-sources").resolve()
    if path.parent.parent != root:
        raise BackupError(f"{source} is not in a category folder; move it to book-sources/<Category>/")
    return path.relative_to(root).as_posix()


def book_files(folder: Path) -> list[Path]:
    return sorted((p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in BOOK_TYPES), key=lambda p: p.relative_to(folder).as_posix())


def readme_with_rows(text: str, names: list[str]) -> str:
    lines = text.split("\n")
    table = [i for i, line in enumerate(lines) if line.startswith("|")]
    if not table:
        raise BackupError("the backup README has no book table")
    missing = [name for name in names if not any(line.startswith(f"| `{name}` |") for line in lines)]
    rows = [f"| `{name}` | {Path(name).stem.rsplit(' - ', 1)[0]} |" for name in missing]
    lines[table[-1] + 1:table[-1] + 1] = rows
    return "\n".join(lines)


def backup(sources: list[Path]) -> None:
    clone = Path(os.environ.get("AGENT_FILES_DIR") or REPO_ROOT.parent / "agent-files")
    target = clone / FOLDER
    if not target.is_dir():
        raise BackupError(f"no agent-files clone with {FOLDER} at {clone}; clone it there or set AGENT_FILES_DIR")
    names = {source: categorised(source) for source in sources}
    for source in sources:
        if not source.is_file():
            raise BackupError(f"{source} does not exist")
        if source.stat().st_size >= GITHUB_FILE_LIMIT:
            raise BackupError(f"{source.name} is over GitHub's 100 MB file limit")
    if git(clone, "diff", "--cached", "--name-only").strip():
        raise BackupError("the agent-files clone already has staged changes; commit or unstage them first")
    git(clone, "pull", "--ff-only", "--quiet")
    for source in sources:
        for other in book_files(target):
            if other.name == source.name and other.relative_to(target).as_posix() != names[source]:
                raise BackupError(f"{source.name} is already backed up as {other.relative_to(target).as_posix()}; move that copy with git mv first")
    changed = []
    for source in sources:
        copy = target / names[source]
        if not copy.exists() or sha256(copy) != sha256(source):
            copy.parent.mkdir(exist_ok=True)
            shutil.copy2(source, copy)
            changed.append(names[source])
    books = [p.relative_to(target).as_posix() for p in book_files(target)]
    sums = "".join(f"{sha256(target / name)} *{name}\n" for name in books)
    (target / "SHA256SUMS").write_bytes(sums.encode("utf-8"))
    readme = target / "README.md"
    text = readme.read_text(encoding="utf-8")
    updated = readme_with_rows(text, books)
    if updated != text:
        readme.write_text(updated, encoding="utf-8", newline="\n")
    git(clone, "add", "--", FOLDER)
    if git(clone, "diff", "--cached", "--name-only").strip():
        require_private(git(clone, "remote", "get-url", "origin"))
        summary = ", ".join(Path(n).stem for n in changed) or "update the book list and checksums"
        git(clone, "commit", "--quiet", "-m", f"chesslab: back up book sources: {summary}")
    if git(clone, "log", "--oneline", "@{upstream}..HEAD").strip():
        require_private(git(clone, "remote", "get-url", "origin"))
        git(clone, "push", "--quiet")
    git(clone, "fetch", "--quiet")
    for source in sources:
        local = git(clone, "hash-object", "--no-filters", str(source.resolve())).strip()
        remote = git(clone, "rev-parse", f"@{{upstream}}:{FOLDER}/{names[source]}").strip()
        if local != remote:
            raise BackupError(f"{source.name}: the pushed copy does not match the local file")
    print(f"backup: {len(sources)} book file(s) are in agent-files and match; {len(changed)} copied now")


def main() -> None:
    chosen = [Path(arg) for arg in sys.argv[1:]]
    if not chosen:
        chosen = book_files(REPO_ROOT / "book-sources")
    try:
        backup(chosen)
    except BackupError as error:
        raise SystemExit(f"BACKUP FAILED: {error}") from error


if __name__ == "__main__":
    main()
