import cv2
import numpy as np


def side_below(image, bbox):
    """Read the bold W or B printed centred under a diagram: the glyph is wider than tall for W and narrower for B."""
    x0, y0, x1, y1 = bbox
    cx = (x0 + x1) // 2
    strip = image[y1 + 8:y1 + 80, max(0, cx - 45):cx + 45]
    if strip.size == 0:
        return None
    gray = cv2.cvtColor(strip, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, 140, 255, cv2.THRESH_BINARY_INV)
    count, _, stats, centroids = cv2.connectedComponentsWithStats(binary)
    best = None
    for i in range(1, count):
        x, y, w, h, area = stats[i]
        if 15 <= h <= 60 and 10 <= w <= 80 and abs(centroids[i][0] - 45) < 25:
            if best is None or area > best[4]:
                best = (x, y, w, h, area)
    if best is None:
        return None
    return "w" if best[2] / best[3] > 1.2 else "b"
