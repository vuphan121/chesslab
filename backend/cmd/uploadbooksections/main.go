package main

import (
	"bufio"
	"bytes"
	"context"
	"io"
	"log"
	"os"
	"path/filepath"
	"strings"
	"time"

	"github.com/chesslab/backend/internal/book"
	"github.com/chesslab/backend/internal/booksource"
)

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
		if !ok {
			continue
		}
		key = strings.TrimSpace(key)
		if _, exists := os.LookupEnv(key); !exists {
			os.Setenv(key, strings.TrimSpace(value))
		}
	}
}

func upload(b2 *booksource.B2, key, contentType string, data io.ReadSeeker, size int64) {
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Minute)
	defer cancel()
	if err := b2.Upload(ctx, key, contentType, data, size); err != nil {
		log.Fatalf("upload %s: %v", key, err)
	}
	log.Printf("uploaded %s (%d KB)", key, size/1024)
}

func main() {
	loadDotEnv(".env")
	if len(os.Args) != 3 {
		log.Fatal("usage: go run ./cmd/uploadbooksections <dir from book_sections.py> <book-id>")
	}
	dir, id := os.Args[1], os.Args[2]
	raw, err := os.ReadFile(filepath.Join(dir, "sections.json"))
	if err != nil {
		log.Fatal(err)
	}
	manifest, err := book.ParseSectionManifest(raw)
	if err != nil {
		log.Fatal(err)
	}
	b2, err := booksource.NewB2FromEnv()
	if err != nil || b2 == nil {
		log.Fatalf("B2 is not configured: %v", err)
	}
	prefix := os.Getenv("B2_CHAPTER_PREFIX")
	for _, section := range manifest.Sections {
		key, ok := book.SectionObjectKey(prefix, id, section.Key)
		if !ok {
			log.Fatalf("invalid section %q", section.Key)
		}
		data, err := os.ReadFile(filepath.Join(dir, "section-"+section.Key+".pdf"))
		if err != nil {
			log.Fatal(err)
		}
		upload(b2, key, "application/pdf", bytes.NewReader(data), int64(len(data)))
	}
	upload(b2, book.SectionManifestObjectKey(prefix, id), "application/json", bytes.NewReader(raw), int64(len(raw)))
	log.Printf("%s: %d sections uploaded", id, len(manifest.Sections))
}
