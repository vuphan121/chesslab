package api

import (
	"encoding/json"
	"log"
	"net/http"
	"time"

	"github.com/chesslab/backend/internal/auth"
	"github.com/chesslab/backend/internal/db"
)

const (
	maxActivityBatch     = 200
	maxActivityIDLength  = 64
	maxActivityClockSkew = 10 * time.Minute
)

type activityEventJSON struct {
	ID         string `json:"id"`
	Kind       string `json:"kind"`
	OccurredAt string `json:"occurredAt"`
}

func validActivityEvents(input []activityEventJSON, now time.Time) []db.ActivityEvent {
	events := make([]db.ActivityEvent, 0, len(input))
	for _, event := range input {
		if event.ID == "" || len(event.ID) > maxActivityIDLength {
			continue
		}
		if event.Kind != "start" && event.Kind != "heartbeat" {
			continue
		}
		occurred, err := time.Parse(time.RFC3339, event.OccurredAt)
		if err != nil || occurred.After(now.Add(maxActivityClockSkew)) {
			continue
		}
		events = append(events, db.ActivityEvent{ID: event.ID, Kind: event.Kind, OccurredAt: occurred})
	}
	return events
}

func (h *Handler) RecordActivity(w http.ResponseWriter, r *http.Request) {
	if h.db == nil {
		http.Error(w, "activity storage is not configured", http.StatusServiceUnavailable)
		return
	}
	username, ok := auth.UsernameFromContext(r.Context())
	if !ok {
		http.Error(w, "unauthorized", http.StatusUnauthorized)
		return
	}
	var req struct {
		Events []activityEventJSON `json:"events"`
	}
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil || len(req.Events) > maxActivityBatch {
		http.Error(w, "invalid request body", http.StatusBadRequest)
		return
	}
	if err := h.db.RecordUserActivity(r.Context(), username, validActivityEvents(req.Events, time.Now())); err != nil {
		log.Printf("activity: %v", err)
		http.Error(w, "failed to record activity", http.StatusInternalServerError)
		return
	}
	w.WriteHeader(http.StatusNoContent)
}
