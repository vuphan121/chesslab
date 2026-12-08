package api

import (
	"encoding/json"
	"errors"
	"net/http"
	"strconv"
	"strings"
	"unicode/utf8"

	"github.com/chesslab/backend/internal/auth"
	"github.com/chesslab/backend/internal/chess"
	"github.com/chesslab/backend/internal/db"
	"github.com/go-chi/chi/v5"
)

const (
	savedStudyAccount = "vuphan121"
	maxSavedTags      = 30
	maxSavedTagLength = 40
	maxSavedNote      = 10000
	maxSavedMoves     = 2000
)

type SavedPositionsResponse struct {
	Positions []db.SavedPositionSummary `json:"positions"`
}

type CreateSavedPositionRequest struct {
	Fen     string                 `json:"fen"`
	Tags    []string               `json:"tags"`
	Note    string                 `json:"note"`
	Moves   []db.SavedPositionMove `json:"moves"`
	Flipped bool                   `json:"flipped"`
}

func (h *Handler) savedStudyOnly(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		username, ok := auth.UsernameFromContext(r.Context())
		if !ok {
			http.Error(w, "unauthorized", http.StatusUnauthorized)
			return
		}
		if username != h.savedStudyUser {
			http.Error(w, "saved study is not available for this account", http.StatusForbidden)
			return
		}
		if h.db == nil {
			http.Error(w, "saved study not configured", http.StatusServiceUnavailable)
			return
		}
		next.ServeHTTP(w, r)
	})
}

func cleanSavedTags(tags []string) ([]string, error) {
	out := []string{}
	seen := map[string]bool{}
	for _, tag := range tags {
		tag = strings.Join(strings.Fields(tag), " ")
		key := strings.ToLower(tag)
		if tag == "" || seen[key] {
			continue
		}
		if utf8.RuneCountInString(tag) > maxSavedTagLength {
			return nil, errors.New("a tag can be at most 40 characters")
		}
		seen[key] = true
		out = append(out, tag)
	}
	if len(out) > maxSavedTags {
		return nil, errors.New("a position can have at most 30 tags")
	}
	return out, nil
}

func validSavedFen(fen string) bool {
	if len(fen) > 120 {
		return false
	}
	_, err := chess.ParseFEN(fen)
	return err == nil
}

func validSavedMoves(moves []db.SavedPositionMove) bool {
	if len(moves) > maxSavedMoves {
		return false
	}
	for i, move := range moves {
		if len(move.Uci) < 4 || len(move.Uci) > 5 || move.Parent < -1 || move.Parent >= i {
			return false
		}
	}
	return true
}

func savedPositionID(w http.ResponseWriter, r *http.Request) (int64, bool) {
	id, err := strconv.ParseInt(chi.URLParam(r, "id"), 10, 64)
	if err != nil {
		http.Error(w, "position not found", http.StatusNotFound)
		return 0, false
	}
	return id, true
}

func (h *Handler) ListSavedPositions(w http.ResponseWriter, r *http.Request) {
	positions, err := h.db.ListSavedPositions(r.Context(), h.savedStudyUser)
	if err != nil {
		http.Error(w, "failed to load saved positions: "+err.Error(), http.StatusInternalServerError)
		return
	}
	respondJSON(w, http.StatusOK, SavedPositionsResponse{Positions: positions})
}

func (h *Handler) GetSavedPosition(w http.ResponseWriter, r *http.Request) {
	id, ok := savedPositionID(w, r)
	if !ok {
		return
	}
	position, err := h.db.GetSavedPosition(r.Context(), h.savedStudyUser, id)
	if err != nil {
		http.Error(w, "failed to load the position: "+err.Error(), http.StatusInternalServerError)
		return
	}
	if position == nil {
		http.Error(w, "position not found", http.StatusNotFound)
		return
	}
	respondJSON(w, http.StatusOK, position)
}

func (h *Handler) CreateSavedPosition(w http.ResponseWriter, r *http.Request) {
	var req CreateSavedPositionRequest
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		http.Error(w, "invalid request body", http.StatusBadRequest)
		return
	}
	tags, err := cleanSavedTags(req.Tags)
	if err != nil {
		http.Error(w, err.Error(), http.StatusBadRequest)
		return
	}
	if req.Moves == nil {
		req.Moves = []db.SavedPositionMove{}
	}
	if !validSavedFen(req.Fen) || !validSavedMoves(req.Moves) || utf8.RuneCountInString(req.Note) > maxSavedNote {
		http.Error(w, "invalid position, moves or note", http.StatusBadRequest)
		return
	}
	position, err := h.db.CreateSavedPosition(r.Context(), h.savedStudyUser, req.Fen, tags, req.Note, req.Moves, req.Flipped)
	if err != nil {
		http.Error(w, "failed to save the position: "+err.Error(), http.StatusInternalServerError)
		return
	}
	respondJSON(w, http.StatusCreated, position)
}

func (h *Handler) UpdateSavedPosition(w http.ResponseWriter, r *http.Request) {
	id, ok := savedPositionID(w, r)
	if !ok {
		return
	}
	var patch db.SavedPositionPatch
	if err := json.NewDecoder(r.Body).Decode(&patch); err != nil {
		http.Error(w, "invalid request body", http.StatusBadRequest)
		return
	}
	if patch.Tags != nil {
		tags, err := cleanSavedTags(*patch.Tags)
		if err != nil {
			http.Error(w, err.Error(), http.StatusBadRequest)
			return
		}
		patch.Tags = &tags
	}
	if (patch.Fen != nil && !validSavedFen(*patch.Fen)) ||
		(patch.Moves != nil && !validSavedMoves(*patch.Moves)) ||
		(patch.Note != nil && utf8.RuneCountInString(*patch.Note) > maxSavedNote) {
		http.Error(w, "invalid position, moves or note", http.StatusBadRequest)
		return
	}
	position, err := h.db.UpdateSavedPosition(r.Context(), h.savedStudyUser, id, patch)
	if err != nil {
		http.Error(w, "failed to update the position: "+err.Error(), http.StatusInternalServerError)
		return
	}
	if position == nil {
		http.Error(w, "position not found", http.StatusNotFound)
		return
	}
	respondJSON(w, http.StatusOK, position)
}

func (h *Handler) DeleteSavedPosition(w http.ResponseWriter, r *http.Request) {
	id, ok := savedPositionID(w, r)
	if !ok {
		return
	}
	found, err := h.db.DeleteSavedPosition(r.Context(), h.savedStudyUser, id)
	if err != nil {
		http.Error(w, "failed to delete the position: "+err.Error(), http.StatusInternalServerError)
		return
	}
	if !found {
		http.Error(w, "position not found", http.StatusNotFound)
		return
	}
	w.WriteHeader(http.StatusNoContent)
}
