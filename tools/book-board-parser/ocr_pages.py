#!/usr/bin/env python3
"""RapidOCR every page of a scanned PDF into a JSON cache (resumable).

    python tools/book-board-parser/ocr_pages.py <pdf> <out.json> [scale]
"""
import json
import os
import sys

import numpy as np
import pypdfium2 as pdfium
from rapidocr_onnxruntime import RapidOCR

doc = pdfium.PdfDocument(sys.argv[1])
out = sys.argv[2]
scale = float(sys.argv[3]) if len(sys.argv) > 3 else 1.5
os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
engine = RapidOCR()
res = json.load(open(out)) if os.path.exists(out) else {}
for i in range(len(doc)):
    if str(i + 1) in res:
        continue
    img = np.array(doc[i].render(scale=scale).to_pil().convert("RGB"))[:, :, ::-1]
    r, _ = engine(img)
    res[str(i + 1)] = [[[int(c) for c in x[0][0]] + [int(c) for c in x[0][2]], x[1]] for x in (r or [])]
    if i % 10 == 0:
        json.dump(res, open(out, "w"))
        print(i, flush=True)
json.dump(res, open(out, "w"))
print("done")
