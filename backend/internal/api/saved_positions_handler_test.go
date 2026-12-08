package api

import (
	"bytes"
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
	"time"

	"github.com/chesslab/backend/internal/auth"
	"github.com/chesslab/backend/internal/book"
	"github.com/chesslab/backend/internal/db"
	"github.com/chesslab/backend/internal/repertoire"
)

func TestSavedPositionsOverHTTP(t *testing.T) {
	databaseURL := os.Getenv("SAVED_STUDY_TEST_DATABASE_URL")
	if databaseURL == "" {
		t.Skip("SAVED_STUDY_TEST_DATABASE_URL is not set")
	}
	ctx, cancel := context.WithTimeout(context.Background(), time.Minute)
	defer cancel()
	store, err := db.Connect(ctx, databaseURL)
	if err != nil {
		t.Fatal(err)
	}
	defer store.Close()

	const owner, other = "__saved_owner__", "__saved_other__"
	for _, u := range []string{owner, other} {
		if err := store.SeedUser(ctx, u, "password-for-"+u); err != nil {
			t.Fatal(err)
		}
	}

	authCfg := auth.Config{Username: owner, Password: "unused", JWTSecret: []byte("test-secret")}
	handler := NewHandler(nil, repertoire.NewStore(nil), book.NewStore(nil), store, authCfg, nil, "")
	handler.savedStudyUser = owner
	server := httptest.NewServer(NewRouter(handler))
	defer server.Close()

	call := func(user, method, path string, body any) (int, string) {
		t.Helper()
		raw, _ := json.Marshal(body)
		req, err := http.NewRequest(method, server.URL+path, bytes.NewReader(raw))
		if err != nil {
			t.Fatal(err)
		}
		if user != "" {
			token, err := authCfg.IssueToken(user)
			if err != nil {
				t.Fatal(err)
			}
			req.Header.Set("Authorization", "Bearer "+token)
		}
		res, err := http.DefaultClient.Do(req)
		if err != nil {
			t.Fatal(err)
		}
		defer res.Body.Close()
		var out bytes.Buffer
		_, _ = out.ReadFrom(res.Body)
		return res.StatusCode, out.String()
	}

	const fen = "r1bqr1k1/pp1nbppp/2p2n2/3p2B1/3P4/2NBPN2/PPQ2PPP/1R3RK1 w - - 0 1"
	create := map[string]any{"fen": fen, "tags": []string{" Bishop   pair ", "bishop pair", "IQP"}, "note": "secret note"}

	if status, _ := call("", "GET", "/api/saved-positions/", nil); status != http.StatusUnauthorized {
		t.Fatalf("signed out: %d", status)
	}
	for _, request := range [][2]string{{"GET", "/api/saved-positions/"}, {"POST", "/api/saved-positions/"}, {"GET", "/api/saved-positions/1"}, {"PATCH", "/api/saved-positions/1"}, {"DELETE", "/api/saved-positions/1"}} {
		if status, _ := call(other, request[0], request[1], create); status != http.StatusForbidden {
			t.Fatalf("other account %v: %d", request, status)
		}
	}

	status, body := call(owner, "POST", "/api/saved-positions/", create)
	if status != http.StatusCreated {
		t.Fatalf("create: %d %s", status, body)
	}
	var created db.SavedPosition
	if err := json.Unmarshal([]byte(body), &created); err != nil {
		t.Fatal(err)
	}
	if strings.Join(created.Tags, "|") != "Bishop pair|IQP" || created.Note != "secret note" || created.Moves == nil {
		t.Fatalf("created: %+v", created)
	}
	path := "/api/saved-positions/" + jsonNumber(created.ID)

	if status, body = call(owner, "GET", "/api/saved-positions/", nil); status != http.StatusOK || strings.Contains(body, "secret note") {
		t.Fatalf("the list must not carry notes: %d %s", status, body)
	}

	moves := []map[string]any{{"uci": "b2b4", "parent": -1}, {"uci": "a7a6", "parent": 0}, {"uci": "h7h6", "parent": 0}}
	if status, body = call(owner, "PATCH", path, map[string]any{"moves": moves}); status != http.StatusOK {
		t.Fatalf("patch moves: %d %s", status, body)
	}
	var updated db.SavedPosition
	_ = json.Unmarshal([]byte(body), &updated)
	if len(updated.Moves) != 3 || updated.Note != "secret note" || len(updated.Tags) != 2 {
		t.Fatalf("a partial update must keep the rest: %+v", updated)
	}

	if status, _ = call(owner, "PATCH", path, map[string]any{"moves": []map[string]any{{"uci": "b2b4", "parent": 5}}}); status != http.StatusBadRequest {
		t.Fatalf("bad parent: %d", status)
	}
	if status, _ = call(owner, "PATCH", path, map[string]any{"fen": "nonsense"}); status != http.StatusBadRequest {
		t.Fatalf("bad fen: %d", status)
	}
	if status, _ = call(owner, "DELETE", path, nil); status != http.StatusNoContent {
		t.Fatalf("delete: %d", status)
	}
	if status, _ = call(owner, "GET", path, nil); status != http.StatusNotFound {
		t.Fatalf("after delete: %d", status)
	}
}

func jsonNumber(n int64) string {
	raw, _ := json.Marshal(n)
	return string(raw)
}
