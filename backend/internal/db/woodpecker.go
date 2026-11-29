package db

import (
	"context"
	"errors"
	"fmt"

	"github.com/jackc/pgx/v5"
)

type WoodpeckerState struct {
	Cycle   int
	Next    int
	Done    int
	Solved  int
	Start   int
	Covered int
}

func (s *Store) WoodpeckerState(ctx context.Context, username string, total int) (WoodpeckerState, error) {
	st := WoodpeckerState{Cycle: 1}
	if err := s.pool.QueryRow(ctx, `
		SELECT COALESCE(MAX(c), 1) FROM (
			SELECT cycle AS c FROM woodpecker_attempts WHERE username = $1
			UNION ALL SELECT cycle FROM woodpecker_runs WHERE username = $1) t`, username).Scan(&st.Cycle); err != nil {
		return st, fmt.Errorf("woodpecker cycle: %w", err)
	}
	if err := s.pool.QueryRow(ctx, `
		SELECT COALESCE((SELECT start_puzzle FROM woodpecker_runs WHERE username = $1 AND cycle = $2), 1)`, username, st.Cycle).Scan(&st.Start); err != nil {
		return st, fmt.Errorf("woodpecker start: %w", err)
	}
	if err := s.pool.QueryRow(ctx, `
		SELECT COUNT(DISTINCT puzzle_number), COUNT(DISTINCT puzzle_number) FILTER (WHERE solved),
			COUNT(DISTINCT puzzle_number) FILTER (WHERE puzzle_number >= $3)
		FROM woodpecker_attempts WHERE username = $1 AND cycle = $2`, username, st.Cycle, st.Start).Scan(&st.Done, &st.Solved, &st.Covered); err != nil {
		return st, fmt.Errorf("woodpecker progress: %w", err)
	}
	err := s.pool.QueryRow(ctx, `
		SELECT n FROM generate_series($4::int, $3::int) n
		WHERE NOT EXISTS (SELECT 1 FROM woodpecker_attempts a WHERE a.username = $1 AND a.cycle = $2 AND a.puzzle_number = n)
		ORDER BY n LIMIT 1`, username, st.Cycle, total, st.Start).Scan(&st.Next)
	if errors.Is(err, pgx.ErrNoRows) {
		return WoodpeckerState{Cycle: st.Cycle + 1, Next: 1, Start: 1}, nil
	}
	if err != nil {
		return st, fmt.Errorf("woodpecker next: %w", err)
	}
	return st, nil
}

func (s *Store) RecordWoodpeckerAttempt(ctx context.Context, username, operationID string, cycle, puzzleNumber int, solved bool, outcome string, durationMs int) error {
	_, err := s.pool.Exec(ctx, `
		INSERT INTO woodpecker_attempts (username, operation_id, cycle, puzzle_number, solved, outcome, duration_ms)
		VALUES ($1, $2, $3, $4, $5, $6, $7)
		ON CONFLICT (username, operation_id) DO NOTHING`,
		username, operationID, cycle, puzzleNumber, solved, outcome, durationMs)
	if err != nil {
		return fmt.Errorf("record woodpecker attempt: %w", err)
	}
	return nil
}
