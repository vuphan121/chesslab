package api

import "testing"

func TestWoodpeckerStartPuzzle(t *testing.T) {
	value := func(n int) *int { return &n }
	if got, ok := woodpeckerStartPuzzle(nil, 1128); !ok || got != 1 {
		t.Fatalf("missing start = %d, %v", got, ok)
	}
	for _, n := range []int{1, 223, 1128} {
		if got, ok := woodpeckerStartPuzzle(value(n), 1128); !ok || got != n {
			t.Fatalf("start %d = %d, %v", n, got, ok)
		}
	}
	for _, n := range []int{-1, 0, 1129} {
		if _, ok := woodpeckerStartPuzzle(value(n), 1128); ok {
			t.Fatalf("accepted start %d", n)
		}
	}
}
