package main

import (
	"bufio"
	"context"
	"fmt"
	"log"
	"os"
	"strings"
	"time"

	"github.com/chesslab/backend/internal/db"
	"github.com/jackc/pgx/v5"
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
		if ok {
			if _, exists := os.LookupEnv(strings.TrimSpace(key)); !exists {
				_ = os.Setenv(strings.TrimSpace(key), strings.TrimSpace(value))
			}
		}
	}
}

func main() {
	if len(os.Args) != 2 || strings.TrimSpace(os.Args[1]) == "" {
		log.Fatal("usage: go run ./cmd/adduser <username>")
	}
	username := strings.TrimSpace(os.Args[1])
	loadDotEnv(".env")
	url := os.Getenv("DATABASE_URL")
	if url == "" {
		log.Fatal("DATABASE_URL is required (run this from backend/)")
	}

	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Minute)
	defer cancel()
	conn, err := pgx.Connect(ctx, url)
	if err != nil {
		log.Fatalf("connect: %v", err)
	}
	var exists bool
	err = conn.QueryRow(ctx, `SELECT EXISTS (SELECT 1 FROM users WHERE username = $1)`, username).Scan(&exists)
	_ = conn.Close(ctx)
	if err != nil {
		log.Fatalf("look up user: %v", err)
	}
	if exists {
		log.Fatalf("user %q already exists; nothing changed", username)
	}

	fmt.Printf("Password for %q (shown as you type): ", username)
	input := bufio.NewScanner(os.Stdin)
	if !input.Scan() || input.Text() == "" {
		log.Fatal("no password entered; nothing changed")
	}

	store, err := db.Connect(ctx, url)
	if err != nil {
		log.Fatalf("connect: %v", err)
	}
	defer store.Close()
	if err := store.SeedUser(ctx, username, input.Text()); err != nil {
		log.Fatalf("add user: %v", err)
	}
	log.Printf("added user %q", username)
}
