# Study from Book

The Study from Book page is a reader and free-play board workspace. A student
selects a section, sees the corresponding PDF page, and explores the supplied
position on the board. Their move tree exists only for that browser session;
changing sections starts a fresh board.

## Study activity tracking

The first successful move in a lesson or puzzle records one activity event for
the authenticated student. Events are deduplicated to one per user, book,
chapter, item, and UTC clock hour, so repeated moves, tabs, and request retries
do not inflate the count. Each event keeps the book/chapter context, the item
type (`lesson` or `puzzle`), and its server timestamp. Activity is separate
from completion: a student can explore freely without marking an item complete.

## Content and copyright

- Purchased source PDFs are private. The master PDF used for local preparation
  is `book-sources/Yusupov series/Build Up Your Chess 1 The Fundamentals - Artur Yusupov.pdf`; it is gitignored and must never be committed.
- The app stores only structured chess facts (FEN, side to move, chapter/item
  identifiers, and optional source-page numbers) plus app-authored labels.
- Production book records live in Neon Postgres. Chapter PDFs live in the
  private Backblaze B2 bucket configured by `B2_*` environment variables and
  are streamed only after the app's normal authentication check.

## Active data model

`Book` contains chapters; every item is a `lesson` or `puzzle` with a FEN and
`sideToMove`. The client uses that position as a free-play starting point. It
does not load a prepared book line, reveal a solution, or persist the moves a
student makes.

```jsonc
{
  "id": "example-book",
  "title": "Example",
  "author": "Author",
  "chapters": [{
    "id": "example-ch1",
    "number": 1,
    "name": "Chapter 1",
    "items": [{
      "id": "example-ch1-1",
      "chapterId": "example-ch1",
      "type": "lesson",
      "fen": "...",
      "sideToMove": "w",
      "sourcePage": 12,
      "bookPage": 14,
      "masterPDFPage": 12
    }]
  }]
}
```

The backend validates each FEN and confirms that `sideToMove` matches the FEN.
Before validating, it rewrites each FEN's castling field from piece placement
(`chess.NormalizeSetupCastling`). A diagram doesn't show castling rights, so a
king and rook still on their home squares are assumed able to castle, and a
claimed right whose king or rook isn't home is dropped. Extraction doesn't need
to get the castling field right.
`sourcePage` is chapter-local (for the reader), while `bookPage` and
`masterPDFPage` preserve the original physical location for diagram extraction
and review.
Each chapter is stored separately under
`books/<book-id>/chapter-<number>.pdf`. The reader requests only
`/api/books/{id}/chapters/{chapterId}/source.pdf`, never a whole-book file or
a client-supplied object name. The backend authenticates to B2 and streams the
chapter bytes; neither B2 keys nor B2 download tokens reach the browser.

## Build Up Your Chess 1 source-page map

The table below is the canonical page map for the private master file
`Build Up Your Chess 1 The Fundamentals - Artur Yusupov.pdf` (263 physical PDF pages). `Book page` is the printed page number
visible in the book; `master PDF` is its 1-based physical page in the source
file. The first numbered page has an offset of two: `master PDF = book page -
2`.

The `chapter PDF` column is 1-based inside the individually stored object.
When recording a future diagram/board extraction, save all three values:
`bookPage`, `masterPDFPage`, and `chapterPDFPage`. For a diagram on chapter
page `n`, derive `masterPDFPage = chapterStartMasterPDFPage + n - 1` and
`bookPage = masterPDFPage + 2`. This avoids losing the actual book location
when a chapter is later re-exported or parsed.

