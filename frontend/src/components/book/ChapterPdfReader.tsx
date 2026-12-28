'use client'

import { useCallback, useEffect, useState } from 'react'
import PdfViewer from './PdfReader'
import BookPageReader from './BookPageReader'
import PdfSideBoard from './PdfSideBoard'
import { getBookChapterPDF, getBookSectionPDF, getBookSections, listBooks } from '@/lib/api/client'
import { getLastPdfChapter, getLastPdfPage, getSavedPdfContents, savePdfContents, saveLastPdfChapter, saveLastPdfPage } from '@/lib/books/pdfPosition'
import { useViewportWidth } from '@/hooks/useViewportWidth'
import { buildPdfContents, type PdfContents, type PdfEntry } from '@/lib/books/pdfContents'

const SIDEBAR_MIN_WIDTH = 760

export default function ChapterPdfReader({ bookId }: { bookId: string }) {
  const [contents, setContents] = useState<PdfContents | null>(null)
  const [entryId, setEntryId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [boardOpen, setBoardOpen] = useState(false)
  const viewportWidth = useViewportWidth()

  useEffect(() => {
    let active = true
    const open = (found: PdfContents) => {
      const last = getLastPdfChapter(bookId)
      const first = found.entries.find((e) => e.kind === 'chapter') ?? found.entries[0]
      setContents(found)
      setEntryId((found.entries.find((e) => e.id === last) ?? first)?.id ?? null)
    }
    const load = async () => {
      const found = (await listBooks()).find((b) => b.id === bookId)
      if (!found) throw new Error('Book not found.')
      const sections = await getBookSections(bookId).then((r) => r.sections).catch(() => null)
      if (sections === null) return getSavedPdfContents(bookId) ?? buildPdfContents(found, [])
      const built = buildPdfContents(found, sections)
      savePdfContents(bookId, built)
      return built
    }
    load()
      .then((found) => { if (active) open(found) })
      .catch((err: unknown) => {
        if (!active) return
        const saved = getSavedPdfContents(bookId)
        if (saved) open(saved)
        else setError(err instanceof Error ? err.message : 'Unable to load this book.')
      })
    return () => { active = false }
  }, [bookId])

  const selectEntry = (id: string) => {
    setEntryId(id)
    saveLastPdfChapter(bookId, id)
  }

  const entry = contents?.entries.find((e) => e.id === entryId)

  if (!contents || !entry || viewportWidth === null) {
    return <div style={messageStyle}>{error ?? 'Loading book…'}</div>
  }

  const sidebar = viewportWidth >= SIDEBAR_MIN_WIDTH
  const boardSquare = sidebar ? 44 : Math.max(30, Math.min(44, Math.floor((viewportWidth - 60) / 8)))
  const boardToggle = (
    <button type="button" onClick={() => setBoardOpen(true)} title="Open a chessboard next to the PDF" style={boardToggleStyle(sidebar)}>
      ♞ Chessboard
    </button>
  )

  return (
    <div style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: sidebar ? 'row' : 'column' }}>
      {sidebar ? (
        <nav aria-label="Chapters" style={sidebarStyle}>
          <div style={{ padding: '12px 14px 8px', fontSize: 13, fontWeight: 700, color: '#1c1b18' }}>{contents.title}</div>
          {contents.entries.map((e) => {
            const current = e.id === entry.id
            return (
              <button
                key={e.id}
                type="button"
                onClick={() => selectEntry(e.id)}
                aria-current={current ? 'true' : undefined}
                style={{ ...chapterButtonStyle, background: current ? '#e8f1fb' : 'transparent', color: current ? '#2f6db0' : e.kind === 'section' ? '#77746c' : '#37352f', fontWeight: current ? 600 : 500 }}
              >
                {e.label}
              </button>
            )
          })}
        </nav>
      ) : (
        <select value={entry.id} onChange={(event) => selectEntry(event.target.value)} aria-label="Chapter" style={selectStyle}>
          {contents.entries.map((e) => (
            <option key={e.id} value={e.id}>{e.label}</option>
          ))}
        </select>
      )}
      <div style={{ flex: 1, minWidth: 0, minHeight: 0, display: 'flex', flexDirection: 'column' }}>
        <EntryDocument key={entry.id} bookId={bookId} entry={entry} title={sidebar ? entry.label : contents.title} />
      </div>
      {boardOpen ? (
        <aside aria-label="Chessboard" style={{ flexShrink: 0, overflowY: 'auto', background: '#fff', ...(sidebar ? { width: boardSquare * 8 + 20 + 8 + 24, borderLeft: '1px solid #efeee9' } : { borderTop: '1px solid #efeee9', maxHeight: '60%' }) }}>
          <PdfSideBoard squareSize={boardSquare} onClose={() => setBoardOpen(false)} />
        </aside>
      ) : boardToggle}
    </div>
  )
}

