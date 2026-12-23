package main

import (
	"bufio"
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"time"

	"github.com/chesslab/backend/internal/book"
	"github.com/chesslab/backend/internal/db"
)

const bookID = "dvoretskys-endgame-manual"

type parsedPosition struct {
	Diagram            string `json:"diagram"`
	Exercise           string `json:"exercise"`
	PiecePlacement     string `json:"piecePlacement"`
	SideToMove         string `json:"sideToMove"`
	SolutionMasterPage int    `json:"solutionMasterPage"`
	ID                 string `json:"id"`
	SourcePage         int    `json:"chapterPDFPage"`
	BookPage           int    `json:"bookPage"`
	MasterPDFPage      int    `json:"masterPDFPage"`
}

type chapterInfo struct {
	Name          string `json:"name"`
	MainPages     int    `json:"mainPages"`
	SolutionFirst int    `json:"solutionFirst"`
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

func diagramNumber(label string) int {
	_, number, _ := strings.Cut(label, "-")
	n, _ := strconv.Atoi(number)
	return n
}

func main() {
	root := flag.String("root", "../tmp/dvoretsky", "parse_dvoretsky.py / split_dvoretsky.py output root")
	outPath := flag.String("out", "", "also write the book JSON to this file (never touches Neon)")
	apply := flag.Bool("apply", false, "write the book to Neon (otherwise dry run)")
	flag.Parse()
	loadDotEnv(".env")

	raw, err := os.ReadFile(filepath.Join(*root, "structure.json"))
	if err != nil {
		log.Fatalf("read structure.json: %v", err)
	}
	var structure map[string]chapterInfo
	if err := json.Unmarshal(raw, &structure); err != nil {
		log.Fatalf("decode structure.json: %v", err)
	}

	out := book.Book{ID: bookID, Title: "Dvoretsky's Endgame Manual", Author: "Mark Dvoretsky"}
	missing, unknownSide, exercises := 0, 0, 0
	for number := 1; number <= len(structure); number++ {
		info := structure[fmt.Sprint(number)]
		raw, err := os.ReadFile(filepath.Join(*root, fmt.Sprintf("chapter-%d", number), "positions.json"))
		if err != nil {
			log.Fatalf("read chapter %d: %v", number, err)
		}
		var source struct {
			Positions []parsedPosition `json:"positions"`
		}
		if err := json.Unmarshal(raw, &source); err != nil {
			log.Fatalf("decode chapter %d: %v", number, err)
		}
		chapter := book.Chapter{ID: fmt.Sprintf("dv-ch%d", number), Number: number, Name: info.Name}
		used := map[string]bool{}
		order, last := map[string]int{}, 0
		for _, p := range source.Positions {
			if n := diagramNumber(p.Diagram); n > 0 {
				last = n
			}
			order[p.ID] = last
		}
		sort.SliceStable(source.Positions, func(i, j int) bool {
			return order[source.Positions[i].ID] < order[source.Positions[j].ID]
		})
		for _, p := range source.Positions {
			if p.PiecePlacement == "" {
				missing++
				continue
			}
			side := p.SideToMove
			if side != "w" && side != "b" {
				side = "w"
				unknownSide++
			}
			key := strings.ReplaceAll(p.Diagram, "-", "_")
			if key == "" || used[key] {
				key = strings.TrimPrefix(p.ID, fmt.Sprintf("ch%d-", number))
			}
			used[key] = true
			item := book.Item{
				ID: fmt.Sprintf("dv-ch%d-%s", number, key), ChapterID: chapter.ID, Type: "lesson",
				FEN: p.PiecePlacement + " " + side + " - - 0 1", SideToMove: side,
				Prompt: "Explore the position on the board.", SourcePage: p.SourcePage, BookPage: p.BookPage, MasterPDFPage: p.MasterPDFPage,
			}
			if p.Diagram != "" {
				item.Prompt = fmt.Sprintf("Diagram %s: explore the position on the board.", p.Diagram)
			}
			if p.Exercise != "" && p.SolutionMasterPage >= info.SolutionFirst {
				item.Type = "puzzle"
				item.Prompt = fmt.Sprintf("Exercise %s (%s): find the best continuation.", p.Diagram, p.Exercise)
				item.SolutionPage = info.MainPages + p.SolutionMasterPage - info.SolutionFirst + 1
				exercises++
			}
			chapter.Items = append(chapter.Items, item)
		}
		log.Printf("chapter %d %s: %d items", number, chapter.Name, len(chapter.Items))
		out.Chapters = append(out.Chapters, chapter)
	}
	payload, err := json.MarshalIndent(out, "", "  ")
	if err != nil {
		log.Fatal(err)
	}
	if _, err := book.ParseAndValidate(payload); err != nil {
		log.Fatalf("book failed validation: %v", err)
	}
	log.Printf("%d exercises with View solution; %d diagrams had no recognized placement and were skipped; %d had no side-to-move marker and default to White", exercises, missing, unknownSide)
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
