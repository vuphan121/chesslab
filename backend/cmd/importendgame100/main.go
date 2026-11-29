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
	"reflect"
	"strings"
	"time"

	"github.com/chesslab/backend/internal/book"
	"github.com/chesslab/backend/internal/db"
)

type structure struct {
	Chapters []struct {
		Number    int    `json:"number"`
		Name      string `json:"name"`
		FirstPage int    `json:"firstPage"`
	} `json:"chapters"`
}

type parsedExercises struct {
	Chapter int `json:"chapter"`
	Items   []struct {
		Exercise       int    `json:"exercise"`
		PiecePlacement string `json:"piecePlacement"`
		SideToMove     string `json:"sideToMove"`
		SourcePage     int    `json:"chapterPDFPage"`
		MasterPDFPage  int    `json:"masterPDFPage"`
		SolutionPage   int    `json:"solutionPage"`
	} `json:"items"`
}

type parsedPosition struct {
	Pattern        int    `json:"pattern"`
	Position       int    `json:"position"`
	MoreInPattern  bool   `json:"moreInPattern"`
	Title          string `json:"title"`
	PiecePlacement string `json:"piecePlacement"`
	SideToMove     string `json:"sideToMove"`
	SourcePage     int    `json:"chapterPDFPage"`
	MasterPDFPage  int    `json:"masterPDFPage"`
	DiagramPage    int    `json:"diagramPage"`
}

