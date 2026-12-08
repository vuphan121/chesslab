package db

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"time"

	"github.com/jackc/pgx/v5"
)

type SavedPositionMove struct {
	Uci    string `json:"uci"`
	Parent int    `json:"parent"`
}

type SavedPositionSummary struct {
	ID        int64     `json:"id"`
	Fen       string    `json:"fen"`
	Tags      []string  `json:"tags"`
	Flipped   bool      `json:"flipped"`
	CreatedAt time.Time `json:"createdAt"`
}

type SavedPosition struct {
	SavedPositionSummary
	Note  string              `json:"note"`
	Moves []SavedPositionMove `json:"moves"`
}

type SavedPositionPatch struct {
	Fen     *string              `json:"fen"`
	Tags    *[]string            `json:"tags"`
	Note    *string              `json:"note"`
	Moves   *[]SavedPositionMove `json:"moves"`
	Flipped *bool                `json:"flipped"`
}

const savedPositionColumns = `id, fen, tags, flipped, created_at, note, moves`

func scanSavedPosition(row pgx.Row) (SavedPosition, error) {
	var p SavedPosition
	var tags, moves []byte
	if err := row.Scan(&p.ID, &p.Fen, &tags, &p.Flipped, &p.CreatedAt, &p.Note, &moves); err != nil {
		return SavedPosition{}, err
	}
	if err := json.Unmarshal(tags, &p.Tags); err != nil {
		return SavedPosition{}, fmt.Errorf("decode tags: %w", err)
	}
	if err := json.Unmarshal(moves, &p.Moves); err != nil {
		return SavedPosition{}, fmt.Errorf("decode moves: %w", err)
	}
	return p, nil
}

func (s *Store) ListSavedPositions(ctx context.Context, username string) ([]SavedPositionSummary, error) {
	rows, err := s.pool.Query(ctx, `
		SELECT id, fen, tags, flipped, created_at
		FROM saved_positions
		WHERE username = $1
		ORDER BY created_at DESC, id DESC`, username)
	if err != nil {
		return nil, fmt.Errorf("query saved_positions: %w", err)
	}
	defer rows.Close()

	out := []SavedPositionSummary{}
	for rows.Next() {
		var p SavedPositionSummary
		var tags []byte
		if err := rows.Scan(&p.ID, &p.Fen, &tags, &p.Flipped, &p.CreatedAt); err != nil {
			return nil, fmt.Errorf("scan saved_positions: %w", err)
		}
		if err := json.Unmarshal(tags, &p.Tags); err != nil {
			return nil, fmt.Errorf("decode tags: %w", err)
		}
		out = append(out, p)
	}
	return out, rows.Err()
}

func (s *Store) GetSavedPosition(ctx context.Context, username string, id int64) (*SavedPosition, error) {
	p, err := scanSavedPosition(s.pool.QueryRow(ctx,
		`SELECT `+savedPositionColumns+` FROM saved_positions WHERE username = $1 AND id = $2`, username, id))
	if errors.Is(err, pgx.ErrNoRows) {
		return nil, nil
	}
	if err != nil {
		return nil, fmt.Errorf("query saved_positions: %w", err)
	}
	return &p, nil
}

func (s *Store) CreateSavedPosition(ctx context.Context, username, fen string, tags []string, note string, moves []SavedPositionMove, flipped bool) (SavedPosition, error) {
	tagsRaw, err := json.Marshal(tags)
	if err != nil {
		return SavedPosition{}, fmt.Errorf("encode tags: %w", err)
	}
	movesRaw, err := json.Marshal(moves)
	if err != nil {
		return SavedPosition{}, fmt.Errorf("encode moves: %w", err)
	}
	p, err := scanSavedPosition(s.pool.QueryRow(ctx, `
		INSERT INTO saved_positions (username, fen, tags, note, moves, flipped)
		VALUES ($1, $2, $3, $4, $5, $6)
		RETURNING `+savedPositionColumns, username, fen, tagsRaw, note, movesRaw, flipped))
	if err != nil {
		return SavedPosition{}, fmt.Errorf("insert saved_positions: %w", err)
	}
	return p, nil
}

func (s *Store) UpdateSavedPosition(ctx context.Context, username string, id int64, patch SavedPositionPatch) (*SavedPosition, error) {
	var tagsRaw, movesRaw []byte
	var err error
	if patch.Tags != nil {
		if tagsRaw, err = json.Marshal(*patch.Tags); err != nil {
			return nil, fmt.Errorf("encode tags: %w", err)
		}
	}
	if patch.Moves != nil {
		if movesRaw, err = json.Marshal(*patch.Moves); err != nil {
			return nil, fmt.Errorf("encode moves: %w", err)
		}
	}
	p, err := scanSavedPosition(s.pool.QueryRow(ctx, `
		UPDATE saved_positions SET
			fen = COALESCE($3, fen),
			tags = COALESCE($4::jsonb, tags),
			note = COALESCE($5, note),
			moves = COALESCE($6::jsonb, moves),
			flipped = COALESCE($7, flipped),
			updated_at = now()
		WHERE username = $1 AND id = $2
		RETURNING `+savedPositionColumns, username, id, patch.Fen, tagsRaw, patch.Note, movesRaw, patch.Flipped))
	if errors.Is(err, pgx.ErrNoRows) {
		return nil, nil
	}
	if err != nil {
		return nil, fmt.Errorf("update saved_positions: %w", err)
	}
	return &p, nil
}

func (s *Store) DeleteSavedPosition(ctx context.Context, username string, id int64) (bool, error) {
	tag, err := s.pool.Exec(ctx, `DELETE FROM saved_positions WHERE username = $1 AND id = $2`, username, id)
	if err != nil {
		return false, fmt.Errorf("delete saved_positions: %w", err)
	}
	return tag.RowsAffected() > 0, nil
}
