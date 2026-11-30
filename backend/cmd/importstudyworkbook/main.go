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

const maxPrompt = 220

type workbook struct {
	exercises int
	ratings   string
}

var workbooks = map[int]workbook{
	1: {exercises: 120, ratings: "1800–2100"},
	2: {exercises: 140, ratings: "1500–1800"},
	3: {exercises: 160, ratings: "2100–2400"},
}

type parsedItem struct {
	Number         int    `json:"number"`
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

func prompt(heading, question string) string {
	full := heading + ": " + question
	switch {
	case question == "":
		return heading
	case len(full) > maxPrompt:
		return heading + ": see the question in the book page."
	}
	return full
}

func toItem(chapterID string, p parsedItem) (book.Item, error) {
	if p.PiecePlacement == "" || (p.SideToMove != "w" && p.SideToMove != "b") {
		return book.Item{}, fmt.Errorf("no placement or side to move on page %d", p.MasterPDFPage)
	}
	if p.SourcePage < 1 || p.SolutionPage < 1 {
		return book.Item{}, fmt.Errorf("no question or solution page for the exercise on page %d", p.MasterPDFPage)
	}
	return book.Item{
		ID: fmt.Sprintf("%s-exercise-%d", chapterID, p.Number), ChapterID: chapterID, Type: "puzzle",
		FEN: p.PiecePlacement + " " + p.SideToMove + " - - 0 1", SideToMove: p.SideToMove,
		Prompt: prompt(p.Heading, p.Question), SourcePage: p.SourcePage, SolutionPage: p.SolutionPage,
		BookPage: p.MasterPDFPage, MasterPDFPage: p.MasterPDFPage,
	}, nil
}

func main() {
	volume := flag.Int("volume", 0, "workbook volume: 1, 2 or 3")
	input := flag.String("in", "", "output of split_study_workbook.py (default ../tmp/workbook<volume>/study.json)")
	outPath := flag.String("out", "", "also write the book JSON to this file (never touches Neon)")
	apply := flag.Bool("apply", false, "write the book to Neon (otherwise dry run)")
	flag.Parse()
	loadDotEnv(".env")

	selected, ok := workbooks[*volume]
	if !ok {
		log.Fatal("-volume must be 1, 2 or 3")
	}
	if *input == "" {
		*input = fmt.Sprintf("../tmp/workbook%d/study.json", *volume)
	}
	raw, err := os.ReadFile(*input)
	if err != nil {
		log.Fatalf("read study.json: %v", err)
	}
	var source parsedBook
	if err := json.Unmarshal(raw, &source); err != nil {
		log.Fatalf("decode study.json: %v", err)
	}

	out := book.Book{
		ID:     fmt.Sprintf("study-chess-workbook-%d", *volume),
		Title:  fmt.Sprintf("How to Study Chess on Your Own Workbook (%s Elo)", selected.ratings),
		Author: "Davorin Kuljasevic",
	}
	puzzles := 0
	for _, parsed := range source.Chapters {
		chapter := book.Chapter{ID: fmt.Sprintf("sw%d-ch%d", *volume, parsed.Number), Number: parsed.Number, Name: parsed.Name}
		for _, p := range parsed.Items {
			item, err := toItem(chapter.ID, p)
			if err != nil {
				log.Fatal(err)
			}
			puzzles++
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
