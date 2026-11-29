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

const bookID = "100-endgames-workbook"

type parsedItem struct {
	Exercise       int    `json:"exercise"`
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

func main() {
	input := flag.String("in", "../tmp/endgame-workbook/study.json", "output of split_endgame_workbook.py")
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

	out := book.Book{ID: bookID, Title: "100 Endgames You Must Know Workbook", Author: "Jesus de la Villa"}
	total := 0
	for _, parsed := range source.Chapters {
		chapter := book.Chapter{ID: fmt.Sprintf("egw-ch%d", parsed.Number), Number: parsed.Number, Name: parsed.Name}
		for _, p := range parsed.Items {
			if p.PiecePlacement == "" || (p.SideToMove != "w" && p.SideToMove != "b") {
				log.Fatalf("exercise %d has no placement or side to move", p.Exercise)
			}
			chapter.Items = append(chapter.Items, book.Item{
				ID: fmt.Sprintf("%s-exercise-%d", chapter.ID, p.Exercise), ChapterID: chapter.ID, Type: "puzzle",
				FEN: p.PiecePlacement + " " + p.SideToMove + " - - 0 1", SideToMove: p.SideToMove,
				Prompt:     fmt.Sprintf("Exercise %d: answer the question in the book.", p.Exercise),
				SourcePage: p.SourcePage, BookPage: p.MasterPDFPage, MasterPDFPage: p.MasterPDFPage, SolutionPage: p.SolutionPage,
			})
		}
		total += len(chapter.Items)
		log.Printf("chapter %d %s: %d exercises", chapter.Number, chapter.Name, len(chapter.Items))
		out.Chapters = append(out.Chapters, chapter)
	}
	if total != 300 {
		log.Fatalf("expected 300 exercises, got %d", total)
	}

	payload, err := json.MarshalIndent(out, "", "  ")
	if err != nil {
		log.Fatal(err)
	}
	if _, err := book.ParseAndValidate(payload); err != nil {
		log.Fatalf("book failed validation: %v", err)
	}
	log.Printf("%d exercises passed validation", total)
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
