import { describe, expect, it } from 'vitest'
import { flushActivity, markActive, usernameFromToken, type ActivityDeps, type ActivityEvent } from './tracker'

const MINUTE = 60 * 1000

function setup() {
  const values = new Map<string, string>()
  let time = 1_800_000_000_000
  let count = 0
  const deps: ActivityDeps = {
    storage: { getItem: (key) => values.get(key) ?? null, setItem: (key, value) => void values.set(key, value) },
    now: () => time,
    newId: () => `event-${++count}`,
  }
  return { deps, advance: (minutes: number) => { time += minutes * MINUTE } }
}

async function drain(deps: ActivityDeps, username: string) {
  const sent: ActivityEvent[] = []
  await flushActivity(deps, username, async (events) => {
    sent.push(...events)
    return 'sent'
  })
  return sent
}

describe('activity tracker', () => {
  it('records a start, then one heartbeat every 15 minutes', () => {
    const { deps, advance } = setup()
    expect(markActive(deps, 'a')?.kind).toBe('start')
    const kinds: string[] = []
    for (let minute = 1; minute <= 31; minute++) {
      advance(1)
      const event = markActive(deps, 'a')
      if (event) kinds.push(`${minute}:${event.kind}`)
    }
    expect(kinds).toEqual(['15:heartbeat', '30:heartbeat'])
  })

  it('does not start again on a quick return, but does after 30 minutes away', () => {
    const { deps, advance } = setup()
    markActive(deps, 'a')
    advance(5)
    expect(markActive(deps, 'a')).toBeNull()
    advance(30)
    expect(markActive(deps, 'a')?.kind).toBe('start')
  })

  it('keeps events while offline and sends them with their original times', async () => {
    const { deps, advance } = setup()
    const first = markActive(deps, 'a')
    await flushActivity(deps, 'a', async () => { throw new TypeError('offline') })
    advance(15)
    const second = markActive(deps, 'a')
    await flushActivity(deps, 'a', async () => 'retry')
    advance(1)
    expect(await drain(deps, 'a')).toEqual([first, second])
    expect(await drain(deps, 'a')).toEqual([])
  })

  it('keeps each user separate and drops rejected batches', async () => {
    const { deps } = setup()
    markActive(deps, 'a')
    expect(await drain(deps, 'b')).toEqual([])
    await flushActivity(deps, 'a', async () => 'rejected')
    expect(await drain(deps, 'a')).toEqual([])
  })

  it('reads the username from a token', () => {
    const payload = Buffer.from(JSON.stringify({ sub: 'khoa' })).toString('base64url')
    expect(usernameFromToken(`x.${payload}.y`)).toBe('khoa')
    expect(usernameFromToken('not-a-token')).toBeNull()
  })
})
