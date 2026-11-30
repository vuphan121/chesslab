import type { PdfContents } from './pdfContents'

const PAGE_PREFIX = 'chesslab.pdfchapter.page.'
const CHAPTER_PREFIX = 'chesslab.pdfbook.chapter.'
const CONTENTS_PREFIX = 'chesslab.pdfbook.contents.'

function read(key: string): string | null {
  try {
    return window.localStorage.getItem(key)
  } catch {
    return null
  }
}

function write(key: string, value: string): void {
  try {
    window.localStorage.setItem(key, value)
  } catch {}
}

export function getLastPdfPage(bookId: string, chapterId: string): number {
  const page = Number.parseInt(read(`${PAGE_PREFIX}${bookId}.${chapterId}`) ?? '', 10)
  return Number.isFinite(page) && page > 0 ? page : 1
}

export function saveLastPdfPage(bookId: string, chapterId: string, page: number): void {
  write(`${PAGE_PREFIX}${bookId}.${chapterId}`, String(page))
}

export function getLastPdfChapter(bookId: string): string | null {
  return read(CHAPTER_PREFIX + bookId)
}

export function saveLastPdfChapter(bookId: string, chapterId: string): void {
  write(CHAPTER_PREFIX + bookId, chapterId)
}

export function getSavedPdfContents(bookId: string): PdfContents | null {
  try {
    return JSON.parse(read(CONTENTS_PREFIX + bookId) ?? 'null') as PdfContents | null
  } catch {
    return null
  }
}

export function savePdfContents(bookId: string, contents: PdfContents): void {
  write(CONTENTS_PREFIX + bookId, JSON.stringify(contents))
}
