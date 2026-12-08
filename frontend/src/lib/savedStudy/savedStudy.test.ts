import { afterEach, describe, expect, it, vi } from 'vitest'
import { canUseSavedStudy } from './access'
import { createSaver } from './saver'
import { addTag, matchingTags, tagCounts, withAllTags } from './tags'
import { loadStudyGame, serializeTree } from './tree'
import type { SavedMove, SavedPositionPatch, SavedPositionSummary } from './types'

const FEN = 'r1bqr1k1/pp1nbppp/2p2n2/3p2B1/3P4/2NBPN2/PPQ2PPP/1R3RK1 w - - 0 1'

const token = (sub: string) => `x.${Buffer.from(JSON.stringify({ sub })).toString('base64url')}.y`

const position = (id: number, tags: string[]): SavedPositionSummary => ({ id, fen: FEN, tags, flipped: false, createdAt: '2026-12-08T00:00:00Z' })

afterEach(() => vi.useRealTimers())

describe('access', () => {
  it('is only the owner account', () => {
    expect(canUseSavedStudy(token('vuphan121'))).toBe(true)
    for (const other of ['linh', 'dy', 'khoa', 'manh', 'vu', 'VUPHAN121']) expect(canUseSavedStudy(token(other))).toBe(false)
    expect(canUseSavedStudy(null)).toBe(false)
    expect(canUseSavedStudy('junk')).toBe(false)
  })
})

describe('move tree', () => {
  it('keeps sidelines and their order through save and load', () => {
    const moves: SavedMove[] = [
      { uci: 'b2b4', parent: -1 },
      { uci: 'a7a6', parent: 0 },
      { uci: 'a2a4', parent: 1 },
      { uci: 'h7h6', parent: 0 },
      { uci: 'g5h4', parent: 3 },
      { uci: 'h2h3', parent: -1 },
    ]
    const game = loadStudyGame(FEN, moves)
    const snapshot = game.snapshot()
    expect(snapshot.fen).toBe(FEN)
    expect(snapshot.moveTree.children.map((c) => c.san)).toEqual(['b4', 'h3'])
    expect(snapshot.moveTree.children[0].children.map((c) => c.san)).toEqual(['a6', 'h6'])
    expect(serializeTree(snapshot.moveTree)).toEqual(moves)
  })

  it('skips an illegal move and everything after it', () => {
    const game = loadStudyGame(FEN, [
      { uci: 'a1a8', parent: -1 },
      { uci: 'a7a6', parent: 0 },
      { uci: 'b2b4', parent: -1 },
    ])
    expect(serializeTree(game.snapshot().moveTree)).toEqual([{ uci: 'b2b4', parent: -1 }])
  })
})

describe('tags', () => {
  const positions = [position(1, ['Bishop pair', 'Endgame']), position(2, ['endgame']), position(3, [])]
  const counts = tagCounts(positions)

  it('counts without regard to case and filters by all selected tags', () => {
    expect(counts).toEqual([{ name: 'Endgame', count: 2 }, { name: 'Bishop pair', count: 1 }])
    expect(withAllTags(positions, ['Endgame']).map((p) => p.id)).toEqual([1, 2])
    expect(withAllTags(positions, ['endgame', 'bishop pair']).map((p) => p.id)).toEqual([1])
    expect(withAllTags(positions, [])).toHaveLength(3)
  })

  it('offers unselected matches and reuses the existing spelling', () => {
    expect(matchingTags(counts, ['Endgame'], 'p').map((t) => t.name)).toEqual(['Bishop pair'])
    expect(addTag([], counts, '  bishop   PAIR ')).toEqual(['Bishop pair'])
    expect(addTag(['IQP'], counts, 'iqp')).toEqual(['IQP'])
    expect(addTag([], counts, '   ')).toEqual([])
  })
})

describe('saver', () => {
  it('merges edits into one request after a pause', async () => {
    vi.useFakeTimers()
    const sent: SavedPositionPatch[] = []
    const saver = createSaver(async (patch) => { sent.push(patch) }, () => {})
    saver.queue({ note: 'a' })
    saver.queue({ note: 'ab' })
    saver.queue({ tags: ['IQP'] })
    expect(sent).toEqual([])
    await vi.advanceTimersByTimeAsync(800)
    expect(sent).toEqual([{ note: 'ab', tags: ['IQP'] }])
  })

  it('keeps a failed edit and sends it again with newer ones', async () => {
    const sent: SavedPositionPatch[] = []
    const statuses: string[] = []
    let fail = true
    const saver = createSaver(async (patch) => {
      if (fail) throw new Error('offline')
      sent.push(patch)
    }, (s) => statuses.push(s))
    saver.queue({ note: 'old', tags: ['a'] })
    await saver.flush()
    expect(statuses.at(-1)).toBe('error')
    fail = false
    saver.queue({ note: 'new' })
    await saver.flush()
    expect(sent).toEqual([{ note: 'new', tags: ['a'] }])
    expect(statuses.at(-1)).toBe('saved')
  })
})
