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

const (
	bookID        = "study-chess-on-your-own"
	chapterPrefix = "sc"
	maxPrompt     = 220
)

type parsedItem struct {
	Kind           string `json:"kind"`
	Label          string `json:"label"`
	Heading        string `json:"heading"`
	Question       string `json:"question"`
	PiecePlacement string `json:"piecePlacement"`
	SideToMove     string `json:"sideToMove"`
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

func puzzlePrompt(name, question string) string {
	if question == "" || len(question) > maxPrompt {
		return name + ": see the question in the book page."
	}
	return name + ": " + question
}

func toItem(chapterID string, p parsedItem) (book.Item, error) {
	if p.PiecePlacement == "" || (p.SideToMove != "w" && p.SideToMove != "b") {
		return book.Item{}, fmt.Errorf("no placement or side to move on page %d", p.MasterPDFPage)
	}
	item := book.Item{
		ID: fmt.Sprintf("%s-%s-%s", chapterID, p.Kind, strings.ReplaceAll(p.Label, ".", "-")), ChapterID: chapterID, Type: "lesson",
		FEN: p.PiecePlacement + " " + p.SideToMove + " - - 0 1", SideToMove: p.SideToMove,
		Prompt: "Explore the position on the board.", SourcePage: p.SourcePage, BookPage: p.MasterPDFPage, MasterPDFPage: p.MasterPDFPage,
	}
	switch p.Kind {
	case "preview":
		item.Type, item.SolutionPage = "puzzle", p.SolutionPage
		item.Prompt = puzzlePrompt("Preview "+p.Label, p.Question)
	case "exercise":
		item.Type, item.SolutionPage = "puzzle", p.SolutionPage
		item.Prompt = puzzlePrompt("Exercise "+p.Label, p.Question)
	case "game", "example":
		if p.Heading != "" {
			item.Prompt = p.Heading
		}
	default:
		return book.Item{}, fmt.Errorf("unknown kind %q", p.Kind)
	}
	if item.Type == "puzzle" && item.SolutionPage < 1 {
		return book.Item{}, fmt.Errorf("no solution page for %s", item.ID)
	}
	return item, nil
}

func main() {
	input := flag.String("in", "../tmp/study-chess/study.json", "output of split_study_chess.py")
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

	out := book.Book{ID: bookID, Title: "How to Study Chess on Your Own", Author: "Davorin Kuljasevic"}
	lessons, puzzles := 0, 0
	for _, parsed := range source.Chapters {
		chapter := book.Chapter{ID: fmt.Sprintf("%s-ch%d", chapterPrefix, parsed.Number), Number: parsed.Number, Name: parsed.Name}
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
			chapter.Items = append(chapter.Items, item)
		}
		if len(chapter.Items) == 0 {
			continue
		}
		log.Printf("chapter %d %s: %d positions", chapter.Number, chapter.Name, len(chapter.Items))
		out.Chapters = append(out.Chapters, chapter)
	}
	if puzzles != 90 {
		log.Fatalf("expected 90 puzzles, got %d", puzzles)
	}

	payload, err := json.MarshalIndent(out, "", "  ")
	if err != nil {
		log.Fatal(err)
	}
	if _, err := book.ParseAndValidate(payload); err != nil {
		log.Fatalf("book failed validation: %v", err)
	}
	log.Printf("%d lessons and %d puzzles passed validation", lessons, puzzles)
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
