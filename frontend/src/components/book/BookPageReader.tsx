'use client'

import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { getBookPageImage, getBookPageManifest, type BookPageManifest } from '@/lib/api/client'

const PAGE_GAP = 10
const MAX_PAGE_WIDTH = 900
const MIN_ZOOM = 1
const MAX_ZOOM = 3
const ZOOM_STEP = 0.25
const AHEAD_PX = 400
const KEEP_PAGES = 3
const SETTLE_MS = 200

const withoutPages = new Set<string>()

interface Props {
  bookId: string
  chapterId: string
  title: string
  startPage: number
  targetKey: string
  fallback: ReactNode
  onPageChange?: (page: number) => void
}

export default function BookPageReader(props: Props) {
  const { bookId, chapterId } = props
  const key = `${bookId}/${chapterId}`
  const [manifest, setManifest] = useState<BookPageManifest | null | undefined>(() => (withoutPages.has(key) ? null : undefined))

  useEffect(() => {
    if (withoutPages.has(key)) return
    let active = true
    getBookPageManifest(bookId, chapterId)
      .then((found) => { if (active) setManifest(found) })
      .catch((err: unknown) => {
        if (err instanceof Error && err.message.includes('not available')) withoutPages.add(key)
        if (active) setManifest(null)
      })
    return () => { active = false }
  }, [bookId, chapterId, key])

  if (manifest === null) return props.fallback
  if (manifest === undefined) return <div style={messageStyle}>Loading…</div>
  return <Pages {...props} manifest={manifest} />
}

