'use client'

import { useCallback, useEffect, useMemo, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import TopBar from '@/components/layout/TopBar'
import MiniBoard from '@/components/analysis/MiniBoard'
import BoardEditor from '@/components/analysis/BoardEditor'
import TagField from '@/components/savedStudy/TagField'
import SavePositionDialog from '@/components/savedStudy/SavePositionDialog'
import { LIBRARY_ORDER_KEY, TagPill, formatSavedDate, primaryButton, sideToMove } from '@/components/savedStudy/shared'
import { listSavedPositions } from '@/lib/api/client'
import { START_FEN } from '@/lib/chess/localGame'
import { useSavedStudyAccess } from '@/lib/savedStudy/access'
import { tagCounts, withAllTags } from '@/lib/savedStudy/tags'
import type { SavedPositionSummary } from '@/lib/savedStudy/types'
import { useViewportWidth } from '@/hooks/useViewportWidth'

export default function SavedStudyPage() {
  const allowed = useSavedStudyAccess()
  const router = useRouter()
  const phone = (useViewportWidth() ?? 1200) < 640
  const [positions, setPositions] = useState<SavedPositionSummary[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [selected, setSelected] = useState<string[]>([])
  const [editing, setEditing] = useState(false)
  const [newFen, setNewFen] = useState<string | null>(null)

  const load = useCallback(() => {
    listSavedPositions()
      .then((res) => {
        setPositions(res.positions)
        setError(null)
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not load your positions.'))
  }, [])

  useEffect(() => {
    if (allowed) load()
  }, [allowed, load])

  const counts = useMemo(() => tagCounts(positions ?? []), [positions])
  const shown = useMemo(() => withAllTags(positions ?? [], selected), [positions, selected])

  useEffect(() => {
    if (!positions) return
    try {
      sessionStorage.setItem(LIBRARY_ORDER_KEY, JSON.stringify(shown.map((p) => p.id)))
    } catch {}
  }, [positions, shown])

  const page = { background: '#e8e8e6', minHeight: '100dvh' }

  if (!allowed) {
    return (
      <main style={page}>
        <TopBar />
        <p style={{ textAlign: 'center', marginTop: 40, fontSize: 14, color: '#6a675f' }}>This page is not available.</p>
      </main>
    )
  }

  if (editing) {
    return (
      <main style={page} className="pb-6">
        <TopBar />
        <BoardEditor
          initialFen={newFen ?? START_FEN}
          error={null}
          applyLabel="Use this position"
          onCancel={() => {
            setEditing(false)
            setNewFen(null)
          }}
          onApply={(fen) => {
            setNewFen(fen)
            setEditing(false)
          }}
        />
      </main>
    )
  }

  return (
    <main style={page} className="pb-10">
      <TopBar />
      <div style={{ maxWidth: 940, margin: '0 auto', padding: '20px 12px', display: 'flex', flexDirection: 'column', gap: 14 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <h1 className="serif" style={{ fontSize: 24, fontWeight: 400 }}>
            Saved Study
          </h1>
          {positions && (
            <span style={{ fontSize: 13, color: '#6a675f' }}>
              {shown.length} {shown.length === 1 ? 'position' : 'positions'}
            </span>
          )}
          <button className="tap" onClick={() => setEditing(true)} style={{ ...primaryButton, marginLeft: 'auto' }}>
            + Add position
          </button>
        </div>

        <TagField value={selected} all={counts} onChange={setSelected} label="Filter by tag" floating />

        {error && (
          <p role="alert" style={{ fontSize: 13, color: '#b34343' }}>
            {error}{' '}
            <button onClick={load} style={{ border: 'none', background: 'none', color: '#2f6db0', fontWeight: 600, cursor: 'pointer' }}>
              Retry
            </button>
          </p>
        )}
        {!positions && !error && <p style={{ fontSize: 14, color: '#8a8780' }}>Loading…</p>}
        {positions && positions.length === 0 && (
          <p style={{ fontSize: 14, color: '#6a675f' }}>
            Nothing saved yet. Use the bookmark button on the Analysis Board, or add a position here.
          </p>
        )}
        {positions && positions.length > 0 && shown.length === 0 && (
          <p style={{ fontSize: 13, color: '#6a675f' }}>No position has all of those tags.</p>
        )}

        <div style={{ display: 'grid', gap: 12, gridTemplateColumns: phone ? '1fr' : 'repeat(auto-fill, minmax(282px, 1fr))' }}>
          {shown.map((position) => (
            <Link
              key={position.id}
              href={`/saved-study/${position.id}`}
              style={{ display: 'flex', flexDirection: phone ? 'row' : 'column', gap: 10, padding: phone ? 10 : 14, background: '#fbfaf7', border: '1px solid #eae8e2', borderRadius: 12, textDecoration: 'none', color: '#1c1b18' }}
            >
              <div style={{ alignSelf: phone ? 'flex-start' : 'center', flexShrink: 0 }}>
                <MiniBoard fen={position.fen} squareSize={phone ? 13 : 31} flipped={position.flipped} />
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8, minWidth: 0 }}>
                {position.tags.length > 0 && (
                  <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                    {position.tags.map((tag) => (
                      <TagPill key={tag} name={tag} />
                    ))}
                  </div>
                )}
                <span style={{ fontSize: 12, color: '#6a675f' }}>
                  {formatSavedDate(position.createdAt)} · {sideToMove(position.fen)} to move
                </span>
              </div>
            </Link>
          ))}
        </div>
      </div>

      {newFen && (
        <SavePositionDialog
          fen={newFen}
          flipped={newFen.split(' ')[1] === 'b'}
          onClose={() => setNewFen(null)}
          onSaved={(position) => router.push(`/saved-study/${position.id}`)}
        />
      )}
    </main>
  )
}
