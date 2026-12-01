#!/usr/bin/env python3
from __future__ import annotations

import parse_strategic_play as strategic
import split_attack_defence as split

split.PDF = strategic.base.PDF
split.ROOT = strategic.base.ROOT
split.find_chapters = strategic.find_chapters


if __name__ == "__main__":
    split.main()
