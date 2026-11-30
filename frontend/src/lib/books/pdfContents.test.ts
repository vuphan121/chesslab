import { describe, expect, it } from 'vitest'
import { buildPdfContents } from './pdfContents'
import type { BookSummary } from './types'

const book: BookSummary = {
  id: 'b',
  title: 'Book',
  author: 'A',
  itemCount: 0,
  chapters: [
    { id: 'c1', number: 1, name: 'One', itemCount: 0 },
    { id: 'c2', number: 2, name: 'Two', itemCount: 0 },
  ],
}

describe('buildPdfContents', () => {
  it('puts sections before, between and after chapters in manifest order', () => {
    const contents = buildPdfContents(book, [
      { key: 'front', title: 'Front matter', afterChapter: 0 },
      { key: 'preface', title: 'Preface', afterChapter: 0 },
      { key: 'interlude', title: 'Interlude', afterChapter: 1 },
      { key: 'end', title: 'End matter', afterChapter: 3 },
    ])
    expect(contents.entries.map((entry) => entry.label)).toEqual(['Front matter', 'Preface', '1. One', 'Interlude', '2. Two', 'End matter'])
  })

  it('lists only chapters when a book has no sections', () => {
    expect(buildPdfContents(book, []).entries.map((entry) => entry.id)).toEqual(['c1', 'c2'])
  })
})
