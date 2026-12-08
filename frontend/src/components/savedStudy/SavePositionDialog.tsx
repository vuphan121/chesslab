'use client'

import { useEffect, useState } from 'react'
import TagField from './TagField'
import { createSavedPosition, listSavedPositions } from '@/lib/api/client'
import { tagCounts, type TagCount } from '@/lib/savedStudy/tags'
import { useViewportWidth } from '@/hooks/useViewportWidth'
import { formatSavedDate, primaryButton, secondaryButton, sideToMove } from './shared'
import type { SavedPosition } from '@/lib/savedStudy/types'

interface Props {
  fen: string
  flipped: boolean
  onClose: () => void
  onSaved: (position: SavedPosition) => void
}

export default function SavePositionDialog({ fen, flipped, onClose, onSaved }: Props) {
  const [tags, setTags] = useState<string[]>([])
  const [note, setNote] = useState('')
  const [all, setAll] = useState<TagCount[]>([])
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [today] = useState(() => formatSavedDate(new Date().toISOString()))
  const phone = (useViewportWidth() ?? 1200) < 640

  useEffect(() => {
    let cancelled = false
    listSavedPositions()
      .then((res) => {
        if (!cancelled) setAll(tagCounts(res.positions))
      })
      .catch(() => {})
    return () => {
      cancelled = true
    }
  }, [])

  const save = async () => {
    if (saving) return
    setSaving(true)
    setError(null)
    try {
      onSaved(await createSavedPosition({ fen, tags, note: note.trim(), flipped }))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save the position.')
      setSaving(false)
    }
  }

  return (
    <div
      role="dialog"
      aria-label="Save position"
      onKeyDown={(e) => {
        if (e.key === 'Escape') onClose()
      }}
      style={{
        position: 'fixed',
        zIndex: 40,
        ...(phone ? { left: 0, right: 0, bottom: 0, borderRadius: '14px 14px 0 0' } : { top: 70, right: 16, width: 340, borderRadius: 12 }),
        maxHeight: 'calc(100dvh - 80px)',
        overflowY: 'auto',
        display: 'flex',
        flexDirection: 'column',
        gap: 12,
        padding: 16,
        paddingBottom: phone ? 'max(16px, env(safe-area-inset-bottom))' : 16,
        background: '#fff',
        borderTop: '3px solid #2f6db0',
        boxShadow: '0 10px 32px rgba(0,0,0,0.18), 0 0 0 1px rgba(0,0,0,0.06)',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 8 }}>
        <span style={{ fontSize: 15, fontWeight: 600 }}>Save position</span>
        <span style={{ marginLeft: 'auto', fontSize: 12, color: '#8a8780' }}>
          {today} · {sideToMove(fen)} to move
        </span>
      </div>
      <TagField value={tags} all={all} onChange={setTags} label="Find or create a tag" allowCreate autoFocus={!phone} />
      <textarea
        value={note}
        onChange={(e) => setNote(e.target.value)}
        rows={4}
        maxLength={10000}
        placeholder="Note (optional)"
        aria-label="Note"
        style={{ resize: 'vertical', padding: '8px 10px', border: '1px solid #d9d6cf', borderRadius: 8, fontSize: 13, lineHeight: 1.45, fontFamily: 'inherit', color: '#37352f' }}
      />
      {error && (
        <p role="alert" style={{ fontSize: 12, color: '#b34343' }}>
          {error}
        </p>
      )}
      <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
        <button type="button" className="tap" onClick={onClose} style={secondaryButton}>
          Cancel
        </button>
        <button type="button" className="tap" onClick={save} disabled={saving} style={{ ...primaryButton, opacity: saving ? 0.6 : 1 }}>
          {saving ? 'Saving…' : 'Save'}
        </button>
      </div>
    </div>
  )
}