function EntryDocument({ bookId, entry, title }: { bookId: string; entry: PdfEntry; title: string }) {
  const { id, kind, sourceId } = entry
  const [startPage] = useState(() => getLastPdfPage(bookId, id))
  const savePage = useCallback((page: number) => saveLastPdfPage(bookId, id, page), [bookId, id])
  const pdf = <EntryPdf bookId={bookId} entry={entry} title={title} startPage={startPage} onPageChange={savePage} />

  if (kind !== 'chapter') return pdf
  return <BookPageReader bookId={bookId} chapterId={sourceId} title={title} startPage={startPage} targetKey={id} onPageChange={savePage} fallback={pdf} />
}

function EntryPdf({ bookId, entry, title, startPage, onPageChange }: { bookId: string; entry: PdfEntry; title: string; startPage: number; onPageChange: (page: number) => void }) {
  const { id, kind, sourceId } = entry
  const [data, setData] = useState<ArrayBuffer | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    const pending = kind === 'chapter' ? getBookChapterPDF(bookId, sourceId) : getBookSectionPDF(bookId, sourceId)
    pending
      .then((pdf) => pdf.arrayBuffer())
      .then((buffer) => { if (active) setData(buffer) })
      .catch((err: unknown) => { if (active) setError(err instanceof Error ? err.message : 'Unable to load this PDF.') })
    return () => { active = false }
  }, [bookId, kind, sourceId])

  return <PdfViewer data={data} error={error} title={title} startPage={startPage} targetKey={id} onPageChange={onPageChange} />
}

const messageStyle: React.CSSProperties = {
  flex: 1,
  display: 'grid',
  placeItems: 'center',
  padding: 24,
  textAlign: 'center',
  color: '#7a776f',
  fontSize: 13,
}

const sidebarStyle: React.CSSProperties = {
  width: 260,
  flexShrink: 0,
  overflowY: 'auto',
  background: '#fff',
  borderRight: '1px solid #efeee9',
  paddingBottom: 10,
}

const chapterButtonStyle: React.CSSProperties = {
  display: 'block',
  width: '100%',
  padding: '8px 14px',
  border: 'none',
  cursor: 'pointer',
  font: 'inherit',
  fontSize: 12.5,
  lineHeight: 1.35,
  textAlign: 'left',
}

const selectStyle: React.CSSProperties = {
  flexShrink: 0,
  height: 40,
  margin: '8px 10px',
  padding: '0 8px',
  border: '1px solid #e5e3dc',
  borderRadius: 8,
  background: '#fff',
  fontSize: 13,
  color: '#37352f',
}

const boardToggleStyle = (sidebar: boolean): React.CSSProperties => ({
  flexShrink: 0,
  border: 'none',
  background: '#fff',
  color: '#2f6db0',
  cursor: 'pointer',
  font: 'inherit',
  fontSize: 12.5,
  fontWeight: 600,
  ...(sidebar
    ? { writingMode: 'vertical-rl', padding: '14px 8px', borderLeft: '1px solid #efeee9' }
    : { padding: '9px 14px', borderTop: '1px solid #efeee9' }),
})
