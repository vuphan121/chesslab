package api

import (
	"context"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/chesslab/backend/internal/booksource"
)

type fakeVersionedSource struct {
	version    string
	versionErr error
	opens      int
}

func (f *fakeVersionedSource) Version(context.Context, string) (string, error) {
	return f.version, f.versionErr
}

func (f *fakeVersionedSource) Open(context.Context, string) (io.ReadCloser, error) {
	f.opens++
	return io.NopCloser(strings.NewReader("%PDF")), nil
}

func servePDFRequest(source *fakeVersionedSource, ifNoneMatch string) *httptest.ResponseRecorder {
	h := &Handler{bookSource: source}
	r := httptest.NewRequest(http.MethodGet, "/source.pdf", nil)
	if ifNoneMatch != "" {
		r.Header.Set("If-None-Match", ifNoneMatch)
	}
	w := httptest.NewRecorder()
	h.servePDF(w, r, "books/a/chapter-1.pdf", pdfMessages{filename: "chapter.pdf", notFound: "missing", unavailable: "down"})
	return w
}

func TestServePDFSendsVersionTag(t *testing.T) {
	source := &fakeVersionedSource{version: "v2"}
	for _, stale := range []string{"", `"v1"`} {
		w := servePDFRequest(source, stale)
		if w.Code != http.StatusOK || w.Body.String() != "%PDF" || w.Header().Get("ETag") != `"v2"` || w.Header().Get("Cache-Control") != "private, no-cache" {
			t.Fatalf("If-None-Match %q: %d %q %v", stale, w.Code, w.Body.String(), w.Header())
		}
	}
}

func TestServePDFSkipsDownloadWhenUnchanged(t *testing.T) {
	for _, header := range []string{`"v2"`, `W/"v2"`, `"v1", "v2"`} {
		source := &fakeVersionedSource{version: "v2"}
		w := servePDFRequest(source, header)
		if w.Code != http.StatusNotModified || w.Body.Len() != 0 || source.opens != 0 {
			t.Fatalf("If-None-Match %q: %d, %d bytes, %d opens", header, w.Code, w.Body.Len(), source.opens)
		}
	}
}

func TestServePDFVersionErrors(t *testing.T) {
	if w := servePDFRequest(&fakeVersionedSource{versionErr: booksource.ErrNotFound}, ""); w.Code != http.StatusNotFound {
		t.Fatalf("missing object = %d", w.Code)
	}
	if w := servePDFRequest(&fakeVersionedSource{versionErr: errors.New("boom")}, ""); w.Code != http.StatusBadGateway {
		t.Fatalf("storage failure = %d", w.Code)
	}
}
