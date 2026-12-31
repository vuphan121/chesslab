const KEY = 'book-study-last'

export interface LastStudied {
  bookId: string
  chapterId: string | null
}

export function readLastStudied(): LastStudied | null {
  try {
    const stored: unknown = JSON.parse(localStorage.getItem(KEY) ?? 'null')
    if (typeof stored !== 'object' || stored === null) return null
    const { bookId, chapterId } = stored as Partial<LastStudied>
    if (typeof bookId !== 'string') return null
    return { bookId, chapterId: typeof chapterId === 'string' ? chapterId : null }
  } catch {
    return null
  }
}

export function writeLastStudied(bookId: string, chapterId: string | null): void {
  try {
    localStorage.setItem(KEY, JSON.stringify({ bookId, chapterId }))
  } catch {}
}

const ITEMS_KEY = 'book-study-last-items'

function readItems(): Record<string, string> {
  try {
    const stored: unknown = JSON.parse(localStorage.getItem(ITEMS_KEY) ?? '{}')
    return typeof stored === 'object' && stored !== null ? (stored as Record<string, string>) : {}
  } catch {
    return {}
  }
}

export function readLastItem(bookId: string, chapterId: string): string | null {
  return readItems()[`${bookId}/${chapterId}`] ?? null
}

export function writeLastItem(bookId: string, chapterId: string, itemId: string): void {
  try {
    localStorage.setItem(ITEMS_KEY, JSON.stringify({ ...readItems(), [`${bookId}/${chapterId}`]: itemId }))
  } catch {}
}
