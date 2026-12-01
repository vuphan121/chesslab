package db

import (
	"context"
	"fmt"
	"time"

	"github.com/jackc/pgx/v5"
)

type ActivityEvent struct {
	ID         string
	Kind       string
	OccurredAt time.Time
}

func (s *Store) RecordUserActivity(ctx context.Context, username string, events []ActivityEvent) error {
	if len(events) == 0 {
		return nil
	}
	batch := &pgx.Batch{}
	for _, event := range events {
		batch.Queue(`
			INSERT INTO user_activity (username, event_id, kind, occurred_at)
			VALUES ($1, $2, $3, $4)
			ON CONFLICT (username, event_id) DO NOTHING`, username, event.ID, event.Kind, event.OccurredAt.UTC())
	}
	if err := s.pool.SendBatch(ctx, batch).Close(); err != nil {
		return fmt.Errorf("record user activity: %w", err)
	}
	return nil
}
