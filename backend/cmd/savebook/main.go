package main

import (
	"bufio"
	"context"
	"flag"
	"log"
	"os"
	"strings"
	"time"

	"github.com/chesslab/backend/internal/book"
	"github.com/chesslab/backend/internal/db"
)

func databaseURL() string {
	if url := os.Getenv("DATABASE_URL"); url != "" {
		return url
	}
	f, err := os.Open(".env")
	if err != nil {
		return ""
	}
	defer f.Close()
	scanner := bufio.NewScanner(f)
	for scanner.Scan() {
		if key, value, ok := strings.Cut(strings.TrimSpace(scanner.Text()), "="); ok && key == "DATABASE_URL" {
			return strings.TrimSpace(value)
		}
	}
	return ""
}

func main() {
	apply := flag.Bool("apply", false, "write the book to Neon (otherwise validate only)")
	flag.Parse()
	if flag.NArg() != 1 {
		log.Fatal("usage: go run ./cmd/savebook [-apply] <book.json>")
	}
	payload, err := os.ReadFile(flag.Arg(0))
	if err != nil {
		log.Fatal(err)
	}
	parsed, err := book.ParseAndValidate(payload)
	if err != nil {
		log.Fatalf("book failed validation: %v", err)
	}
	if !*apply {
		log.Printf("%q is valid; re-run with -apply to save it", parsed.ID)
		return
	}
	ctx, cancel := context.WithTimeout(context.Background(), time.Minute)
	defer cancel()
	store, err := db.Connect(ctx, databaseURL())
	if err != nil {
		log.Fatalf("connect: %v", err)
	}
	defer store.Close()
	if err := store.SaveBook(ctx, parsed.ID, payload); err != nil {
		log.Fatalf("save book: %v", err)
	}
	log.Printf("saved %q to Neon", parsed.ID)
}
