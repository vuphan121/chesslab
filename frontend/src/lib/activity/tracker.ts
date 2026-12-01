export const HEARTBEAT_MS = 15 * 60 * 1000
export const SESSION_GAP_MS = 30 * 60 * 1000
export const BATCH_SIZE = 200
export const QUEUE_LIMIT = 3000
const KEY_PREFIX = 'chesslab.activity.'

export interface ActivityEvent {
  id: string
  kind: 'start' | 'heartbeat'
  occurredAt: string
}

interface ActivityState {
  lastSeen: number
  lastRecorded: number
  queue: ActivityEvent[]
}

export interface ActivityDeps {
  storage: Pick<Storage, 'getItem' | 'setItem'>
  now: () => number
  newId: () => string
}

export type SendResult = 'sent' | 'rejected' | 'retry'

function read(deps: ActivityDeps, username: string): ActivityState {
  const empty: ActivityState = { lastSeen: 0, lastRecorded: 0, queue: [] }
  try {
    const stored = JSON.parse(deps.storage.getItem(KEY_PREFIX + username) ?? 'null') as Partial<ActivityState> | null
    if (!stored) return empty
    return {
      lastSeen: Number(stored.lastSeen) || 0,
      lastRecorded: Number(stored.lastRecorded) || 0,
      queue: Array.isArray(stored.queue) ? stored.queue : [],
    }
  } catch {
    return empty
  }
}

function write(deps: ActivityDeps, username: string, state: ActivityState): void {
  try {
    deps.storage.setItem(KEY_PREFIX + username, JSON.stringify(state))
  } catch {}
}

export function markActive(deps: ActivityDeps, username: string): ActivityEvent | null {
  const state = read(deps, username)
  const now = deps.now()
  const newSession = state.lastSeen === 0 || now < state.lastSeen || now - state.lastSeen >= SESSION_GAP_MS
  const due = now - state.lastRecorded >= HEARTBEAT_MS
  const event: ActivityEvent | null =
    newSession || due
      ? { id: deps.newId(), kind: newSession ? 'start' : 'heartbeat', occurredAt: new Date(now).toISOString() }
      : null
  write(deps, username, {
    lastSeen: now,
    lastRecorded: event ? now : state.lastRecorded,
    queue: event ? [...state.queue, event].slice(-QUEUE_LIMIT) : state.queue,
  })
  return event
}

export async function flushActivity(
  deps: ActivityDeps,
  username: string,
  send: (events: ActivityEvent[]) => Promise<SendResult>,
): Promise<void> {
  for (;;) {
    const batch = read(deps, username).queue.slice(0, BATCH_SIZE)
    if (batch.length === 0) return
    const result = await send(batch).catch((): SendResult => 'retry')
    if (result === 'retry') return
    const done = new Set(batch.map((event) => event.id))
    const state = read(deps, username)
    const remaining = state.queue.filter((event) => !done.has(event.id))
    write(deps, username, { ...state, queue: remaining })
    if (remaining.length === state.queue.length) return
  }
}

export function usernameFromToken(token: string): string | null {
  try {
    const payload = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
    const bytes = Uint8Array.from(atob(payload.padEnd(Math.ceil(payload.length / 4) * 4, '=')), (c) => c.charCodeAt(0))
    const subject: unknown = JSON.parse(new TextDecoder().decode(bytes)).sub
    return typeof subject === 'string' && subject !== '' ? subject : null
  } catch {
    return null
  }
}
