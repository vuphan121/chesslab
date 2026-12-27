package main

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"log"
	"os"
	"os/exec"
	"path"
	"path/filepath"
	"slices"
	"strconv"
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

func exercisePages(chapter book.Chapter) []int {
	var pages []int
	for _, item := range chapter.Items {
		source := item.SourceChapterID == "" || item.SourceChapterID == chapter.ID
		if item.Type == "puzzle" && source && item.SourcePage > 0 && !slices.Contains(pages, item.SourcePage) {
			pages = append(pages, item.SourcePage)
		}
	}
	slices.Sort(pages)
	return pages
}

func download(ctx context.Context, b2 *booksource.B2, key, target string) error {
	body, err := b2.Open(ctx, key)
	if err != nil {
		return err
	}
	defer body.Close()
	f, err := os.Create(target)
	if err != nil {
		return err
	}
	defer f.Close()
	_, err = io.Copy(f, body)
	return err
}

func main() {
	apply := flag.Bool("apply", false, "upload the page images to B2 (otherwise render only)")
	out := flag.String("out", "", "output directory (default ../tmp/book-pages/<book-id>)")
	flag.Parse()
	if flag.NArg() != 1 {
		log.Fatal("usage: go run ./cmd/uploadbookpages [-apply] <book-id>")
	}
	id := flag.Arg(0)
	if *out == "" {
		*out = filepath.Join("..", "tmp", "book-pages", id)
	}
	loadDotEnv(".env")
	prefix := os.Getenv("B2_CHAPTER_PREFIX")

	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Minute)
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
		pages := exercisePages(chapter)
		if len(pages) == 0 {
			continue
		}
		key, ok := book.ChapterObjectKey(prefix, found, chapter.ID)
		if !ok {
			log.Fatalf("no object key for chapter %s", chapter.ID)
		}
		source := filepath.Join(*out, path.Base(key))
		if err := download(ctx, b2, key, source); err != nil {
			log.Fatalf("download %s: %v", key, err)
		}
		stem := strings.TrimSuffix(source, ".pdf")
		args := []string{filepath.Join("..", "tools", "book-board-parser", "render_book_pages.py"), source, stem}
		for _, page := range pages {
			args = append(args, strconv.Itoa(page))
		}
		render := exec.CommandContext(ctx, "python", args...)
		render.Stdout, render.Stderr = os.Stdout, os.Stderr
		if err := render.Run(); err != nil {
			log.Fatalf("render chapter %d: %v", chapter.Number, err)
		}
		for _, page := range pages {
			data, err := os.ReadFile(fmt.Sprintf("%s-page-%d.webp", stem, page))
			if err != nil {
				log.Fatal(err)
			}
			objectKey, ok := book.PageObjectKey(prefix, found, chapter.ID, page)
			if !ok {
				log.Fatalf("no object key for chapter %s page %d", chapter.ID, page)
			}
			if *apply {
				if err := b2.Upload(ctx, objectKey, "image/webp", bytes.NewReader(data), int64(len(data))); err != nil {
					log.Fatalf("upload %s: %v", objectKey, err)
				}
			}
			total++
			size += len(data)
		}
		log.Printf("chapter %d: %d exercise pages", chapter.Number, len(pages))
	}
	log.Printf("%s: %d page images, %d KB in %s", id, total, size/1024, *out)
	if !*apply {
		log.Print("not uploaded; re-run with -apply to upload to B2")
	}
}
