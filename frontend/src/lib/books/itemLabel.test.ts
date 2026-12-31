import { describe, expect, it } from 'vitest'
import { gameTitle } from './itemLabel'

describe('gameTitle', () => {
  it('keeps surnames', () => {
    expect(gameTitle('Garry Kasparov – Francisco Vallejo Pons')).toBe('Kasparov – Vallejo Pons')
    expect(gameTitle('Peter Heine Nielsen – Yu Yangyi')).toBe('Nielsen – Yu Yangyi')
    expect(gameTitle('N.N. – Finn Nohr')).toBe('N.N. – Nohr')
  })
})
