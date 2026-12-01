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
