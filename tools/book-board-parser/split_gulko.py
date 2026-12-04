#!/usr/bin/env python3
"""Split Gulko and Sneed's Lessons with a Grandmaster 1, 2 and 3 into one chapter PDF per game (books 1 and 2) or per
theme chapter (book 3).

    python tools/book-board-parser/split_gulko.py <1|2|3> <source.pdf> tmp/gulko-<n>

Chapter starts are the page numbers printed in each book's contents (read from the contents page of the source). Every
chapter starts at the top of a page, so a chapter runs to the page before the next start. The last chapter ends on the
page before the next front/back item (Index of Openings, or Conclusion in book 2). PDF page = printed page + offset.
Writes structure.json with each chapter's title and 1-based source page range.
"""

import json
import sys
from pathlib import Path

import pypdfium2 as pdfium

BOOKS = {
    1: {
        "offset": 2,
        "end": 295,
        "chapters": [
            ("B.Gulko - T.Radjabov, Malmö 2001", 13),
            ("W.Browne - B.Gulko, US Championship, Los Angeles 1991", 25),
            ("A.Miles - B.Gulko, Philadelphia World Open 1987", 36),
            ("M.Taimanov - B.Gulko, USSR Championship, Moscow 1976", 48),
            ("B.Gulko - R.Ponomariov, Pamplona 1996/97", 63),
            ("P.Wolff - B.Gulko, US Championship, Durango 1992", 74),
            ("B.Gulko - G.Kasparov, USSR Championship, Frunze 1981", 85),
            ("B.Gulko - A.Shabalov, Bern 1992", 92),
            ("B.Gulko - J.Hector, Copenhagen 2000", 100),
            ("A.Suetin - B.Gulko, Moscow 1972", 106),
            ("B.Gulko - O.Panno, Viña del Mar 1988", 116),
            ("B.Gulko - Y.Seirawan, US Championship, Salt Lake City 1999", 128),
            ("B.Gulko - R.Hübner, Biel 1987", 145),
            ("B.Gulko - A.Beliavsky, Groningen 1993", 159),
            ("A.Yusupov - B.Gulko, Hastings 1989/90", 169),
            ("V.Korchnoi - B.Gulko, Amsterdam 1989", 179),
            ("A.Shabalov - B.Gulko, Manila Olympiad 1992", 191),
            ("B.Gulko - V.Kupreichik, USSR Championship, Riga 1985", 200),
            ("V.Hort - B.Gulko, Niksic 1978", 212),
            ("B.Gulko - V.Smyslov, USSR Championship, Leningrad 1977", 224),
            ("B.Gulko - M.Adams, Groningen 1990", 236),
            ("B.Gulko - A.Karpov, Dos Hermanas 1994", 248),
            ("B.Gulko - B.Gelfand, Amsterdam 1988", 262),
            ("B.Gulko - B.Larsen, Hastings 1988/89", 274),
            ("B.Gulko - G.Kasparov, Linares 1990", 285),
        ],
    },
    2: {
        "offset": 1,
        "end": 296,
        "chapters": [
            ("B.Gulko - L.Grigorian, Batumi 1969", 11),
            ("B.Gulko - A.Kochyev, Lvov 1978", 24),
            ("E.Sveshnikov - B.Gulko, Volgodonsk 1981", 31),
            ("B.Gulko - N.De Firmian, US Championship, Long Beach 1989", 38),
            ("B.Gulko - P.Poutiainen, Yerevan 1976", 45),
            ("B.Gulko - O.Renet, Marseilles 1986", 54),
            ("B.Gulko - Y.Seirawan, US Championship, Long Beach 1989", 59),
            ("V.Mamoshin - B.Gulko, Odessa 1972", 68),
            ("B.Gulko - M.Chiburdanidze, Frunze 1985", 80),
            ("B.Gulko - B.Ivkov, Polanica Zdroj 1977", 90),
            ("B.Gulko - A.Panchenko, Kishinev 1975", 102),
            ("S.Gorelov - B.Gulko, Minsk 1985", 110),
            ("B.Chesney - B.Gulko, Somerset, USA 1986", 116),
            ("B.Gulko - V.Salov, Reykjavik 1991", 127),
            ("B.Gulko - S.Lputian, Sochi 1985", 136),
            ("B.Gulko - D.Bronstein, Kiev 1969", 144),
            ("Wl.Schmidt - B.Gulko, Yerevan 1976", 155),
            ("B.Gulko - P.Van der Sterren, Amsterdam 1988", 163),
            ("N.Rashkovsky - B.Gulko, Volgodonsk 1981", 171),
            ("B.Gulko - A.Chernin, USSR Championship, Riga 1985", 183),
            ("B.Gulko - R.Scherbakov, Helsinki 1992", 192),
            ("B.Gulko - M.Rivas Pastor, Dos Hermanas 1994", 201),
            ("V.Doroshkievich - B.Gulko, USSR Championship, Yerevan 1975", 211),
            ("B.Gulko - L.Alburt, USSR Championship, Yerevan 1975", 221),
            ("B.Gulko - P.Popovic, Paris 1986", 230),
            ("B.Gulko - L.Portisch, Niksic 1978", 238),
            ("B.Gulko - E.Geller, USSR Championship, Yerevan 1975", 248),
            ("D.Bronstein - B.Gulko, Moscow Championship 1968", 259),
            ("A.Shirov - B.Gulko, Groningen 1993", 272),
            ("R.Vaganian - B.Gulko, Baku 1977", 284),
        ],
    },
    3: {
        "offset": 1,
        "end": 270,
        "chapters": [
            ("The Advantage of Two Bishops", 7),
            ("The Theory of Weak Squares", 30),
            ("The Struggle for the Initiative", 54),
            ("Problems Around Counterplay", 96),
            ("Struggle in the Center", 133),
            ("Mysterious Passed Pawn on the d-file", 167),
            ("Piece Coordination", 176),
            ("Psychology in Chess", 182),
            ("Struggle with Major Pieces", 189),
            ("Some Strategic Ideas in the Sicilian Defense", 197),
            ("Some Strategic Ideas in the Catalan", 244),
        ],
    },
}


def main() -> None:
    number, source, out = int(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    cfg = BOOKS[number]
    (out / "pdf").mkdir(parents=True, exist_ok=True)
    document = pdfium.PdfDocument(str(source))
    starts = [p for _, p in cfg["chapters"]]
    chapters = []
    for n, (title, printed) in enumerate(cfg["chapters"], 1):
        last_printed = (starts[n] - 1) if n < len(starts) else cfg["end"]
        first, last = printed + cfg["offset"], last_printed + cfg["offset"]
        part = pdfium.PdfDocument.new()
        part.import_pages(document, list(range(first - 1, last)))
        part.save(out / "pdf" / f"chapter-{n}.pdf")
        chapters.append({"number": n, "title": title, "firstPage": first, "lastPage": last})
        print(f"chapter {n:2d} pages {first}-{last} ({last - first + 1}) {title}")
    (out / "structure.json").write_text(json.dumps({"chapters": chapters}, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
