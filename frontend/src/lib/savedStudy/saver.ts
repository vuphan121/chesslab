import type { SavedPositionPatch } from './types'

export type SaveStatus = 'saved' | 'saving' | 'error'

export interface Saver {
  queue: (patch: SavedPositionPatch, immediately?: boolean) => void
  flush: (leaving?: boolean) => Promise<void>
  discard: () => void
}

export function createSaver(
  send: (patch: SavedPositionPatch, leaving: boolean) => Promise<unknown>,
  onStatus: (status: SaveStatus) => void,
  delay = 800,
): Saver {
  let pending: SavedPositionPatch | null = null
  let timer: ReturnType<typeof setTimeout> | null = null
  let chain: Promise<void> = Promise.resolve()

  const stopTimer = () => {
    if (timer !== null) clearTimeout(timer)
    timer = null
  }

  const run = async (patch: SavedPositionPatch, leaving: boolean) => {
    try {
      await send(patch, leaving)
      if (!pending) onStatus('saved')
    } catch {
      pending = { ...patch, ...pending }
      onStatus('error')
    }
  }

  const flush = (leaving = false): Promise<void> => {
    stopTimer()
    if (!pending) return chain
    const patch = pending
    pending = null
    chain = leaving ? run(patch, true) : chain.then(() => run(patch, false))
    return chain
  }

  return {
    queue(patch, immediately = false) {
      pending = { ...pending, ...patch }
      onStatus('saving')
      stopTimer()
      if (immediately) void flush()
      else timer = setTimeout(() => void flush(), delay)
    },
    flush,
    discard() {
      stopTimer()
      pending = null
    },
  }
}
