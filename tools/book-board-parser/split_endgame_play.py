#!/usr/bin/env python3
from __future__ import annotations

import parse_endgame_play as endgame
import split_attack_defence as split

split.PDF = endgame.base.PDF
split.ROOT = endgame.base.ROOT
split.find_chapters = endgame.find_chapters


if __name__ == "__main__":
    split.main()