| # | Chapter | Object | Book pages | Master PDF pages | Chapter PDF pages |
| --- | --- | --- | --- | --- | --- |
| 1 | Mating motifs | `books/build-up-your-chess-1/chapter-1.pdf` | 8-17 | 6-15 | 1-10 |
| 2 | Mating motifs 2 | `books/build-up-your-chess-1/chapter-2.pdf` | 18-29 | 16-27 | 1-12 |
| 3 | Basic opening principles | `books/build-up-your-chess-1/chapter-3.pdf` | 30-43 | 28-41 | 1-14 |
| 4 | Simple pawn endings | `books/build-up-your-chess-1/chapter-4.pdf` | 44-53 | 42-51 | 1-10 |
| 5 | Double check | `books/build-up-your-chess-1/chapter-5.pdf` | 54-63 | 52-61 | 1-10 |
| 6 | The value of the pieces | `books/build-up-your-chess-1/chapter-6.pdf` | 64-73 | 62-71 | 1-10 |
| 7 | The discovered attack | `books/build-up-your-chess-1/chapter-7.pdf` | 74-81 | 72-79 | 1-8 |
| 8 | Centralizing the pieces | `books/build-up-your-chess-1/chapter-8.pdf` | 82-91 | 80-89 | 1-10 |
| 9 | Mate in two moves | `books/build-up-your-chess-1/chapter-9.pdf` | 92-99 | 90-97 | 1-8 |
| 10 | The opposition | `books/build-up-your-chess-1/chapter-10.pdf` | 100-109 | 98-107 | 1-10 |
| 11 | The pin | `books/build-up-your-chess-1/chapter-11.pdf` | 110-119 | 108-117 | 1-10 |
| 12 | The double attack | `books/build-up-your-chess-1/chapter-12.pdf` | 120-127 | 118-125 | 1-8 |
| 13 | Realizing a material advantage | `books/build-up-your-chess-1/chapter-13.pdf` | 128-137 | 126-135 | 1-10 |
| 14 | Open files and Outposts | `books/build-up-your-chess-1/chapter-14.pdf` | 138-147 | 136-145 | 1-10 |
| 15 | Combinations | `books/build-up-your-chess-1/chapter-15.pdf` | 148-155 | 146-153 | 1-8 |
| 16 | Queen against pawn | `books/build-up-your-chess-1/chapter-16.pdf` | 156-163 | 154-161 | 1-8 |
| 17 | Stalemate motifs | `books/build-up-your-chess-1/chapter-17.pdf` | 164-171 | 162-169 | 1-8 |
| 18 | Forced variations | `books/build-up-your-chess-1/chapter-18.pdf` | 172-181 | 170-179 | 1-10 |
| 19 | Combinations involving promotion | `books/build-up-your-chess-1/chapter-19.pdf` | 182-191 | 180-189 | 1-10 |
| 20 | Weak points | `books/build-up-your-chess-1/chapter-20.pdf` | 192-201 | 190-199 | 1-10 |
| 21 | Pawn combinations | `books/build-up-your-chess-1/chapter-21.pdf` | 202-211 | 200-209 | 1-10 |
| 22 | The wrong bishop | `books/build-up-your-chess-1/chapter-22.pdf` | 212-221 | 210-219 | 1-10 |
| 23 | Smothered mate | `books/build-up-your-chess-1/chapter-23.pdf` | 222-231 | 220-229 | 1-10 |
| 24 | Gambits | `books/build-up-your-chess-1/chapter-24.pdf` | 232-243 | 230-241 | 1-12 |

The final test (book pages 244-251 / master PDF pages 242-249) and appendices
are intentionally not chapter objects yet. They need their own section IDs in
the study data before the reader can request them.

### Chapter 2 board-location audit

Chapter 2 (Mating motifs 2) was rendered from master PDF pages 16-27 and
checked against the existing study data. The external board recognizer found
27 diagrams on book pages 18-25. All 24 existing Chapter 2 lesson/puzzle
items matched one OCR piece placement uniquely and now store `sourcePage`,
`bookPage`, and `masterPDFPage` in Neon.

Three additional diagrams are valid board positions but are not currently a
lesson or puzzle. They remain unassigned until their intended study treatment
is chosen:

| Diagram ID | Book page | Master PDF page | Chapter PDF page | Piece placement |
| --- | --- | --- | --- | --- |
| `buyc1-ch2-p017-02` | 19 | 17 | 2 | `q1r1k2r/1b3pp1/p3p3/P1b4n/1pN1P2p/3BBP2/1P2Q1PP/R4R1K` |
| `buyc1-ch2-p017-03` | 19 | 17 | 2 | `q1r4r/1b2kpp1/p3p3/P1b5/1pN1P3/3BBPp1/1P4P1/R3QRK1` |
| `buyc1-ch2-p019-02` | 21 | 19 | 4 | `r1bq1rk1/ppp2ppp/2n5/6NQ/2BPp3/2P5/P4PPP/R1B3K1` |

## Offline board-parser workflow

The production app does not perform PDF-to-position extraction. The tracked,
opt-in admin tool at `tools/book-board-parser/` is for preparing a chapter
locally. It renders only the requested master-PDF page range, locates boards,
assigns a consecutive `chapter-diagram` number in visual reading order, reads
the outlined turn triangle, and submits tight board crops to ChessOCR for the
piece placement.

The tool enforces a five-second minimum between recognition requests and saves
a checkpoint after every crop, so an interrupted run can resume without
repeating successful calls. Its local rendered pages, crops, checkpoint, and
JSON review output belong under `tools/book-board-parser/work/` or `tmp/` and
are gitignored. It never uploads source PDF pages or writes application data.

Run it with `--validate-api http://localhost:8080` to compare the extracted
piece placements and sides to move against the current Neon records. Validation
only reports counts; new/extra diagrams remain review candidates until someone
explicitly seeds them as book items. The Chapter 1 and Chapter 2 baseline runs
produced 25/25 and 24/24 existing-record FEN and turn matches respectively;
Chapter 2 also contains three recognized diagrams not yet used as study items.

Older PaddleOCR/TroCR labeling and fine-tuning experiments remain retired. They
are neither a production dependency nor part of the offline parser.

### Importing parsed positions into Neon

`backend/cmd/importparsedboards` is the scalable follow-up to the offline
parser. It reads the ignored parser output, preserves the existing Chapters 1
and 2 record data in Neon, and replaces only Chapters 3-24 with validated
free-play lesson items. Every imported item has a source-page triple and the
original app-authored prompt `Explore the position on the board.`; it does not
copy book prose or invent a puzzle solution.

The importer is a dry run by default. `--apply` is required to upsert the
merged book data. A parsed diagram is excluded unless it has both a structurally
valid piece placement and a `w`/`b` side to move. To review exclusions, run
`tools/book-board-parser/review_failures.py` and then
`review_server.py`; the local page saves accepted corrections in ignored
`work/review/overrides.json`. Re-running the importer with that override file
includes only those accepted corrections. This makes a later book import
repeatable without ever hand-editing the production JSON blob.

