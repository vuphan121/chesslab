package api

import (
	"errors"
	"io"
	"log"
	"net/http"
	"strings"

	"github.com/chesslab/backend/internal/booksource"
)

type pdfMessages struct {
	filename    string
	contentType string
	unversioned bool
	notFound    string
	unavailable string
}

func (h *Handler) servePDF(w http.ResponseWriter, r *http.Request, objectKey string, messages pdfMessages) {
	fail := func(err error) {
		if errors.Is(err, booksource.ErrNotFound) {
			http.Error(w, messages.notFound, http.StatusNotFound)
			return
		}
		http.Error(w, messages.unavailable, http.StatusBadGateway)
	}
	etag := ""
	if versioner, ok := h.bookSource.(booksource.Versioner); ok && !messages.unversioned {
		version, err := versioner.Version(r.Context(), objectKey)
		if err != nil {
			fail(err)
			return
		}
		if version != "" {
			etag = `"` + version + `"`
		}
	}
	if etag != "" && etagMatches(r.Header.Get("If-None-Match"), etag) {
		setPDFCacheHeaders(w, etag)
		w.WriteHeader(http.StatusNotModified)
		return
	}
	f, err := h.bookSource.Open(r.Context(), objectKey)
	if err != nil {
		fail(err)
		return
	}
	defer f.Close()
	if etag != "" {
		setPDFCacheHeaders(w, etag)
	}
	contentType := messages.contentType
	if contentType == "" {
		contentType = "application/pdf"
	}
	w.Header().Set("Content-Type", contentType)
	w.Header().Set("Content-Disposition", "inline; filename=\""+messages.filename+"\"")
	w.Header().Set("X-Content-Type-Options", "nosniff")
	if n, err := io.Copy(w, f); err != nil {
		log.Printf("serve %s: stopped after %d bytes: %v", objectKey, n, err)
	}
}

func setPDFCacheHeaders(w http.ResponseWriter, etag string) {
	w.Header().Set("ETag", etag)
	w.Header().Set("Cache-Control", "private, no-cache")
}

func etagMatches(header, etag string) bool {
	for _, candidate := range strings.Split(header, ",") {
		if strings.TrimPrefix(strings.TrimSpace(candidate), "W/") == etag {
			return true
		}
	}
	return false
}
