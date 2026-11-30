package api

import (
	"errors"
	"io"
	"log"
	"net/http"

	"github.com/chesslab/backend/internal/book"
	"github.com/chesslab/backend/internal/booksource"
	"github.com/go-chi/chi/v5"
)

const maxSectionManifestBytes = 1 << 20

func (h *Handler) GetBookSections(w http.ResponseWriter, r *http.Request) {
	b, ok := h.books.Get(chi.URLParam(r, "id"))
	if !ok {
		http.Error(w, "book not found", http.StatusNotFound)
		return
	}
	if h.bookSource == nil {
		http.Error(w, "book storage is not configured", http.StatusServiceUnavailable)
		return
	}
	fail := func(err error) {
		log.Printf("book sections %s: %v", b.ID, err)
		http.Error(w, "book sections temporarily unavailable", http.StatusBadGateway)
	}
	f, err := h.bookSource.Open(r.Context(), book.SectionManifestObjectKey(h.bookChapterPrefix, b.ID))
	if errors.Is(err, booksource.ErrNotFound) {
		respondJSON(w, http.StatusOK, book.SectionManifest{Sections: []book.Section{}})
		return
	}
	if err != nil {
		fail(err)
		return
	}
	defer f.Close()
	data, err := io.ReadAll(io.LimitReader(f, maxSectionManifestBytes))
	if err != nil {
		fail(err)
		return
	}
	manifest, err := book.ParseSectionManifest(data)
	if err != nil {
		fail(err)
		return
	}
	respondJSON(w, http.StatusOK, manifest)
}

func (h *Handler) GetBookSectionPDF(w http.ResponseWriter, r *http.Request) {
	b, ok := h.books.Get(chi.URLParam(r, "id"))
	if !ok {
		http.Error(w, "book not found", http.StatusNotFound)
		return
	}
	objectKey, ok := book.SectionObjectKey(h.bookChapterPrefix, b.ID, chi.URLParam(r, "key"))
	if !ok {
		http.Error(w, "book section not found", http.StatusNotFound)
		return
	}
	if h.bookSource == nil {
		http.Error(w, "book storage is not configured", http.StatusServiceUnavailable)
		return
	}
	h.servePDF(w, r, objectKey, pdfMessages{filename: "section.pdf", notFound: "book section PDF not available", unavailable: "book section PDF temporarily unavailable"})
}
