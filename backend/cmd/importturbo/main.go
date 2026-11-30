package main

import (
	"bufio"
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"os"
	"strings"
	"time"

	"github.com/chesslab/backend/internal/book"
	"github.com/chesslab/backend/internal/db"
)

type turboBook struct {
	exercises int
	title     string
}

var turboBooks = map[int]turboBook{
	1: {exercises: 270, title: "Turbo-Charge Your Tactics 1: Drive Your Improvement"},
	2: {exercises: 197, title: "Turbo-Charge Your Tactics 2: Accelerate and Win"},
}

type parsedItem struct {
	Number         int    `json:"number"`
	Chapter        int    `json:"chapter"`
	PiecePlacement string `json:"piecePlacement"`
	SideToMove     string `json:"sideToMove"`
	MasterPDFPage  int    `json:"masterPDFPage"`
	SourcePage     int    `json:"chapterPDFPage"`
	SolutionPage   int    `json:"solutionPage"`
}

type parsedBook struct {
	Chapters []struct {
		Number int    `json:"number"`
		Name   string `json:"name"`
	} `json:"chapters"`
	Positions []parsedItem `json:"positions"`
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

func toItem(chapterID string, p parsedItem) (book.Item, error) {
	if p.PiecePlacement == "" || (p.SideToMove != "w" && p.SideToMove != "b") {
		return book.Item{}, fmt.Errorf("no placement or side to move for exercise %d", p.Number)
	}
	if p.SourcePage < 1 || p.SolutionPage <= p.SourcePage {
		return book.Item{}, fmt.Errorf("bad question or solution page for exercise %d", p.Number)
	}
	side := "White"
	if p.SideToMove == "b" {
		side = "Black"
	}
	return book.Item{
		ID: fmt.Sprintf("%s-exercise-%d", chapterID, p.Number), ChapterID: chapterID, Type: "puzzle",
		FEN: p.PiecePlacement + " " + p.SideToMove + " - - 0 1", SideToMove: p.SideToMove,
		Prompt:     fmt.Sprintf("Exercise %d: %s to move.", p.Number, side),
		SourcePage: p.SourcePage, SolutionPage: p.SolutionPage,
		BookPage: p.MasterPDFPage, MasterPDFPage: p.MasterPDFPage,
	}, nil
}

func main() {
	volume := flag.Int("volume", 0, "book volume: 1 or 2")
	input := flag.String("in", "", "output of parse_turbo.py (default ../tmp/turbo<volume>/positions.json)")
	outPath := flag.String("out", "", "also write the book JSON to this file (never touches Neon)")
	apply := flag.Bool("apply", false, "write the book to Neon (otherwise dry run)")
	flag.Parse()
	loadDotEnv(".env")

	selected, ok := turboBooks[*volume]
	if !ok {
		log.Fatal("-volume must be 1 or 2")
	}
	if *input == "" {
		*input = fmt.Sprintf("../tmp/turbo%d/positions.json", *volume)
	}
	raw, err := os.ReadFile(*input)
	if err != nil {
		log.Fatalf("read positions.json: %v", err)
	}
	var source parsedBook
	if err := json.Unmarshal(raw, &source); err != nil {
		log.Fatalf("decode positions.json: %v", err)
	}

	out := book.Book{
		ID:     fmt.Sprintf("turbo-charge-tactics-%d", *volume),
		Title:  selected.title,
		Author: "Mykhaylo Oleksiyenko & Vladimir Grabinsky",
	}
	puzzles := 0
	for _, parsed := range source.Chapters {
		chapter := book.Chapter{ID: fmt.Sprintf("tc%d-ch%d", *volume, parsed.Number), Number: parsed.Number, Name: parsed.Name}
		for _, p := range source.Positions {
			if p.Chapter != parsed.Number {
				continue
			}
			item, err := toItem(chapter.ID, p)
			if err != nil {
				log.Fatal(err)
			}
			puzzles++
			if p.Number != puzzles {
				log.Fatalf("exercise %d is out of order, expected %d", p.Number, puzzles)
			}
			chapter.Items = append(chapter.Items, item)
		}
		log.Printf("chapter %d %s: %d exercises", chapter.Number, chapter.Name, len(chapter.Items))
		out.Chapters = append(out.Chapters, chapter)
	}
	if puzzles != selected.exercises {
		log.Fatalf("expected %d exercises, got %d", selected.exercises, puzzles)
	}

	payload, err := json.MarshalIndent(out, "", "  ")
	if err != nil {
		log.Fatal(err)
	}
	if _, err := book.ParseAndValidate(payload); err != nil {
		log.Fatalf("book failed validation: %v", err)
	}
	log.Printf("%s: %d exercises passed validation", out.ID, puzzles)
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
