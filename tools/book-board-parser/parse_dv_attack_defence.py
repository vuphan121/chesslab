#!/usr/bin/env python3
"""Detect and read every diagram of Dvoretsky and Yusupov's Attack and Defence (scanned, two book pages per PDF page).

    python tools/book-board-parser/parse_dv_attack_defence.py <pdf> [--detect-only]

Writes tmp/dvaa/boards.json: one record per board with its spread (master PDF page), box, crop and the ChessOCR
placement (checkpointed, 5.2 s apart). Spread S holds book pages 2S-4 and 2S-3. Labels, side to move and exercise
numbers are added later by assemble_dv_attack_defence.py from the page OCR (ocr_pages.py).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np
import pypdfium2 as pdfium

import book_board_parser as parser

FIRST_SPREAD, LAST_SPREAD = 7, 142
DPI = 200


def main() -> None:
    cli = argparse.ArgumentParser()
    cli.add_argument("pdf")
    cli.add_argument("--out", default="tmp/dvaa")
    cli.add_argument("--detect-only", action="store_true")
    cli.add_argument("--retry-errors", action="store_true")
    args = cli.parse_args()
    out = Path(args.out)
    (out / "crops").mkdir(parents=True, exist_ok=True)
    document = pdfium.PdfDocument(args.pdf)
    records = []
    for spread in range(FIRST_SPREAD, LAST_SPREAD + 1):
        image = cv2.cvtColor(np.array(document[spread - 1].render(scale=DPI / 72).to_pil().convert("RGB")), cv2.COLOR_RGB2BGR)
        for index, board in enumerate(parser.detect_boards(image, 175), 1):
            margin = round(min(board.width, board.height) * 0.035)
            crop = image[max(0, board.y - margin):board.y1 + margin, max(0, board.x - margin):board.x1 + margin]
            path = out / "crops" / f"s{spread:03d}-{index:02d}.png"
            cv2.imwrite(str(path), crop)
            records.append({
                "id": f"s{spread:03d}-{index:02d}", "masterPDFPage": spread, "spreadWidth": image.shape[1],
                "bbox": [board.x, board.y, board.x1, board.y1], "cropPath": str(path),
            })
    parser.write_json(out / "candidates.json", records)
    print(f"{len(records)} boards detected", flush=True)
    if args.detect_only:
        return
    ns = argparse.Namespace(endpoint=parser.DEFAULT_ENDPOINT, delay_seconds=5.2, retry_errors=args.retry_errors)
    parser.recognize_records(records, ns, out / "recognition-checkpoint.json")
    parser.write_json(out / "boards.json", records)
    print(f"{sum('piecePlacement' in r for r in records)} of {len(records)} recognized", flush=True)


if __name__ == "__main__":
    main()