## Grandmaster Preparation: Positional Play

`book-sources/Grandmaster Preparation/Grandmaster Preparation Positional Play - Jacob Aagaard.pdf` (312 physical pages) is a scan with no text
layer or bookmarks, so chapters were located by reading page headings with an
OCR library; master PDF page = printed page + 1. Boards are found with OpenCV and
read by ChessOCR through `tools/book-board-parser/parse_positional_play.py`
(resumable, same 5.2 s pacing as Build Up Your Chess 1).

| # | Chapter | Master PDF pages | Object |
| --- | --- | --- | --- |
| 1 | Introduction (three questions) | 12-23 | `books/positional-play/chapter-1.pdf` |
| 2 | Weaknesses | 24-71 | `.../chapter-2.pdf` |
| 3 | Pieces | 72-119 | `.../chapter-3.pdf` |
| 4 | Prophylaxis | 120-151 | `.../chapter-4.pdf` |
| 5 | Exercises and Solutions (one app chapter) | 152-309 | `.../chapter-5.pdf` |

Only the exercise diagrams carry a turn triangle. In-text and solution
diagrams do not, so every diagram without a detected marker is stored as White to
move, and the board header's "White to move" label is a button that switches the
side (it resets the position). Castling rights are assumed by the backend.

Pipeline: `parse_positional_play.py` -> `split_positional_play.py` (chapter PDFs)
-> `go run ./cmd/uploadbookchapter <pdf> positional-play <n>` per chapter ->
`go run ./cmd/importpositionalplay [--apply]` (dry run by default).

### Positional Play: author solutions and commentary (Solutions chapter only)

`tools/book-board-parser/commentary_parser.py` reads the Solutions pages (master
PDF 178-309) with rapidocr. The scan has no text layer and plain OCR drops the
piece figurines, so the tool matches each figurine glyph to templates in
`figurine_templates.npz`, paints the piece letter over it, then OCRs. Games are
split at the "N. White - Black" headings; the start position is the first
diagram under the heading (already read by ChessOCR). `python-chess` builds a
move tree: a move that is not legal is dropped, never guessed. Main line vs
variation is a heuristic (a line starting a text line is main unless that
position already has a main move). Each node keeps `before`/`after` commentary
and the `!?` marks. `--repair` tries one-piece edits to the OCR start position
when many moves fail (27 games were adjusted this way).

Result (150 games, 5347 moves): 37 games parse completely, 24 more fail at most
10% of moves, and 42 fail over 30%. `importpositionalplay` attaches the tree
(`Item.line`) only when at most `--max-failed-ratio` (default 0.10) of a game's
moves failed: 61 of 150 exercises. The board page shows these through
`BookLineView.tsx` (main line inline, variations indented, comments between the
moves). Known weak spots: ChessOCR misreads annotated diagrams (circles and
arrows read as pieces) and two-column reading order can split a game's score.

### Positional Play: corrections and later additions

- **Page ranges:** Exercises start on master page 152 (intro) with exercises 1-6 on
  page 153; Prophylaxis is 120-151. An earlier cut at page 154 made the Exercises PDF
  open at exercise 7.
- **Diagram order:** the book is two-column, so diagrams are numbered down the left
  column then the right (`parse_positional_play.py` patches the board sorter; the
  shared `book_board_parser` still sorts row by row for Build Up Your Chess). Item N
  of the Exercises chapter is exercise N.
- **Exercise puzzles (local only):** `importpositionalplay --exercise-puzzles` turns
  an exercise into a `puzzle` carrying the author's line when its diagram matches a
  Solutions game (exact placement, else the unique closest within 3 squares): 51 of
  150. The board page hides the line until "Show solution" and says whether the first
  move played is the author's. `--out file.json` writes the book without touching
  Neon; the local server loads it over the database copy when `BOOKS_OVERLAY_PATH`
  points at the folder (in-memory only). Nothing in Neon contains puzzle items.
- **Board page:** "Hide sidebars" (wide screens) hides the chapter list and the PDF
  column; the board grows to fit the window (up to 112 px squares, fitted to the window height like the Puzzles
  page) and is centered. The choice is kept in
  `localStorage` (`book-study-sidebars-hidden`). The chapter list scrolls inside its column.
- **Solutions chapter = one item per exercise:** only the diagram each game starts
  from is imported (150 items, "Exercise N", same numbering as Exercises); diagrams
  inside the analysis are dropped. Games without a parsed line take their side to move
  from the game's first move.
- **Author lines show moves only:** the OCR'd prose commentary is not displayed
  (it was unreliable); `BookLineView` renders moves, variations and `!?` marks. It
  scrolls inside its own box, so stepping through moves never scrolls the page.
