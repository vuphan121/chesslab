package api

import (
	"net/http"
	"strconv"

	"github.com/chesslab/backend/internal/book"
	"github.com/go-chi/chi/v5"
)

type BookChapterSummaryJSON struct {
	ID        string `json:"id"`
	Number    int    `json:"number"`
	Name      string  `json:"name"`
	Label     *string `json:"label,omitempty"`
	ItemCount int     `json:"itemCount"`
}

type BookSummaryJSON struct {
	ID        string                   `json:"id"`
	Title     string                   `json:"title"`
	Author    string                   `json:"author"`
	Chapters  []BookChapterSummaryJSON `json:"chapters"`
	ItemCount int                      `json:"itemCount"`
}

func (h *Handler) ListBooks(w http.ResponseWriter, r *http.Request) {
	books := h.books.List()
	out := make([]BookSummaryJSON, 0, len(books))
	for _, b := range books {
		out = append(out, toBookSummary(b))
	}
	respondJSON(w, http.StatusOK, out)
}

func (h *Handler) GetBook(w http.ResponseWriter, r *http.Request) {
	b, ok := h.books.Get(chi.URLParam(r, "id"))
	if !ok {
		http.Error(w, "book not found", http.StatusNotFound)
		return
	}
	respondJSON(w, http.StatusOK, b)
}

func (h *Handler) GetBookChapterPDF(w http.ResponseWriter, r *http.Request) {
	b, ok := h.books.Get(chi.URLParam(r, "id"))
	if !ok {
		http.Error(w, "book not found", http.StatusNotFound)
		return
	}
	objectKey, ok := book.ChapterObjectKey(h.bookChapterPrefix, b, chi.URLParam(r, "chapterID"))
	if !ok {
		http.Error(w, "book chapter not found", http.StatusNotFound)
		return
	}
	if h.bookSource == nil {
		http.Error(w, "book storage is not configured", http.StatusServiceUnavailable)
		return
	}
	h.servePDF(w, r, objectKey, pdfMessages{filename: "chapter.pdf", notFound: "book chapter PDF not available", unavailable: "book chapter PDF temporarily unavailable"})
}

func (h *Handler) GetBookPagePDF(w http.ResponseWriter, r *http.Request) {
	b, ok := h.books.Get(chi.URLParam(r, "id"))
	if !ok {
		http.Error(w, "book not found", http.StatusNotFound)
		return
	}
	page, err := strconv.Atoi(chi.URLParam(r, "page"))
	if err != nil {
		http.Error(w, "book page not found", http.StatusNotFound)
		return
	}
	objectKey, ok := book.PageObjectKey(h.bookChapterPrefix, b, chi.URLParam(r, "chapterID"), page)
	if !ok {
		http.Error(w, "book page not found", http.StatusNotFound)
		return
	}
	if h.bookSource == nil {
		http.Error(w, "book storage is not configured", http.StatusServiceUnavailable)
		return
	}
	h.servePDF(w, r, objectKey, pdfMessages{filename: "page.pdf", unversioned: true, notFound: "book page not available", unavailable: "book page temporarily unavailable"})
}

func (h *Handler) GetBookPageManifest(w http.ResponseWriter, r *http.Request) {
	b, ok := h.books.Get(chi.URLParam(r, "id"))
	if !ok {
		http.Error(w, "book not found", http.StatusNotFound)
		return
	}
	objectKey, ok := book.PageManifestKey(h.bookChapterPrefix, b, chi.URLParam(r, "chapterID"))
	if !ok {
		http.Error(w, "book chapter not found", http.StatusNotFound)
		return
	}
	if h.bookSource == nil {
		http.Error(w, "book storage is not configured", http.StatusServiceUnavailable)
		return
	}
	h.servePDF(w, r, objectKey, pdfMessages{filename: "pages.json", contentType: "application/json", notFound: "book pages not available", unavailable: "book pages temporarily unavailable"})
}

func toBookSummary(b *book.Book) BookSummaryJSON {
	chapters := make([]BookChapterSummaryJSON, 0, len(b.Chapters))
	total := 0
	for _, ch := range b.Chapters {
		chapters = append(chapters, BookChapterSummaryJSON{
			ID: ch.ID, Number: ch.Number, Name: ch.Name, Label: ch.Label, ItemCount: len(ch.Items),
		})
		total += len(ch.Items)
	}
	return BookSummaryJSON{
		ID: b.ID, Title: b.Title, Author: b.Author,
		Chapters: chapters, ItemCount: total,
	}
}

func (h *Handler) ReloadBooks(w http.ResponseWriter, r *http.Request) {
	if h.books == nil {
		http.Error(w, "books unavailable", http.StatusServiceUnavailable)
		return
	}
	n, ok := h.books.Reload()
	if !ok {
		http.Error(w, "could not reload books from the database", http.StatusServiceUnavailable)
		return
	}
	respondJSON(w, http.StatusOK, map[string]int{"books": n})
}
