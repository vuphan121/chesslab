package main

import (
	"bufio"
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"os"
	"path/filepath"
	"strings"
	"time"

	"github.com/chesslab/backend/internal/book"
	"github.com/chesslab/backend/internal/db"
)

var chapterNames = []string{
	"The Isolani", "Hanging Pawns", "Caro-Kann Formation", "Slav Formation", "The Carlsbad Formation",
	"Stonewall", "Gruenfeld Centre", "Najdorf Type I", "Najdorf Type II", "The Hedgehog", "The Maroczy",
	"Asymmetric Benoni", "Symmetric Benoni", "KID Type I", "KID Type II", "KID Type III", "Open KID",
	"KID Complex", "French Type I", "French Type II", "French Type III", "Various Structures", "Exercises", "Solutions",
}

type parsedPosition struct {
	DiagramNumber  int    `json:"diagramNumber"`
	PiecePlacement string `json:"piecePlacement"`
	SideToMove     string `json:"sideToMove"`
	SourcePage     int    `json:"chapterPDFPage"`
	BookPage       int    `json:"bookPage"`
	MasterPDFPage  int    `json:"masterPDFPage"`
}

type commentaryGame struct {
	Chapter       int    `json:"chapter"`
	Players       string `json:"players"`
	Venue         string `json:"venue"`
	DiagramNumber int    `json:"diagramNumber"`
	StartFEN      string `json:"startFen"`
	Stats         struct {
		Moves  int `json:"moves"`
		Failed int `json:"failed"`
	} `json:"stats"`
	Line json.RawMessage `json:"line"`
}

func loadDotEnv(path string) {
	f, err := os.Open(path)
	if err != nil {
		return
	}
	defer f.Close()
	scanner := bufio.NewScanner(f)
	for scanner.Scan() {
		line := strings.TrimSpace(scanner.Text())
		if line == "" || strings.HasPrefix(line, "#") {
			continue
		}
		key, value, ok := strings.Cut(line, "=")
		if ok {
			if _, exists := os.LookupEnv(strings.TrimSpace(key)); !exists {
				_ = os.Setenv(strings.TrimSpace(key), strings.TrimSpace(value))
			}
		}
	}
}

func expandPlacement(placement string) string {
	var b strings.Builder
	for _, r := range placement {
		switch {
		case r >= '1' && r <= '8':
			b.WriteString(strings.Repeat(".", int(r-'0')))
		case r != '/':
			b.WriteRune(r)
		}
	}
	return b.String()
}

func placementDiff(a, b string) int {
	x, y, diff := expandPlacement(a), expandPlacement(b), 0
	if len(x) != len(y) {
		return 64
	}
	for i := range x {
		if x[i] != y[i] {
			diff++
		}
	}
	return diff
}

