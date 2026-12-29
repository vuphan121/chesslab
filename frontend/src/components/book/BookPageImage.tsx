'use client'

import { useEffect, useRef, useState, type ReactNode } from 'react'
import PdfPageCanvas from './PdfPageCanvas'
import { getBookPageManifest } from '@/lib/api/client'

const MIN_ZOOM = 1
const MAX_ZOOM = 3
const ZOOM_STEP = 0.25

interface Props {
  bookId: string
  chapterId: string
  page: number
  homeLabel: string
  fallback: ReactNode
}

export default function BookPageImage({ bookId, chapterId, page: exercisePage, homeLabel, fallback }: Props) {
  const [page, setPage] = useState(exercisePage)
  const [draft, setDraft] = useState(String(exercisePage))
  const [total, setTotal] = useState<number | null>(null)
  const [failed, setFailed] = useState(false)
  const [width, setWidth] = useState(0)
  const [zoom, setZoom] = useState(1)
  const scroller = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let active = true
    getBookPageManifest(bookId, chapterId)
      .then((manifest) => { if (active) setTotal(manifest.pages) })
      .catch(() => { if (active) setFailed(true) })
    return () => { active = false }
  }, [bookId, chapterId])

  useEffect(() => {
    const el = scroller.current
    if (!el) return
    const measure = () => setWidth(el.clientWidth)
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(el)
    return () => observer.disconnect()
  }, [failed])

  const show = (n: number) => {
    const target = Math.min(total ?? n, Math.max(1, n))
    setPage(target)
    setDraft(String(target))
    if (scroller.current) scroller.current.scrollTop = 0
  }

  const submitDraft = () => {
    const parsed = Number.parseInt(draft, 10)
    if (Number.isFinite(parsed) && parsed !== page) show(parsed)
    else setDraft(String(page))
  }

  if (failed) return fallback

  return (
    <section style={{ height: '100%', minHeight: 0, display: 'flex', flexDirection: 'column', background: '#fff', borderRadius: 11, boxShadow: '0 1px 3px rgba(0,0,0,0.06), inset 0 0 0 1px rgba(0,0,0,0.05)', overflow: 'hidden' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', padding: '8px 14px', borderBottom: '1px solid #efeee9' }}>
        <div style={{ flex: 1, minWidth: 90 }}>
          <div className="lbl" style={{ color: '#b4b1a8' }}>Chapter page</div>
          {page !== exercisePage && (
            <button type="button" onClick={() => show(exercisePage)} style={linkStyle}>{homeLabel}</button>
          )}
        </div>
        <button type="button" style={buttonStyle} disabled={page <= 1} onClick={() => show(page - 1)} aria-label="Previous page">‹</button>
        <form onSubmit={(event) => { event.preventDefault(); submitDraft() }} style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
          <input value={draft} inputMode="numeric" aria-label="Page number" onChange={(event) => setDraft(event.target.value)} onBlur={submitDraft} style={{ width: 48, padding: '4px 5px', border: '1px solid #dedbd3', borderRadius: 5, fontSize: 13, textAlign: 'center' }} />
          <span style={{ fontSize: 12, color: '#77746c' }}>/ {total ?? '…'}</span>
        </form>
        <button type="button" style={buttonStyle} disabled={total === null || page >= total} onClick={() => show(page + 1)} aria-label="Next page">›</button>
        <button type="button" style={buttonStyle} disabled={zoom <= MIN_ZOOM} onClick={() => setZoom((z) => Math.max(MIN_ZOOM, z - ZOOM_STEP))} aria-label="Zoom out">−</button>
        <button type="button" style={buttonStyle} disabled={zoom >= MAX_ZOOM} onClick={() => setZoom((z) => Math.min(MAX_ZOOM, z + ZOOM_STEP))} aria-label="Zoom in">+</button>
      </div>
      <div ref={scroller} style={{ flex: 1, minHeight: 0, overflow: 'auto', WebkitOverflowScrolling: 'touch' }}>
        <div style={{ width: `${zoom * 100}%` }}>
          <PdfPageCanvas key={page} bookId={bookId} chapterId={chapterId} page={page} width={width * zoom} onError={() => setFailed(true)} />
        </div>
      </div>
    </section>
  )
}

const buttonStyle: React.CSSProperties = {
  border: '1px solid #d7e7f6',
  background: '#f2f8fd',
  borderRadius: 6,
  color: '#2f6db0',
  fontSize: 15,
  fontWeight: 600,
  minWidth: 32,
  height: 30,
  cursor: 'pointer',
}

const linkStyle: React.CSSProperties = {
  display: 'block',
  marginTop: 3,
  padding: 0,
  border: 'none',
  background: 'none',
  color: '#2f6db0',
  font: 'inherit',
  fontSize: 11,
  cursor: 'pointer',
}
