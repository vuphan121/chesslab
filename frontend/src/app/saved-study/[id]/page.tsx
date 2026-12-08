'use client'

import { use, useEffect, useState } from 'react'
import Link from 'next/link'
import TopBar from '@/components/layout/TopBar'
import StudyView from '@/components/savedStudy/StudyView'
import { secondaryButton } from '@/components/savedStudy/shared'
import { getSavedPosition, listSavedPositions } from '@/lib/api/client'
import { useSavedStudyAccess } from '@/lib/savedStudy/access'
import { tagCounts, type TagCount } from '@/lib/savedStudy/tags'
import type { SavedPosition } from '@/lib/savedStudy/types'

export default function SavedPositionPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params)
  const allowed = useSavedStudyAccess()
  const [loaded, setLoaded] = useState<{ id: string; position?: SavedPosition; error?: string } | null>(null)
  const [counts, setCounts] = useState<TagCount[]>([])

  useEffect(() => {
    if (!allowed) return
    let cancelled = false
    getSavedPosition(Number(id))
      .then((position) => {
        if (!cancelled) setLoaded({ id, position })
      })
      .catch((err) => {
        if (!cancelled) setLoaded({ id, error: err instanceof Error ? err.message : 'Could not load this position.' })
      })
    listSavedPositions()
      .then((res) => {
        if (!cancelled) setCounts(tagCounts(res.positions))
      })
      .catch(() => {})
    return () => {
      cancelled = true
    }
  }, [allowed, id])

  const current = loaded?.id === id ? loaded : null

  return (
    <main style={{ background: '#e8e8e6', minHeight: '100dvh' }} className="pb-6">
      <TopBar />
      {allowed && current?.position ? (
        <StudyView key={current.position.id} position={current.position} allTags={counts} />
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 12, marginTop: 40 }}>
          <p style={{ fontSize: 14, color: '#6a675f' }}>{!allowed ? 'This page is not available.' : (current?.error ?? 'Loading…')}</p>
          {allowed && current?.error && (
            <Link href="/saved-study" style={secondaryButton}>
              All positions
            </Link>
          )}
        </div>
      )}
    </main>
  )
}