function Pages({ bookId, chapterId, title, startPage, targetKey, onPageChange, manifest }: Props & { manifest: BookPageManifest }) {
  const total = manifest.pages
  const clampPage = useCallback((n: number) => Math.min(total, Math.max(1, n)), [total])
  const [page, setPage] = useState(() => clampPage(startPage))
  const [draft, setDraft] = useState(() => String(clampPage(startPage)))
  const [zoom, setZoom] = useState(1)
  const [width, setWidth] = useState(0)
  const [wanted, setWanted] = useState<Set<number>>(() => new Set())
  const scroller = useRef<HTMLDivElement>(null)
  const pageRef = useRef(page)
  const moved = useRef(false)
  const settle = useRef<number | undefined>(undefined)

  useEffect(() => {
    const el = scroller.current
    if (!el) return
    const measure = () => setWidth(el.clientWidth)
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  const pageWidth = Math.max(0, Math.min(width - 16, MAX_PAGE_WIDTH) * zoom)
  const pageHeight = pageWidth * manifest.aspect
  const stride = pageHeight + PAGE_GAP

  const load = useCallback(() => {
    const el = scroller.current
    if (!el || pageWidth === 0) return
    const margin = moved.current ? AHEAD_PX : 0
    const first = clampPage(Math.floor((el.scrollTop - margin) / stride) + 1)
    const last = clampPage(Math.floor((el.scrollTop + el.clientHeight + margin - 24) / stride) + 1)
    setWanted((previous) => {
      const next = new Set([...previous].filter((n) => n >= first - KEEP_PAGES && n <= last + KEEP_PAGES))
      for (let n = first; n <= last; n++) next.add(n)
      return next
    })
  }, [clampPage, pageWidth, stride])

  const loadSoon = useCallback(() => {
    window.clearTimeout(settle.current)
    settle.current = window.setTimeout(load, SETTLE_MS)
  }, [load])

  useEffect(() => () => window.clearTimeout(settle.current), [])

  const show = useCallback((n: number) => {
    const target = clampPage(n)
    pageRef.current = target
    setPage(target)
    setDraft(String(target))
    if (scroller.current) scroller.current.scrollTop = (target - 1) * stride
    loadSoon()
  }, [clampPage, stride, loadSoon])

  useEffect(() => {
    const el = scroller.current
    if (!el || pageWidth === 0) return
    el.scrollTop = (pageRef.current - 1) * stride
    loadSoon()
  }, [pageWidth, stride, loadSoon])

  const jumpedFor = useRef(targetKey)
  useEffect(() => {
    if (jumpedFor.current === targetKey) return
    jumpedFor.current = targetKey
    moved.current = false
    show(startPage)
  }, [targetKey, startPage, show])

  useEffect(() => {
    if (!onPageChange) return
    const timer = window.setTimeout(() => onPageChange(page), 400)
    return () => window.clearTimeout(timer)
  }, [page, onPageChange])

  const onScroll = () => {
    const el = scroller.current
    if (!el || pageWidth === 0) return
    const n = clampPage(Math.round(el.scrollTop / stride) + 1)
    if (n !== pageRef.current) {
      pageRef.current = n
      setPage(n)
      setDraft(String(n))
    }
    loadSoon()
  }

  const markMoved = () => { moved.current = true }

  const submitDraft = () => {
    const parsed = Number.parseInt(draft, 10)
    if (Number.isFinite(parsed) && parsed !== page) show(parsed)
    else setDraft(String(page))
  }

  return (
    <section style={{ flex: 1, height: '100%', minHeight: 0, display: 'flex', flexDirection: 'column', background: '#e8e8e6', borderRadius: 11, overflow: 'hidden' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', padding: '8px 14px', background: '#fff', borderBottom: '1px solid #efeee9' }}>
        <span style={{ flex: 1, minWidth: 70, fontSize: 13, fontWeight: 600, color: '#37352f', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{title}</span>
        <button type="button" style={buttonStyle} disabled={page <= 1} onClick={() => show(page - 1)} aria-label="Previous page">‹</button>
        <form onSubmit={(event) => { event.preventDefault(); submitDraft() }} style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
          <input value={draft} inputMode="numeric" aria-label="Page number" onChange={(event) => setDraft(event.target.value)} onBlur={submitDraft} style={{ width: 48, padding: '4px 5px', border: '1px solid #dedbd3', borderRadius: 5, fontSize: 13, textAlign: 'center' }} />
          <span style={{ fontSize: 12, color: '#77746c' }}>/ {total}</span>
        </form>
        <button type="button" style={buttonStyle} disabled={page >= total} onClick={() => show(page + 1)} aria-label="Next page">›</button>
        <button type="button" style={buttonStyle} disabled={zoom <= MIN_ZOOM} onClick={() => setZoom((z) => Math.max(MIN_ZOOM, z - ZOOM_STEP))} aria-label="Zoom out">−</button>
        <button type="button" style={buttonStyle} disabled={zoom >= MAX_ZOOM} onClick={() => setZoom((z) => Math.min(MAX_ZOOM, z + ZOOM_STEP))} aria-label="Zoom in">+</button>
      </div>
      <div ref={scroller} onScroll={onScroll} onWheel={markMoved} onTouchStart={markMoved} onPointerDown={markMoved} style={{ flex: 1, minHeight: 0, overflow: 'auto', WebkitOverflowScrolling: 'touch' }}>
        <div style={{ width: pageWidth + 16, margin: '0 auto', padding: '0 8px', boxSizing: 'border-box' }}>
          {Array.from({ length: total }, (_, i) => (
            <div key={i} style={{ width: pageWidth, height: pageHeight, marginBottom: PAGE_GAP, background: '#fff', boxShadow: '0 1px 3px rgba(0,0,0,0.12)', overflow: 'hidden' }}>
              {wanted.has(i + 1) && <PageImage bookId={bookId} chapterId={chapterId} page={i + 1} />}
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}

function PageImage({ bookId, chapterId, page }: { bookId: string; chapterId: string; page: number }) {
  const [url, setUrl] = useState<string | null>(null)
  const [error, setError] = useState(false)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let active = true
    let objectURL: string | null = null
    getBookPageImage(bookId, chapterId, page)
      .then((image) => {
        if (!active) return
        objectURL = URL.createObjectURL(image)
        setUrl(objectURL)
      })
      .catch(() => { if (active) setError(true) })
    return () => {
      active = false
      if (objectURL) URL.revokeObjectURL(objectURL)
    }
  }, [bookId, chapterId, page, attempt])

  if (url) return <img src={url} alt={`Chapter page ${page}`} style={{ display: 'block', width: '100%', height: '100%', objectFit: 'contain' }} />
  return (
    <div style={{ ...messageStyle, height: '100%' }}>
      {error ? <button type="button" style={buttonStyle} onClick={() => { setError(false); setAttempt((n) => n + 1) }}>Retry page {page}</button> : `Loading page ${page}…`}
    </div>
  )
}

const messageStyle: React.CSSProperties = {
  flex: 1,
  height: '100%',
  display: 'grid',
  placeItems: 'center',
  padding: 24,
  textAlign: 'center',
  color: '#7a776f',
  fontSize: 13,
}

const buttonStyle: React.CSSProperties = {
  border: '1px solid #d7e7f6',
  background: '#f2f8fd',
  borderRadius: 6,
  color: '#2f6db0',
  fontSize: 13,
  fontWeight: 600,
  minWidth: 32,
  height: 30,
  cursor: 'pointer',
}