func main() {
	root := flag.String("root", "../tmp/chess-structures", "parser output root (chapter-1..24)")
	commentary := flag.String("commentary", "", "commentary_chess_structures.py games.json (optional; the move parsing is not reliable, so the default attaches no author lines)")
	maxFailed := flag.Float64("max-failed-ratio", 0.10, "attach a game's author line only if at most this share of its moves failed to parse")
	overridesPath := flag.String("overrides", "../tools/book-board-parser/work/review-chess-structures/overrides.json", "review_server.py overrides (hand-labelled diagrams; optional)")
	dropPath := flag.String("drop", "../tmp/chess-structures/game-diagrams-drop.json", "chess_structures_game_starts.py output: mid-game diagrams to leave out (optional)")
	outPath := flag.String("out", "", "also write the book JSON to this file (never touches Neon)")
	apply := flag.Bool("apply", false, "write the book to Neon (otherwise dry run)")
	flag.Parse()
	loadDotEnv(".env")

	games := map[int]map[int]commentaryGame{}
	if raw, err := os.ReadFile(*commentary); err == nil {
		var all []commentaryGame
		if err := json.Unmarshal(raw, &all); err != nil {
			log.Fatalf("decode commentary: %v", err)
		}
		for _, g := range all {
			if g.StartFEN == "" || len(g.Line) == 0 {
				continue
			}
			if games[g.Chapter] == nil {
				games[g.Chapter] = map[int]commentaryGame{}
			}
			games[g.Chapter][g.DiagramNumber] = g
		}
	}

	type override struct {
		Diagram        string `json:"diagram"`
		Accepted       bool   `json:"accepted"`
		PiecePlacement string `json:"piecePlacement"`
		SideToMove     string `json:"sideToMove"`
	}
	overrides := map[string]override{}
	if raw, err := os.ReadFile(*overridesPath); err == nil {
		var saved struct {
			Items []override `json:"items"`
		}
		if err := json.Unmarshal(raw, &saved); err != nil {
			log.Fatalf("decode overrides: %v", err)
		}
		for _, o := range saved.Items {
			if o.Accepted && o.PiecePlacement != "" {
				overrides[o.Diagram] = o
			}
		}
	}
	corrected, dropped := 0, 0
	drop := map[string]bool{}
	if raw, err := os.ReadFile(*dropPath); err == nil {
		var list []struct {
			Chapter       int `json:"chapter"`
			DiagramNumber int `json:"diagramNumber"`
		}
		if err := json.Unmarshal(raw, &list); err != nil {
			log.Fatalf("decode drop list: %v", err)
		}
		for _, d := range list {
			drop[fmt.Sprintf("%d-%d", d.Chapter, d.DiagramNumber)] = true
		}
	}

	out := book.Book{ID: "chess-structures", Title: "Chess Structures: A Grandmaster Guide", Author: "Mauricio Flores Rios"}
	missing, unknownSide, linked, rejected := 0, 0, 0, 0
	for number := 1; number <= len(chapterNames); number++ {
		raw, err := os.ReadFile(filepath.Join(*root, fmt.Sprintf("chapter-%d", number), "positions.json"))
		if err != nil {
			log.Fatalf("read chapter %d: %v", number, err)
		}
		var source struct {
			Positions []parsedPosition `json:"positions"`
		}
		if err := json.Unmarshal(raw, &source); err != nil {
			log.Fatalf("decode chapter %d: %v", number, err)
		}
		chapter := book.Chapter{ID: fmt.Sprintf("cs-ch%d", number), Number: number, Name: chapterNames[number-1]}
		for _, p := range source.Positions {
			if drop[fmt.Sprintf("%d-%d", number, p.DiagramNumber)] {
				dropped++
				continue
			}
			if o, ok := overrides[fmt.Sprintf("%d-%d", number, p.DiagramNumber)]; ok {
				p.PiecePlacement = o.PiecePlacement
				if o.SideToMove == "w" || o.SideToMove == "b" {
					p.SideToMove = o.SideToMove
				}
				corrected++
			}
			if p.PiecePlacement == "" {
				missing++
				continue
			}
			side := p.SideToMove
			if side != "w" && side != "b" {
				side = "w"
				unknownSide++
			}
			item := book.Item{
				ID: fmt.Sprintf("cs-ch%d-diagram-%d", number, p.DiagramNumber), ChapterID: chapter.ID, Type: "lesson",
				FEN: p.PiecePlacement + " " + side + " - - 0 1", SideToMove: side,
				Prompt: "Explore the position on the board.", SourcePage: p.SourcePage, BookPage: p.BookPage, MasterPDFPage: p.MasterPDFPage,
			}
			if g, ok := games[number][p.DiagramNumber]; ok {
				fields := strings.Fields(g.StartFEN)
				if g.Stats.Moves > 0 && float64(g.Stats.Failed) <= *maxFailed*float64(g.Stats.Moves) && len(fields) > 1 && placementDiff(p.PiecePlacement, fields[0]) <= 3 {
					item.FEN, item.SideToMove, item.Line = g.StartFEN, fields[1], g.Line
					item.Prompt = fmt.Sprintf("%s, %s", g.Players, g.Venue)
					linked++
				} else {
					rejected++
				}
			}
			chapter.Items = append(chapter.Items, item)
		}
		if len(chapter.Items) > 0 {
			chapter.Items[0].SourcePage = 1
		}
		log.Printf("chapter %d %s: %d positions", number, chapter.Name, len(chapter.Items))
		out.Chapters = append(out.Chapters, chapter)
	}
	payload, err := json.MarshalIndent(out, "", "  ")
	if err != nil {
		log.Fatal(err)
	}
	if _, err := book.ParseAndValidate(payload); err != nil {
		log.Fatalf("book failed validation: %v", err)
	}
	log.Printf("%d games attached as author lines; %d games rejected (too many failed moves or start mismatch)", linked, rejected)
	log.Printf("%d mid-game diagrams left out", dropped)
	log.Printf("%d diagrams use a hand-labelled override", corrected)
	log.Printf("%d diagrams had no recognized placement and were skipped; %d had no side-to-move marker and default to White", missing, unknownSide)
	if *outPath != "" {
		if err := os.WriteFile(*outPath, payload, 0o644); err != nil {
			log.Fatal(err)
		}
		log.Printf("wrote %s", *outPath)
	}
	if !*apply {
		log.Printf("dry run only; re-run with --apply to upsert Neon")
		return
	}
	url := os.Getenv("DATABASE_URL")
	if url == "" {
		log.Fatal("DATABASE_URL is required")
	}
	ctx, cancel := context.WithTimeout(context.Background(), 60*time.Second)
	defer cancel()
	store, err := db.Connect(ctx, url)
	if err != nil {
		log.Fatalf("connect: %v", err)
	}
	defer store.Close()
	if err := store.SaveBook(ctx, out.ID, payload); err != nil {
		log.Fatalf("save book: %v", err)
	}
	log.Printf("saved %q to Neon", out.ID)
}
