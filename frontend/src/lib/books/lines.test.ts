import { describe, expect, it } from 'vitest'
import { lineFrom } from './lines'

const line = {
  fromStart: true,
  children: [{ san: 'e4', children: [{ san: 'e5', children: [{ san: 'Nf3' }] }, { san: 'c5' }] }],
}

describe('lineFrom', () => {
  it('returns the moves that follow the position', () => {
    const got = lineFrom(line, 'rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1')
    expect(got?.children?.map((c) => c.san)).toEqual(['e5', 'c5'])
  })

  it('returns null when the main line never reaches the position', () => {
    expect(lineFrom(line, '8/8/8/4k3/8/8/8/4K3 w - - 0 1')).toBeNull()
  })
})
