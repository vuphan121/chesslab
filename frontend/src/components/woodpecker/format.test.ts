import { describe, expect, it } from 'vitest'
import { runProgress } from './format'

describe('runProgress', () => {
  it('counts a full run from puzzle 1', () => {
    expect(runProgress({ done: 270, covered: 270, start: 1, total: 1128 })).toEqual({ start: 1, done: 270, size: 1128, finished: false })
  })

  it('measures a later start against the puzzles from there to the end', () => {
    expect(runProgress({ done: 0, covered: 0, start: 223, total: 1128 })).toEqual({ start: 223, done: 0, size: 906, finished: false })
    expect(runProgress({ done: 906, covered: 906, start: 223, total: 1128 }).finished).toBe(true)
  })

  it('ignores puzzles solved before the start', () => {
    expect(runProgress({ done: 12, covered: 10, start: 1119, total: 1128 })).toEqual({ start: 1119, done: 10, size: 10, finished: true })
    expect(runProgress({ done: 5, covered: 0, start: 600, total: 1128 }).done).toBe(0)
  })

  it('works with a server that does not send a start yet', () => {
    expect(runProgress({ done: 600, total: 1128 })).toEqual({ start: 1, done: 600, size: 1128, finished: false })
  })
})
