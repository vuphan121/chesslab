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

const startFEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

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
	volume := flag.Int("volume", 1, "1, 2 or 3")
	structure := flag.String("structure", "", "split_gulko.py output (default ../tmp/gulko-<volume>/structure.json)")
	outPath := flag.String("out", "", "also write the book JSON to this file (never touches Neon)")
	apply := flag.Bool("apply", false, "write the book to Neon (otherwise dry run)")
	flag.Parse()
	loadDotEnv(".env")
	if *structure == "" {
		*structure = fmt.Sprintf("../tmp/gulko-%d/structure.json", *volume)
	}

	raw, err := os.ReadFile(*structure)
	if err != nil {
		log.Fatal(err)
	}
	var source struct {
		Chapters []struct {
			Number int    `json:"number"`
			Title  string `json:"title"`
		} `json:"chapters"`
	}
	if err := json.Unmarshal(raw, &source); err != nil {
		log.Fatal(err)
	}
	title, bookID := "Lessons with a Grandmaster", "lessons-with-a-grandmaster"
	if *volume > 1 {
		title = fmt.Sprintf("%s %d", title, *volume)
		bookID = fmt.Sprintf("%s-%d", bookID, *volume)
	}
	out := book.Book{ID: bookID, Title: title, Author: "Boris Gulko & Joel Sneed"}
	for _, g := range source.Chapters {
		id := fmt.Sprintf("lwg%d-ch%d", *volume, g.Number)
		out.Chapters = append(out.Chapters, book.Chapter{
			ID: id, Number: g.Number, Name: g.Title,
			Items: []book.Item{{
				ID: id + "-game", ChapterID: id, Type: "lesson", FEN: startFEN, SideToMove: "w",
				Prompt: fmt.Sprintf("Chapter %d: %s. Explore the position on the board.", g.Number, g.Title), SourcePage: 1,
			}},
		})
	}
	payload, err := json.MarshalIndent(out, "", "  ")
	if err != nil {
		log.Fatal(err)
	}
	if _, err := book.ParseAndValidate(payload); err != nil {
		log.Fatalf("book failed validation: %v", err)
	}
	log.Printf("%d chapters, one lesson each", len(out.Chapters))
	if *outPath != "" {
		if err := os.WriteFile(*outPath, payload, 0o644); err != nil {
			log.Fatal(err)
		}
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
