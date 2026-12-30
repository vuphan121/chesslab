package main

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"

	"github.com/chesslab/backend/internal/book"
	"github.com/chesslab/backend/internal/booksource"
	"github.com/chesslab/backend/internal/db"
)

func loadDotEnv(p string) {
	f, err := os.Open(p)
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

func loadBook(ctx context.Context, id string) (*book.Book, error) {
	url := os.Getenv("DATABASE_URL")
	if url == "" {
		return nil, fmt.Errorf("DATABASE_URL is required")
	}
	store, err := db.Connect(ctx, url)
	if err != nil {
		return nil, err
	}
	defer store.Close()
	rows, err := store.LoadBooks(ctx)
	if err != nil {
		return nil, err
	}
	for _, row := range rows {
		var head struct {
			ID string `json:"id"`
		}
		if json.Unmarshal(row, &head) == nil && head.ID == id {
			return book.ParseAndValidate(row)
		}
	}
	return nil, fmt.Errorf("book %q not found", id)
}

func upload(ctx context.Context, b2 *booksource.B2, key, contentType string, data []byte) {
	for attempt := 1; ; attempt++ {
		err := b2.Upload(ctx, key, contentType, bytes.NewReader(data), int64(len(data)))
		if err == nil {
			return
		}
		if attempt == 4 {
			log.Fatalf("upload %s: %v", key, err)
		}
		time.Sleep(3 * time.Second)
	}
}

func main() {
	apply := flag.Bool("apply", false, "upload the page PDFs to B2 (otherwise split and check only)")
	chapters := flag.String("chapters", "", "directory with the local chapter-<n>.pdf files (required; nothing is downloaded)")
	out := flag.String("out", "", "output directory (default ../tmp/book-pages/<book-id>)")
	python := flag.String("python", "python", "Python with pymupdf, pypdfium2 and numpy installed")
	only := flag.Int("chapter", 0, "do only this chapter number (default all)")
	manifestOnly := flag.Bool("manifest-only", false, "with -apply, upload the page lists but not the page PDFs")
	flag.Parse()
	if flag.NArg() != 1 || *chapters == "" {
		log.Fatal("usage: go run ./cmd/uploadbookpages [-apply] -chapters <dir> <book-id>")
	}
	id := flag.Arg(0)
	if *out == "" {
		*out = filepath.Join("..", "tmp", "book-pages", id)
	}
	loadDotEnv(".env")
	prefix := os.Getenv("B2_CHAPTER_PREFIX")

	ctx, cancel := context.WithTimeout(context.Background(), 2*time.Hour)
	defer cancel()
	found, err := loadBook(ctx, id)
	if err != nil {
		log.Fatal(err)
	}
	b2, err := booksource.NewB2FromEnv()
	if err != nil || b2 == nil {
		log.Fatalf("B2 is not configured: %v", err)
	}
	if err := os.MkdirAll(*out, 0o755); err != nil {
		log.Fatal(err)
	}

	total, size := 0, 0
	for _, chapter := range found.Chapters {
		if *only != 0 && chapter.Number != *only {
			continue
		}
		stem := filepath.Join(*out, fmt.Sprintf("chapter-%d", chapter.Number))
		source := filepath.Join(*chapters, fmt.Sprintf("chapter-%d.pdf", chapter.Number))
		split := exec.CommandContext(ctx, *python, filepath.Join("..", "tools", "book-board-parser", "split_book_pages.py"), source, stem)
		split.Stdout, split.Stderr = os.Stdout, os.Stderr
		if err := split.Run(); err != nil {
			log.Fatalf("split chapter %d: %v", chapter.Number, err)
		}
		manifestData, err := os.ReadFile(stem + "-pages.json")
		if err != nil {
			log.Fatal(err)
		}
		var manifest struct {
			Pages int `json:"pages"`
		}
		if err := json.Unmarshal(manifestData, &manifest); err != nil {
			log.Fatal(err)
		}
		for page := 1; page <= manifest.Pages; page++ {
			data, err := os.ReadFile(fmt.Sprintf("%s-page-%d.pdf", stem, page))
			if err != nil {
				log.Fatal(err)
			}
			objectKey, ok := book.PageObjectKey(prefix, found, chapter.ID, page)
			if !ok {
				log.Fatalf("no object key for chapter %s page %d", chapter.ID, page)
			}
			if *apply && !*manifestOnly {
				upload(ctx, b2, objectKey, "application/pdf", data)
			}
			total++
			size += len(data)
		}
		if *apply {
			objectKey, ok := book.PageManifestKey(prefix, found, chapter.ID)
			if !ok {
				log.Fatalf("no manifest key for chapter %s", chapter.ID)
			}
			upload(ctx, b2, objectKey, "application/json", manifestData)
		}
		log.Printf("chapter %d: %d pages", chapter.Number, manifest.Pages)
	}
	log.Printf("%s: %d page PDFs, %d KB in %s", id, total, size/1024, *out)
	if !*apply {
		log.Print("not uploaded; re-run with -apply to upload to B2")
	}
}