type override struct {
	Diagram        string `json:"diagram"`
	Accepted       bool   `json:"accepted"`
	PiecePlacement string `json:"piecePlacement"`
	SideToMove     string `json:"sideToMove"`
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

func exerciseChapter(path string) (book.Chapter, error) {
	var source parsedExercises
	raw, err := os.ReadFile(path)
	if err != nil {
		return book.Chapter{}, err
	}
	if err := json.Unmarshal(raw, &source); err != nil {
		return book.Chapter{}, err
	}
	if len(source.Items) != 100 {
		return book.Chapter{}, fmt.Errorf("expected 100 exercises, got %d", len(source.Items))
	}
	chapter := book.Chapter{ID: fmt.Sprintf("ep-ch%d", source.Chapter), Number: source.Chapter, Name: "Exercises"}
	for _, p := range source.Items {
		if p.PiecePlacement == "" || (p.SideToMove != "w" && p.SideToMove != "b") {
			return book.Chapter{}, fmt.Errorf("exercise %d has no placement or side to move", p.Exercise)
		}
		chapter.Items = append(chapter.Items, book.Item{
			ID: fmt.Sprintf("%s-exercise-%d", chapter.ID, p.Exercise), ChapterID: chapter.ID, Type: "puzzle",
			FEN: p.PiecePlacement + " " + p.SideToMove + " - - 0 1", SideToMove: p.SideToMove,
			Prompt:     fmt.Sprintf("Exercise %d: answer the question in the book.", p.Exercise),
			SourcePage: p.SourcePage, MasterPDFPage: p.MasterPDFPage, SolutionPage: p.SolutionPage,
		})
	}
	return chapter, nil
}

func reportStoredDifferences(url string, next book.Book) error {
	ctx, cancel := context.WithTimeout(context.Background(), 60*time.Second)
	defer cancel()
	store, err := db.Connect(ctx, url)
	if err != nil {
		return err
	}
	defer store.Close()
	rows, err := store.LoadBooks(ctx)
	if err != nil {
		return err
	}
	for _, row := range rows {
		stored, err := book.ParseAndValidate(row)
		if err != nil || stored.ID != next.ID {
			continue
		}
		payload, err := json.Marshal(next)
		if err != nil {
			return err
		}
		built, err := book.ParseAndValidate(payload)
		if err != nil {
			return err
		}
		chapters := map[string]book.Chapter{}
		for _, ch := range built.Chapters {
			chapters[ch.ID] = ch
		}
		for _, ch := range stored.Chapters {
			mine, ok := chapters[ch.ID]
			if !ok {
				log.Printf("compare: stored chapter %q (%d items) will be removed", ch.Name, len(ch.Items))
				continue
			}
			changed := 0
			items := map[string]book.Item{}
			for _, item := range mine.Items {
				items[item.ID] = item
			}
			for _, item := range ch.Items {
				if other, ok := items[item.ID]; !ok || !reflect.DeepEqual(item, other) {
					changed++
				}
			}
			if changed > 0 || len(ch.Items) != len(mine.Items) {
				log.Printf("compare: chapter %q differs: %d stored, %d new, %d stored items changed", ch.Name, len(ch.Items), len(mine.Items), changed)
			}
			delete(chapters, ch.ID)
		}
		for _, ch := range chapters {
			log.Printf("compare: new chapter %q (%d items)", ch.Name, len(ch.Items))
		}
		return nil
	}
	log.Printf("compare: %q is not stored yet", next.ID)
	return nil
}

func main() {
	root := flag.String("root", "../tmp/endgame100", "parser output root (structure.json, chapter-1..15)")
	overridesPath := flag.String("overrides", "../tools/book-board-parser/work/review-endgame100/overrides.json", "review_server.py overrides (optional; diagram ids look like 3-21 = chapter-pattern)")
	exercisesPath := flag.String("exercises", "../tmp/eg100-ex/study.json", "output of parse_endgame100_exercises.py")
	outPath := flag.String("out", "", "also write the book JSON to this file (never touches Neon)")
	apply := flag.Bool("apply", false, "write the book to Neon (otherwise dry run)")
	flag.Parse()
	loadDotEnv(".env")

	var layout structure
	raw, err := os.ReadFile(filepath.Join(*root, "structure.json"))
	if err != nil {
		log.Fatalf("read structure: %v", err)
	}
	if err := json.Unmarshal(raw, &layout); err != nil {
		log.Fatalf("decode structure: %v", err)
	}
	overrides := map[string]override{}
	if raw, err := os.ReadFile(*overridesPath); err == nil {
		var saved struct {
			Items []override `json:"items"`
		}
		if err := json.Unmarshal(raw, &saved); err != nil {
			log.Fatalf("decode overrides: %v", err)
		}
		for _, o := range saved.Items {
			if o.Accepted && o.PiecePlacement != "" {
				overrides[o.Diagram] = o
			}
		}
	}

	out := book.Book{ID: "100-endgame-patterns", Title: "100 Endgame Patterns You Must Know", Author: "Jesus de la Villa"}
	missing, unknownSide, corrected := 0, 0, 0
	for _, ch := range layout.Chapters {
		raw, err := os.ReadFile(filepath.Join(*root, fmt.Sprintf("chapter-%d", ch.Number), "positions.json"))
		if err != nil {
			log.Fatalf("read chapter %d: %v", ch.Number, err)
		}
		var source struct {
			Positions []parsedPosition `json:"positions"`
		}
		if err := json.Unmarshal(raw, &source); err != nil {
			log.Fatalf("decode chapter %d: %v", ch.Number, err)
		}
		chapter := book.Chapter{ID: fmt.Sprintf("ep-ch%d", ch.Number), Number: ch.Number, Name: ch.Name}
		for _, p := range source.Positions {
			if p.Position == 0 {
				p.Position = 1
			}
			if p.DiagramPage > 0 && ch.FirstPage > 0 && p.DiagramPage >= ch.FirstPage {
				p.SourcePage = p.DiagramPage - ch.FirstPage + 1
			}
			overrideKey := fmt.Sprintf("%d-%d", ch.Number, p.Pattern)
			idSuffix, promptSuffix := "", ""
			if p.Position > 1 {
				overrideKey += fmt.Sprintf("-%d", p.Position)
				idSuffix = fmt.Sprintf("-%d", p.Position)
			}
			if p.Position > 1 || p.MoreInPattern {
				promptSuffix = fmt.Sprintf(" (position %d)", p.Position)
			}
			if o, ok := overrides[overrideKey]; ok {
				p.PiecePlacement = o.PiecePlacement
				if o.SideToMove == "w" || o.SideToMove == "b" {
					p.SideToMove = o.SideToMove
				}
				corrected++
			}
			if p.PiecePlacement == "" {
				missing++
				continue
			}
			side := p.SideToMove
			if side != "w" && side != "b" {
				side = "w"
				unknownSide++
			}
			chapter.Items = append(chapter.Items, book.Item{
				ID: fmt.Sprintf("ep-ch%d-pattern-%d%s", ch.Number, p.Pattern, idSuffix), ChapterID: chapter.ID, Type: "lesson",
				FEN: p.PiecePlacement + " " + side + " - - 0 1", SideToMove: side,
				Prompt: fmt.Sprintf("Pattern %d: %s%s", p.Pattern, p.Title, promptSuffix), SourcePage: p.SourcePage, MasterPDFPage: p.MasterPDFPage,
			})
		}
		log.Printf("chapter %d %s: %d patterns", ch.Number, chapter.Name, len(chapter.Items))
		out.Chapters = append(out.Chapters, chapter)
	}
	exercises, err := exerciseChapter(*exercisesPath)
	if err != nil {
		log.Fatalf("exercises: %v", err)
	}
	log.Printf("chapter %d %s: %d exercises", exercises.Number, exercises.Name, len(exercises.Items))
	out.Chapters = append(out.Chapters, exercises)
	payload, err := json.MarshalIndent(out, "", "  ")
	if err != nil {
		log.Fatal(err)
	}
	if _, err := book.ParseAndValidate(payload); err != nil {
		log.Fatalf("book failed validation: %v", err)
	}
	log.Printf("%d patterns use a hand-labelled override; %d had no recognized placement and were skipped; %d had no side-to-move phrase and default to White", corrected, missing, unknownSide)
	if *outPath != "" {
		if err := os.WriteFile(*outPath, payload, 0o644); err != nil {
			log.Fatal(err)
		}
		log.Printf("wrote %s", *outPath)
	}
	url := os.Getenv("DATABASE_URL")
	if url != "" {
		if err := reportStoredDifferences(url, out); err != nil {
			log.Fatalf("compare with stored book: %v", err)
		}
	}
	if !*apply {
		log.Printf("dry run only; re-run with --apply to upsert Neon")
		return
	}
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
