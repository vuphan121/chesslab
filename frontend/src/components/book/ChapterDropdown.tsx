'use client'

import { useEffect, useRef, useState } from 'react'
import type { FlatItem } from '@/hooks/useBookStudySession'
import { exerciseNumber, gameTitle } from '@/lib/books/itemLabel'

interface Props {
  items: FlatItem[]
  startIndex: number
  activeItemId: string
  completedItemIds: Set<string>
  busy: boolean
  onSelect: (globalIndex: number) => void
}

export default function ChapterDropdown({ items, startIndex, activeItemId, completedItemIds, busy, onSelect }: Props) {
  const [open, setOpen] = useState(false)
  const rootRef = useRef<HTMLDivElement>(null)
  const listRef = useRef<HTMLDivElement>(null)
  const activeRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (!open) return
    const list = listRef.current
    const row = activeRef.current
    if (list && row) list.scrollTop = row.offsetTop - list.clientHeight / 2 + row.clientHeight / 2
    const close = (event: PointerEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false)
    }
    const escape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false)
    }
    window.addEventListener('pointerdown', close)
    window.addEventListener('keydown', escape)
    return () => {
      window.removeEventListener('pointerdown', close)
      window.removeEventListener('keydown', escape)
    }
  }, [open])

  let lessons = 0
  const rows = items.map((flat, index) => {
    const isPuzzle = flat.item.type === 'puzzle'
    if (!isPuzzle) lessons++
    const number = isPuzzle ? exerciseNumber(flat.item) ?? index + 1 : lessons
    const label = isPuzzle ? `Exercise ${number}` : gameTitle(flat.item.prompt)
    return { id: flat.item.id, index, isPuzzle, number, label }
  })
  const activeIndex = Math.max(0, rows.findIndex((row) => row.id === activeItemId))
  const active = rows[activeIndex]
  const completedCount = items.filter((flat) => completedItemIds.has(flat.item.id)).length

  const select = (index: number) => {
    setOpen(false)
    onSelect(startIndex + index)
  }

  return (
    <div ref={rootRef} style={{ position: 'relative', background: '#fff', borderRadius: 11, boxShadow: '0 1px 3px rgba(0,0,0,0.06), inset 0 0 0 1px rgba(0,0,0,0.05)', padding: '14px 12px 12px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 8 }}>
        <div className="lbl" style={{ color: '#b4b1a8' }}>Chapter progress</div>
        <span className="mono" style={{ fontSize: 11, color: '#4d8760' }}>{completedCount}/{items.length}</span>
      </div>
      <div style={{ height: 4, background: '#edf0eb', borderRadius: 4, overflow: 'hidden', margin: '8px 0 10px' }}>
        <div style={{ width: `${items.length ? (completedCount / items.length) * 100 : 0}%`, height: '100%', background: '#54ad72', transition: 'width 160ms ease' }} />
      </div>
      <button onClick={() => setOpen((value) => !value)} aria-expanded={open} style={{ display: 'flex', alignItems: 'center', gap: 8, width: '100%', textAlign: 'left', padding: '8px 9px', borderRadius: 8, border: '1px solid #d6e3f2', background: '#f2f8fd', color: '#2f6db0', fontSize: 12, fontWeight: 600, cursor: 'pointer' }}>
        <span className="mono" style={{ ...badge, color: '#fff', background: '#4a90d9' }}>{active?.number}</span>
        <span title={items[activeIndex]?.item.prompt} style={ellipsis}>{active?.label}</span>
        <span aria-hidden="true" style={{ fontSize: 10 }}>{open ? '▲' : '▼'}</span>
      </button>
      {open && (
        <div ref={listRef} style={{ position: 'absolute', top: 'calc(100% + 4px)', left: 0, width: 'max(100%, 240px)', maxHeight: 'min(440px, 60vh)', overflowY: 'auto', overscrollBehavior: 'contain', background: '#fff', borderRadius: 9, border: '1px solid #dcdad4', boxShadow: '0 8px 24px rgba(0,0,0,0.12)', padding: 5, zIndex: 40 }}>
          {rows.map((row) => {
            const current = row.id === activeItemId
            const heading = row.index === 0 || rows[row.index - 1].isPuzzle !== row.isPuzzle
            return (
              <div key={row.id}>
                {heading && <div className="lbl" style={{ color: '#b4b1a8', padding: '7px 8px 4px' }}>{row.isPuzzle ? 'Exercises' : 'Lessons'}</div>}
                <button ref={current ? activeRef : undefined} onClick={() => select(row.index)} disabled={busy} aria-current={current || undefined} style={{ display: 'flex', alignItems: 'center', gap: 8, width: '100%', textAlign: 'left', padding: '6px 8px', borderRadius: 7, border: 'none', background: current ? '#f2f8fd' : 'transparent', cursor: busy ? 'default' : 'pointer' }}>
                  <span className="mono" style={{ ...badge, color: current ? '#fff' : row.isPuzzle ? '#8a5a1c' : '#2f6db0', background: current ? '#4a90d9' : row.isPuzzle ? '#fdf3e4' : '#ecf3fb' }}>{row.number}</span>
                  <span title={items[row.index].item.prompt} style={{ ...ellipsis, fontSize: 12, color: current ? '#2f6db0' : '#37352f', fontWeight: current ? 600 : 500 }}>{row.label}</span>
                  {completedItemIds.has(row.id) && <span aria-label="Completed" title="Completed" style={{ color: '#2f9e5b', fontSize: 15, fontWeight: 700 }}>✓</span>}
                </button>
              </div>
            )
          })}
        </div>
      )}
      <div style={{ display: 'flex', gap: 6, marginTop: 8 }}>
        <button onClick={() => select(activeIndex - 1)} disabled={busy || activeIndex === 0} style={{ ...step, opacity: activeIndex === 0 ? 0.45 : 1 }}>‹ Prev</button>
        <button onClick={() => select(activeIndex + 1)} disabled={busy || activeIndex === rows.length - 1} style={{ ...step, opacity: activeIndex === rows.length - 1 ? 0.45 : 1 }}>Next ›</button>
      </div>
    </div>
  )
}

const badge: React.CSSProperties = { flexShrink: 0, minWidth: 20, height: 20, padding: '0 3px', borderRadius: 5, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 11, fontWeight: 700 }
const ellipsis: React.CSSProperties = { flex: 1, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }
const step: React.CSSProperties = { flex: 1, padding: '6px 0', borderRadius: 7, border: '1px solid #e3e2de', background: '#fff', color: '#55524b', fontSize: 12, fontWeight: 600, cursor: 'pointer' }
