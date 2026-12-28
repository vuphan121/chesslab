# Book Board Parser

Offline admin tool for extracting chess diagrams from a bounded PDF chapter.
It writes page metadata, diagram numbers, piece placements, and a best-effort
side-to-move classification. It is not imported by the backend or frontend.

The parser sends only tight board crops to ChessOCR, waits at least 5 seconds
between requests, and checkpoints every response. Re-run the same command to
resume without re-calling already completed positions.

## Install

```powershell
python -m pip install -r tools/book-board-parser/requirements.txt
```

## Run

Use the ranges in `docs/study-from-book/data-format.md`:

```powershell
python tools/book-board-parser/book_board_parser.py 'book-sources/Yusupov series/Build Up Your Chess 1 The Fundamentals - Artur Yusupov.pdf' `
  --chapter 2 --first-master-page 16 --last-master-page 27 `
  --output tmp/book-board-parser/chapter-2 --recognize `
  --validate-api http://localhost:8080
```

The output's `positions.json` has one record per detected board:

- `diagram` / `diagramNumber` in visual top-to-bottom chapter order. This book
  numbers diagrams consecutively, while its decorative caption font stops
  exposing some digits to PDF text extraction after the early pages. Any
  readable caption is retained as `embeddedDiagramCaption` for review;
- `sideToMove`, confidence, and detection reason from the triangle above the
  board (unknown is preserved rather than guessed);
- `piecePlacement` from ChessOCR after structural validation;
- `bookPage`, `masterPDFPage`, and `chapterPDFPage` for durable source links.

`--validate-api` compares parsed placements and detected turns with a current
book record in Neon, using credentials from `backend/.env`. It reports only
counts, including detected boards that do not yet have a book record; it never
writes to the database.

## Tests

```powershell
python -m unittest tools/book-board-parser/test_book_board_parser.py
```

## Parse the remaining chapters

`parse_remaining.py` processes Chapters 3-24 sequentially using the canonical
page ranges. It uses the same checkpointing and 5.2-second minimum request
interval, and generates `docs/study-from-book/board-parser-errors.md` for only
the diagrams the tool could not recognize or whose turn marker was unknown.
It never corrects those diagrams or writes to Neon.

```powershell
python tools/book-board-parser/parse_remaining.py 'book-sources/Yusupov series/Build Up Your Chess 1 The Fundamentals - Artur Yusupov.pdf'
```

## Import valid boards and review exceptions

Build a local review queue for diagrams the parser could not fully read, then
start its local-only review page:

```powershell
python tools/book-board-parser/review_failures.py
python tools/book-board-parser/review_server.py
```

Open `http://127.0.0.1:8787`. Each card shows the tight original board crop,
the surrounding turn-marker context, its read-only parsed FEN, a White/Black
picker, and an editable full-FEN field. Check **Accept this correction**, set
the missing piece placement and/or side, then save. This creates an ignored
`work/review/overrides.json`; nothing is sent to the app yet.

The Go importer turns every complete parser record into a free-play Lesson
(`"Explore the position on the board."`) and keeps incomplete diagrams out of
production until an accepted review override is available. It merges Chapters
3-24 into the existing Neon book without changing the hand-authored Chapters
1-2. Preview first, then use `--apply` deliberately:

```powershell
cd backend
go run ./cmd/importparsedboards
go run ./cmd/importparsedboards --apply
```

## Aagaard: Calculation and Thinking Inside the Box

`parse_aagaard.py`, `solutions_aagaard.py`, `build_aagaard.py` and `split_aagaard.py`
cover these two books. Commands and results are in
[../../docs/study-from-book/data-format.md](../../docs/study-from-book/data-format.md).

## OCR model to try later

[tuliovianna/chess-book-ocr](https://huggingface.co/tuliovianna/chess-book-ocr) (Apache 2.0, not tried yet; details from its model card, read 2026-12-28).

- Reads printed English chess notation, including piece figurines and evaluation signs, and 8x8 diagrams into FEN. No handwriting.
- ONNX, run locally with `pip install onnxruntime numpy pillow`. It takes cut-out text lines and board squares, so finding them on the page is up to our code (the separate `chess-pdf-pgn` project does the whole pipeline).
- Claimed: 99.81-99.99% of characters correct on four line sets; 98.2% of 4,452 diagrams gave a plausible position (no hand-checked truth).
- Stated limits: English only, unreliable spacing next to figurines, unusual fonts, black-filled squares, photographed diagrams.