- **Exercises and Solutions are one chapter (5):** 150 exercise items; the PDF
  (`chapter-5.pdf`, master pages 152-309) holds both. Each item has `solutionPage` (the
  page where the author's solution starts); the "View solution" button jumps the PDF
  there ("Back to exercise" returns) and, for puzzle items, also shows the author's
  line on the board. The separate Solutions chapter is gone. Item N is exercise N;
  `solutionPage = master page - 151`. The old `chapter-6.pdf` in B2 is unused.
- **All exercises are puzzles:** with `--exercise-puzzles` every exercise item is a
  `puzzle` (the book does not distinguish them). Only the 51 with a clean parsed line
  (at most 10% of moves unparsed, start diagram within 3 squares of the solution
  diagram) also carry `line`, which gives the "author's move" feedback and the line on
  the board; the other 99 just jump the PDF to the solution page.

### Published: merged Positional Play book in Neon

Published 2026-11-08 with `go run ./cmd/importpositionalplay --exercise-puzzles --apply`
(from `backend/`). Neon now has the merged chapter 5 (150 exercises, all puzzles, 51 with
author lines). The merged `chapter-5.pdf` is in B2; the old `chapter-6.pdf` is unused.

## Grandmaster Preparation: Calculation and Thinking Inside the Box

Sources: `book-sources/Grandmaster Preparation/Grandmaster Preparation Calculation - Jacob Aagaard.pdf` and
`book-sources/Grandmaster Preparation/Grandmaster Preparation Thinking Inside the Box - Jacob Aagaard.pdf`.
Book ids are `calculation` (10 chapters) and `thinking-inside-the-box` (14 chapters).
Unnumbered front matter and appendices are left out. Master PDF page = printed
page + 1. Chapter names and page ranges are in `BOOKS` in `parse_aagaard.py`.

Run from the repo root, with `<book>` as one of the two ids:

1. `python tools/book-board-parser/parse_aagaard.py <book>` finds boards and turn
   triangles and reads placements with ChessOCR (resumable). Diagrams are numbered
   down the left column, then the right. A board box that is wider than tall is
   trimmed to a square, because it can swallow the turn triangle.
2. Calculation only: `python tools/book-board-parser/solutions_aagaard.py`
   OCRs the solution pages and builds move trees. `exercises_aagaard.py` picks out
   the exercise diagrams by their circled numbers (388 exercises, matching the
   book's numbering). The check sign is OCR'd as `t` and some move numbers lose a
   dot, which `tidy_text` fixes. These solutions mark side lines with brackets, so
   `build_tree(..., brackets=True)` follows them and, when a move fits more than one
   branch, picks the branch where the following moves fit best. The flag is off by
   default, so other books parse as before.
3. `python tools/book-board-parser/build_aagaard.py <book>` writes
   `tmp/<book>/study.json` and `build-report.txt`.
4. `python tools/book-board-parser/split_aagaard.py <book>`, then
   `go run ./cmd/uploadbookchapter ../tmp/<book>/pdf/chapter-<n>.pdf <book> <n>`
   for each chapter (from `backend/`).
5. `go run ./cmd/importaagaard -book <book>` (dry run; `-apply` writes to Neon,
   `-out` writes the JSON to a file).

Calculation puzzles are the 388 exercises. Thinking Inside the Box has no exercise
sections, so its puzzles are the "Test yourself against the book" positions
(chapters 3-14; the solution page comes from each "see page N" caption) and the six
numbered exercises in chapter 6.

Imported 2026-11-28:

| Book | Positions | Puzzles | Author lines | Skipped | No turn marker (White) |
| --- | --- | --- | --- | --- | --- |
| Calculation | 618 | 388 | 231 | 0 | 14 |
| Thinking Inside the Box | 708 | 85 | 0 | 30 | 567 |

All 388 Calculation puzzles have a solution page. Exercise 1.21 has no detected
solution heading and uses the previous exercise's page. 84 Thinking Inside the Box
puzzles have one; the exception is chapter 10, diagram 1. Of its 30 skipped crops,
28 are photos or drawings. Chapter 11 diagrams 27 and 33 are real positions that
ChessOCR could not read with any crop tried; chapter 4 diagram 14 was read on a
retry with no crop margin (`retryCrop` in its `positions.json`). In 10 Calculation
exercises the turn triangle and the solution's first numbered move disagree
(listed in `build-report.txt`); the triangle is used, and the first numbered move
can simply be one quoted from earlier in the game. The Thinking Inside the Box
chapter PDFs are 10-14 MB each because of the fonts embedded in the scan's text layer.

Do not pass `--repair`: the one-piece edits it makes can remove pieces that are
printed in the diagram. After the first import, 18 piece colors that ChessOCR got
wrong (white queens read as black, black rooks read as white) were corrected in
`positions.json` (`colourFixes`) and both books re-imported. Some wrong colors
remain in Thinking Inside the Box; fix them as they are reported.

Corrected squares, as chapter/diagram square (reapply these after a fresh parse):

- Calculation, black queen to white: 1/4 d6, 1/48 e7, 3/30 h6, 6/28 e7, 7/2 h6, 10/18 h6.
- Thinking Inside the Box, white rook to black: 4/3 a8, 4/46 a8, 4/63 a8, 5/45 g8,
  7/16 c8, 8/2 a4, 10/39 a8, 11/1 g8, 11/5 a2, 12/73 f8.
- Thinking Inside the Box, queens: 10/15 d6 black to white, 3/24 a5 white to black.

## Grandmaster Preparation: Attack & Defence

Source: `book-sources/Grandmaster Preparation/Grandmaster Preparation Attack and Defence - Jacob Aagaard.pdf`, with a text layer.
Book id `attack-and-defence`, 13 chapters, 315 puzzles and 287 lessons. Master PDF page = printed page + 2.
Run from the repo root:

1. `python tools/book-board-parser/parse_attack_defence.py` finds the chapter ranges from the chapter
   title pages and the Name Index, then finds boards and turn triangles and reads placements with
   ChessOCR (resumable; `--detect-only` skips ChessOCR).
2. `python tools/book-board-parser/build_attack_defence.py` writes `tmp/attack-and-defence/study.json`
   and `build-report.txt`. Exercises are the turn-marked boards on pages with at least two of them.
   Solution headings and author lines come from page OCR (`--check-only` only compares exercise counts
   with the headings in the text layer, and needs no OCR).
3. `python tools/book-board-parser/split_attack_defence.py`, then `uploadbookchapter` for chapters 1-13.
4. From `backend/`: `go run ./cmd/importaagaard -book attack-and-defence` (dry run; `-apply` writes to Neon).
5. `book_sections.py` (`--numbers 1-13`), then `uploadbooksections`.

## Grandmaster Preparation: Strategic Play

Source: `book-sources/Grandmaster Preparation/Grandmaster Preparation Strategic Play - Jacob Aagaard.pdf` (306 pages),
with a text layer. Book id `strategic-play`, 5 chapters, 898 diagrams: 123 puzzles (28, 26, 23, 28 and 18) and 775
lessons. Master PDF page = printed page + 1. It reuses the Attack & Defence tools with its own PDF and chapter
ranges. Run from the repo root:

1. `python tools/book-board-parser/parse_strategic_play.py` (about 80 minutes of ChessOCR, resumable;
   `--detect-only` skips ChessOCR). Chapter ranges are fixed in the file and checked against the chapter title pages.
2. `python tools/book-board-parser/build_strategic_play.py` (`--check-only` compares exercise counts with the
   solution headings in the text layer). `SOLUTION_MASTER_PAGES` fixes the solution pages of exercises 1.9 and
   4.10, whose headings share a text row with the other column.
3. `python tools/book-board-parser/split_strategic_play.py`, then `uploadbookchapter` for chapters 1-5.
4. From `backend/`: `go run ./cmd/importaagaard -book strategic-play` (dry run; `-apply` writes to Neon).
5. `book_sections.py` (`--numbers 1-5`), then `uploadbooksections`.

No author lines are attached: the figurine templates do not read this book's bishop, so no solution line parsed
cleanly. For the same reason `build-report.txt` lists many "marker says w, solution text starts with b" warnings.
The side to move is the printed triangle.

Checks on 2026-12-01: all 898 boards were read and every stored position is legal in python-chess. On 117 of the
123 exercise boards a numbered move in the solution text lands on a square the stored side can move to. The other
six (1.7, 1.15, 2.6, 3.14, 3.15, 5.15) are not confirmed by that check. These checks do not prove every square.
763 diagrams have no turn marker and default to White. No board was edited.

## Grandmaster Preparation: Endgame Play

Source: `book-sources/Grandmaster Preparation/Grandmaster Preparation Endgame Play - Jacob Aagaard.pdf` (380 pages),
with a text layer. Book id `endgame-play`, 12 chapters, 703 diagrams: 430 puzzles and 273 lessons, 250 puzzles with
an author line. Master PDF page = printed page + 2. Same tools as Strategic Play:
`parse_endgame_play.py`, `build_endgame_play.py`, `split_endgame_play.py`, `importaagaard -book endgame-play`,
`book_sections.py` (`--numbers 1-12`).

Fixed values in `build_endgame_play.py`:

- `LESSON_PAGES`: pages 26, 42 and 84 have two turn-marked boards in a chapter introduction; they are lessons.
- `TITLE_HEADING`: besides "White - Black" headings, solutions are headed by one name and a year
  ("4. Aagaard, 2007") or by the bare number ("54.", a follow-up question on the same game).
- `SOLUTION_MASTER_PAGES`: exercise 5.46 is on page 147 (`build-report.txt` still lists it as missing).

Checks on 2026-12-01: all 703 boards were read (four after a retry) and every position is legal in python-chess.
On 429 of the 430 exercise boards a numbered move in the solution text lands on a square the stored side can move
to; 11.7 is not confirmed. 212 diagrams have no turn marker and default to White. No board was edited.

## Naroditsky: Mastering Positional Chess and Mastering Complex Endgames

Sources: `book-sources/Naroditsky/Mastering <Positional Chess|Complex Endgames> - Daniel Naroditsky.pdf`.
Book ids `mastering-positional-chess` (6 chapters, 71 lessons, 16 puzzles) and `mastering-complex-endgames`
(6 chapters, 134 lessons, 24 puzzles). Neither has author lines. Run from the repo root, once per book id:

1. `python tools/book-board-parser/parse_naroditsky.py <id>` (`--detect-only` skips ChessOCR). A diagram is an item
   if it has a side square to its left (hollow White, filled Black): the first diagram of a game, or an exercise.
   `UNMARKED_GAME_STARTS` lists games that start from move 1, whose first diagram has no square; their side was read
   from the printed move next to the diagram. Positional Chess diagrams of that kind were found by locating the
   player-name headers, Complex Endgames ones from the gaps in the game numbering.
2. `python tools/book-board-parser/build_naroditsky.py <id>` writes `study.json` and the chapter PDFs. A chapter PDF is
   its own pages plus the solution pages its exercises use. Exercise pages, labels and solution pages are fixed
   tables in the file.
3. From `backend/`: `uploadbookchapter` for chapters 1-6, then `go run ./cmd/importaagaard -book <id>` (the importer
   is shared with the Aagaard books; the author comes from its table).
4. `book_sections.py` (`--numbers 1-6`), then `uploadbooksections`. For Complex Endgames the tool names the last
   section "After chapter 5", because the solution pages are also in chapters 2-5. Before uploading, set its title to
   "End matter" and `afterChapter` to 6 in `sections.json`.

**Diagrams printed from Black's side.** The boards have no coordinates. Complex Endgames exercises 3.5 and 3.6 are
printed upside down on the exercise page and the right way up beside their solutions
(`PRINTED_FROM_BLACK_SIDE` rotates them). The rotated boards match the solution diagrams and the first three
solution moves are legal. A flipped diagram still parses as a legal position, so check for this in any book without
coordinates.

Fixed value: `CORRECTIONS` removes a rook ChessOCR invented on c7 on Positional Chess page 177.

Checks on 2026-12-01: all stored positions are legal in python-chess. The reprinted solution diagrams were read as
a second reading: all 24 Complex Endgames exercises match (two after rotation), and 13 of 16 Positional Chess
exercises match exactly. The other three (4.1, 4.3, 5.2) differ by one square, where the exercise crop shows the
first reading is right. On the diagrams whose side was read from a move, the moved piece is on the square the move
names (29 Positional Chess, 4 Complex Endgames). Lesson boards have no second reading. A pawn and king direction
scan found no other lesson that looks upside down, but it cannot prove it.

## Build Up Your Chess 1: exercises in chapters 3-24

`importparsedboards` imports every diagram of chapters 3-24 as a lesson. Each of
these chapters ends with two pages of six exercises, followed by the solutions.
After running that importer, mark the exercises again:

1. From the repo root: `python tools/book-board-parser/yusupov_exercises.py`
   finds the two six-diagram pages, numbers the exercises down the left column and
   then the right (the parser numbers diagrams row by row), checks each number
   against the label printed above the board where OCR can read it, and finds the
   page of each solution heading. It writes `tmp/yusupov/exercises.json`.
2. From `backend/`: `go run ./cmd/markyusupovexercises` (dry run; `-apply` writes
   to Neon, `-out` writes the JSON, `-dump` saves the stored book).

The tool turns those 264 items into puzzles, sets the prompt and `solutionPage`,
and puts them last in each chapter in exercise order. Item ids and positions do
not change, so progress is kept. The puzzles carry no solution moves.

Applied 2026-11-28: 164 printed labels were read and all matched; 100 were not
readable. Exercise 22-12 has no detected solution heading and uses the page of
exercise 22-11. Chapters 1 and 2 already ended with 12 puzzles each.

## 100 Endgames You Must Know Workbook

Source: `book-sources/Endgames/The 100 Endgames You Must Know Workbook - Jesus de la Villa.pdf`.
Book id `100-endgames-workbook`: 13 chapters, 300 exercises, all puzzles. Run from the repo root:

1. `python tools/book-board-parser/parse_endgame_workbook.py <pdf>` finds the 300 exercise
   boards (those with a side-to-move square; hollow is White, filled is Black), reads each
   solution page number from the text layer and reads the boards with ChessOCR.
   `--detect-only` skips ChessOCR. `--recognize-solutions` reads the boards reprinted in the
   solutions chapter as a second reading.
2. `python tools/book-board-parser/split_endgame_workbook.py <pdf>` writes `study.json` and
   `pdf/chapter-<n>.pdf` (the chapter's pages followed by its solution pages, so
   "View solution" jumps inside one file).
3. From `backend/`: `go run ./cmd/uploadbookchapter ../tmp/endgame-workbook/pdf/chapter-<n>.pdf 100-endgames-workbook <n>`
   for each chapter, then `go run ./cmd/importendgameworkbook` (dry run; `-apply` writes to Neon).

Both readings matched on the pieces for all 300 positions. Exercise 91 is misprinted as Black
to move; its question and solution show White, which `SIDE_MISPRINTS` records.

## 100 Endgame Patterns: the Exercises chapter

Chapter 16, "Exercises" (100 puzzles with "View solution"), replaces the earlier drill chapter.

1. `python tools/book-board-parser/parse_endgame100_exercises.py <pdf>` writes
   `tmp/eg100-ex/study.json` and `pdf/chapter-16.pdf` (master pages 775-959).
   `--recognize-solutions` is the second reading.
2. From `backend/`: upload `chapter-16.pdf` with `uploadbookchapter` (book
   `100-endgame-patterns`, chapter 16), then `go run ./cmd/importendgame100` (dry run;
   `-apply` writes). The dry run lists how the new book differs from the stored one.

Both readings matched on the pieces for all 100 positions, and the author's first move is legal
in 99; Exercise 98 had no comparable move. Its exercise page marks White to move but the
solution starts with 35...Kf5, so Black is used.

Check each upload's exit code. Piping its output hides a failure.

## Chess Imbalances (Flores Rios)

Source: `book-sources/Mauricio Flores Rios/Chess Imbalances A Grandmaster Guide - Mauricio Flores Rios.pdf`, a digital PDF
(881 pages): diagrams are embedded 360x360 images and moves are in the text layer. Book id
`chess-imbalances`, 11 chapters, 86 lessons and 30 exercises. Run from the repo root:

1. `python tools/book-board-parser/parse_chess_imbalances.py <pdf>` selects the first diagram of
   each annotated game, the first diagram of each "... - Example N" section, the diagrams a chapter
   shows before its first game, and the 30 exercises. It reads them with ChessOCR, replays the
   printed opening moves against the diagram, and takes the side to move from the replay or from the
   first legal move printed after the diagram. `--retry-errors` retries failed reads.
2. `python tools/book-board-parser/split_chess_imbalances.py <pdf>` writes the chapter PDFs and
   `study.json`. The ebook prints each solution under its question, so `chapter-11.pdf` starts with 30
   generated question-only pages, followed by the original pages that "View solution" opens.
3. From `backend/`: upload each chapter with `uploadbookchapter`, then
   `go run ./cmd/importchessimbalances` (dry run; `-apply` writes to Neon).

All 39 games that print their moves from move 1 replayed to the parsed diagram. A one-off
pixel match learned from those boards agreed with ChessOCR on all 7,424 squares of the 116 boards.
Four lessons have no printed move (chapter 1, diagrams 1, 2, 3 and 10) and default to White;
exercise 22 asks about the position after 26.f6, so White is to move.

An item with `bookStart: true` opens on its own position even in a book that normally opens on the
standard start position.

## View PDF and non-chapter sections

View PDF never serves a whole book: one chapter or one section per request. Every book therefore
needs its chapter PDFs plus a section PDF for everything else (front matter, appendices, index).
This is required for every new book. Do not pick page ranges by hand. From the repo root:

1. `python tools/book-board-parser/book_sections.py <book-id> <source.pdf> --chapters tmp/<book>/pdf/chapter-{n}.pdf --numbers 1-N`
   matches page images between the source and the chapter PDFs and writes the leftover pages to
   `tmp/book-sections/<book-id>/`. It fails if any source page would be unreachable.
2. From `backend/`: `go run ./cmd/uploadbooksections ../tmp/book-sections/<book-id> <book-id>`.

`book_sections.py` then backs the source PDF up to the private book-source repository
(`backup_book_sources.py`: copy, README and checksums, commit, push, compare). It refuses to push
if that repository can be read without signing in. A book is not finished if it prints
`BACKUP FAILED`. Run `python tools/book-board-parser/backup_book_sources.py` to back up every book in
`book-sources/`.

Source books are kept in `book-sources/<Category>/`, with folders named like the categories in the
Book Study picker (`BookPicker.tsx`). The backup keeps the same layout and refuses a file that is not
in a category folder.

Run both again whenever a book's chapter PDFs change. A chapter with no positions is left out of the
book and not uploaded, so its pages become a section.

## PDF caching

Chapter and section PDFs are saved in the browser (Cache Storage, `pdf-files-v1`). The server
tags each response with the B2 file id (`ETag`, `Cache-Control: private, no-cache`). On every open
the app sends `If-None-Match`; the server asks B2 with a HEAD request and answers 304 without
downloading the file when it is unchanged. Re-uploading a PDF under the same name changes the tag,
so the new file is fetched on the next open. A saved copy lasts at most 24 hours from its download
(a 304 does not extend it). After that it is not used, even offline, and is deleted the next time
the app loads, opens a PDF or shows the saved size. Settings shows the saved size and can clear it.

## How to Study Chess on Your Own (Kuljasevic)

Source: `book-sources/How to Study Chess on Your Own/How To Study Chess On Your Own - Davorin Kuljasevic.pdf`, a digital PDF (542
pages) with 360x360 diagram images and a text layer. Book id `study-chess-on-your-own`, chapters 1-8,
81 lessons and 90 puzzles. Chapter 9 has no diagrams, so it is not a chapter in the app; View PDF
serves it as a section. Run from the repo root:

1. `python tools/book-board-parser/parse_study_chess.py <pdf>` (`--detect-only` skips ChessOCR) selects:
   - puzzles: the 56 chapter "Preview" questions and 34 exercises (including the Tactics Test, the
     positional mini test, and exercises 5.1 and 5.2, which sit under "Example 5.x" headings);
   - lessons: the first diagram of each of the 71 games and 10 "Example N.M" sections, skipping
     diagrams captioned "analysis diagram".
   The k-th "(back to the PREVIEW)" marker of a chapter is the answer to its k-th Preview question.
   Side to move comes from the diagram caption, else the replayed opening, else the next printed move.
2. `python tools/book-board-parser/split_study_chess.py <pdf>` writes the chapter PDFs and
   `study.json`. Exercises print their solution under the question, so a chapter with exercises ends
   with question-only pages; "View solution" opens the original page.
3. From `backend/`: upload chapters 1-8 with `uploadbookchapter`, then
   `go run ./cmd/importstudychess` (dry run; `-apply` writes to Neon).
4. Build and upload the other sections (see "View PDF and non-chapter sections", `--numbers 1-8`).

Checks on 2026-11-30: all 171 boards were read. The opening replay matched 37 of 39 games. The two
that did not (chapter 2 game 19, chapter 5 game 37) print long side lines that the replay follows, and
the next printed move is legal on the parsed board. Of 10,944 squares, 10,574 had a near-identical
square on another board; the only disagreements were two squares whose printed diagrams really differ.
The other 370 had nothing to compare with. No board was edited by hand.

Least certain, to fix if noticed while studying: chapter 4 Example 4.2 has no caption or following
move and is White to move by default; chapter 2 examples 2.1 and 2.3-2.5, chapter 5 Preview 3 and
chapter 7 Example 7.3 take the side from the caption with no printed move to confirm it. Prompts for
questions longer than 220 characters say to read the question in the book page.

## How to Study Chess on Your Own: the three workbooks

Sources: `book-sources/How to Study Chess on Your Own/How To Study Chess On Your Own Workbook <1|2|3> - Davorin Kuljasevic.pdf`.
Book ids `study-chess-workbook-<volume>`. The app titles give the rating range, not the volume
number: Volume 1 is 1800-2100 Elo, Volume 2 is 1500-1800, Volume 3 is 2100-2400. Every item is a
puzzle (exercise, then **View solution**).

| Volume | Chapters | Exercises | Source pages |
| --- | --- | --- | --- |
| 1 | 3-5 | 120 | 562 |
| 2 | 2-5 | 140 | 345 |
| 3 | 2-5 | 160 | 453 |

Chapters without board exercises (including Volume 1's text-only Visualization Bootcamp) are View
PDF sections. Run from the repo root, once per volume:

1. `python tools/book-board-parser/parse_study_workbook.py <volume> <pdf>` (`--detect-only` skips
   ChessOCR, `--retry-errors` retries failed reads). Each exercise is the last diagram before a
   solution marker: "Show/Hide Solution" after an "Exercise N" heading (Volume 1, first marker only;
   the book prints heading 31 of chapter 5 without the word "Exercise") or after a "type - Exercise
   N" heading (Volume 2); "SOLUTION" in Volume 3, whose exercise numbers come after the marker.
   Volume 2 boards have no coordinates, so the crop follows the board border.
2. `python tools/book-board-parser/split_study_workbook.py <volume> <pdf>`: each chapter PDF is the
   original pages followed by one question-only page per exercise.
3. From `backend/`: upload each chapter with `uploadbookchapter`, then
   `go run ./cmd/importstudyworkbook -volume <volume>` (dry run; `-apply` writes to Neon).
4. Sections and backup with `book_sections.py` (`--numbers 3-5` for Volume 1, `2-5` otherwise), then
   `uploadbooksections`.

Checks on 2026-11-30: all 420 boards were read (one after a retry), and on every board a move printed
in the question or solution is legal with the stored side to move. Same-square comparison: Volumes 2
and 3 had no disagreement; Volume 1 flagged only the white king on g8 in chapter 5, exercise 19,
which is what the diagram prints. No board was edited. These checks do not prove every square: about
1-5% of squares had no near-identical square to compare with. Questions over 220 characters show
"see the question in the book page" as the prompt.

Backblaze uploads failed several times with timeouts or dropped connections; each worked on retry.

## Turbo-Charge Your Tactics 1 and 2 (puzzle books)

Sources: `book-sources/Puzzle books/Turbo-Charge Your Tactics <1|2> <subtitle> - Mykhaylo Oleksiyenko & Vladimir Grabinsky.pdf`,
scans with an OCR text layer. Book ids `turbo-charge-tactics-1` (270 exercises, 8 chapters) and
`turbo-charge-tactics-2` (197 exercises, 7 chapters). Every item is a puzzle. An app chapter is one
exercise chapter plus its solutions chapter, as original pages. Run from the repo root, once per
volume:

1. `python tools/book-board-parser/parse_turbo.py <volume> <pdf>` (`--detect-only`,
   `--retry-errors`, `--recheck` as in the other parsers). Chapter ranges come from the title pages;
   the diagram count of each chapter must equal its printed range. Detections that match no solution
   diagram are dropped (two non-boards in Volume 2). Side to move comes from the printed triangle.
   Each solution page is found by matching the exercise diagram against the solution diagrams.
2. `python tools/book-board-parser/split_turbo.py <volume> <pdf>`.
3. From `backend/`: `uploadbookchapter` for each chapter, then
   `go run ./cmd/importturbo -volume <volume>` (dry run; `-apply` writes to Neon).
4. `book_sections.py` (`--numbers 1-8` or `1-7`), then `uploadbooksections`.

Fixed values in the parser:

- Volume 1 exercises 20-22 have no triangle on the scan; their side is from the first printed move
  of the solution (20 White, 21 and 22 Black).
- ChessOCR read the White queen on b6 in Volume 2 exercise 84 as black. `CORRECTIONS` fixes it.

Checks on 2026-11-30: all 467 boards were read (12 after a retry for network timeouts) and are legal
positions. The solution's first move, matched against the noisy text layer, was legal on 221 of 270
and 172 of 197 boards; the rest are not confirmed by this check. Square comparison across all 29,888
squares of both books, which caught 599 of 600 planted wrong labels in its five-neighbour form,
found the exercise 84 error. A stricter nearest-label pass then flagged four squares: that one and
three White queens that were correct on the page. These checks cannot prove every square.
