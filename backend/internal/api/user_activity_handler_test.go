package api

import (
	"strings"
	"testing"
	"time"
)

func TestValidActivityEvents(t *testing.T) {
	now := time.Date(2026, 12, 1, 12, 0, 0, 0, time.UTC)
	got := validActivityEvents([]activityEventJSON{
		{ID: "a", Kind: "start", OccurredAt: "2026-12-01T11:00:00.123Z"},
		{ID: "b", Kind: "heartbeat", OccurredAt: "2026-11-01T11:00:00Z"},
		{ID: "", Kind: "start", OccurredAt: "2026-12-01T11:00:00Z"},
		{ID: strings.Repeat("x", 65), Kind: "start", OccurredAt: "2026-12-01T11:00:00Z"},
		{ID: "c", Kind: "other", OccurredAt: "2026-12-01T11:00:00Z"},
		{ID: "d", Kind: "start", OccurredAt: "yesterday"},
		{ID: "e", Kind: "start", OccurredAt: "2026-12-01T13:00:00Z"},
	}, now)
	if len(got) != 2 || got[0].ID != "a" || got[1].ID != "b" {
		t.Fatalf("unexpected events: %+v", got)
	}
}
