import type { BookPdfSection } from '@/lib/api/client'
import { chapterTitle } from './chapterTitle'
import type { BookSummary } from './types'

export interface PdfEntry {
  id: string
  kind: 'chapter' | 'section'
  sourceId: string
  label: string
}

export interface PdfContents {
  title: string
  entries: PdfEntry[]
}

export function buildPdfContents(book: BookSummary, sections: BookPdfSection[]): PdfContents {
  const slots = [...new Set([...book.chapters.map((chapter) => chapter.number), ...sections.map((section) => section.afterChapter)])].sort((a, b) => a - b)
  const entries = slots.flatMap((number): PdfEntry[] => [
    ...book.chapters
      .filter((chapter) => chapter.number === number)
      .map((chapter): PdfEntry => ({ id: chapter.id, kind: 'chapter', sourceId: chapter.id, label: chapterTitle(chapter) })),
    ...sections
      .filter((section) => section.afterChapter === number)
      .map((section): PdfEntry => ({ id: `section:${section.key}`, kind: 'section', sourceId: section.key, label: section.title })),
  ])
  return { title: book.title, entries }
}
