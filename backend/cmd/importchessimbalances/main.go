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

const bookID = "chess-imbalances"

type parsedItem struct {
	Number         int    `json:"number"`
	Kind           string `json:"kind"`
	Players        string `json:"players"`
	Venue          string `json:"venue"`
	Question       string `json:"question"`
	PiecePlacement string `json:"piecePlacement"`
	SideToMove     string `json:"sideToMove"`
	ReplayMatches  bool   `json:"replayMatches"`
	ReplayFEN      string `json:"replayFEN"`
	MasterPDFPage  int    `json:"masterPDFPage"`
	SourcePage     int    `json:"chapterPDFPage"`
	SolutionPage   int    `json:"solutionPage"`
}

type parsedBook struct {
	Chapters []struct {
		Number int          `json:"number"`
		Name   string       `json:"name"`
		Items  []parsedItem `json:"items"`
	} `json:"chapters"`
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
		return book.Item{}, fmt.Errorf("no placement or side to move on page %d", p.MasterPDFPage)
	}
	item := book.Item{
		ID: fmt.Sprintf("%s-diagram-%d", chapterID, p.Number), ChapterID: chapterID, Type: "lesson",
		FEN: p.PiecePlacement + " " + p.SideToMove + " - - 0 1", SideToMove: p.SideToMove,
		Prompt: "Explore the position on the board.", SourcePage: p.SourcePage, BookPage: p.MasterPDFPage, MasterPDFPage: p.MasterPDFPage,
		BookStart: !p.ReplayMatches,
	}
	if p.ReplayMatches {
		item.FEN = p.ReplayFEN
	}
	switch {
	case p.Kind == "exercise":
		item.ID = fmt.Sprintf("%s-exercise-%d", chapterID, p.Number)
		item.Type, item.SolutionPage, item.BookStart = "puzzle", p.SolutionPage, true
		item.Prompt = fmt.Sprintf("Exercise %d: %s", p.Number, p.Question)
	case p.Venue != "":
		item.Prompt = p.Players + ", " + p.Venue
	case p.Players != "":
		item.Prompt = p.Players
	}
	return item, nil
}

func main() {
	input := flag.String("in", "../tmp/chess-imbalances/study.json", "output of split_chess_imbalances.py")
	outPath := flag.String("out", "", "also write the book JSON to this file (never touches Neon)")
	apply := flag.Bool("apply", false, "write the book to Neon (otherwise dry run)")
	flag.Parse()
	loadDotEnv(".env")

	raw, err := os.ReadFile(*input)
	if err != nil {
		log.Fatalf("read study.json: %v", err)
	}
	var source parsedBook
	if err := json.Unmarshal(raw, &source); err != nil {
		log.Fatalf("decode study.json: %v", err)
	}

	out := book.Book{ID: bookID, Title: "Chess Imbalances: A Grandmaster Guide", Author: "Mauricio Flores Rios"}
	lessons, puzzles, fromStart := 0, 0, 0
	for _, parsed := range source.Chapters {
		chapter := book.Chapter{ID: fmt.Sprintf("ci-ch%d", parsed.Number), Number: parsed.Number, Name: parsed.Name}
		for _, p := range parsed.Items {
			item, err := toItem(chapter.ID, p)
			if err != nil {
				log.Fatal(err)
			}
			if item.Type == "puzzle" {
				puzzles++
			} else {
				lessons++
			}
			if !item.BookStart {
				fromStart++
			}
			chapter.Items = append(chapter.Items, item)
		}
		if len(chapter.Items) > 0 && chapter.Items[0].Type == "lesson" {
			chapter.Items[0].SourcePage = 1
		}
		log.Printf("chapter %d %s: %d positions", chapter.Number, chapter.Name, len(chapter.Items))
		out.Chapters = append(out.Chapters, chapter)
	}
	if puzzles != 30 {
		log.Fatalf("expected 30 exercises, got %d", puzzles)
	}

	payload, err := json.MarshalIndent(out, "", "  ")
	if err != nil {
		log.Fatal(err)
	}
	if _, err := book.ParseAndValidate(payload); err != nil {
		log.Fatalf("book failed validation: %v", err)
	}
	log.Printf("%d lessons (%d open on the standard start) and %d exercises passed validation", lessons, fromStart, puzzles)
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
