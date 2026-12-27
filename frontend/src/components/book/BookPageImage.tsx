'use client'

import { useEffect, useState, type ReactNode } from 'react'
import { getBookPageImage } from '@/lib/api/client'

interface Props {
  bookId: string
  chapterId: string
  page: number
  fallback: ReactNode
}

export default function BookPageImage({ bookId, chapterId, page, fallback }: Props) {
  const [url, setUrl] = useState<string | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let active = true
    let objectURL: string | null = null
    getBookPageImage(bookId, chapterId, page)
      .then((image) => {
        if (!active) return
        objectURL = URL.createObjectURL(image)
        setUrl(objectURL)
      })
      .catch(() => {
        if (active) setFailed(true)
      })
    return () => {
      active = false
      if (objectURL) URL.revokeObjectURL(objectURL)
    }
  }, [bookId, chapterId, page])

  if (failed) return fallback

  return (
    <section style={{ height: '100%', minHeight: 0, display: 'flex', flexDirection: 'column', background: '#fff', borderRadius: 11, boxShadow: '0 1px 3px rgba(0,0,0,0.06), inset 0 0 0 1px rgba(0,0,0,0.05)', overflow: 'hidden' }}>
      <div style={{ padding: '12px 14px', borderBottom: '1px solid #efeee9' }}>
        <div className="lbl" style={{ color: '#b4b1a8' }}>Exercise page</div>
        <div style={{ fontSize: 11, color: '#8b887f', marginTop: 3 }}>Page {page} of the chapter</div>
      </div>
      {url ? (
        <div style={{ flex: 1, minHeight: 0, overflow: 'auto', WebkitOverflowScrolling: 'touch' }}>
          <img src={url} alt={`Chapter page ${page}`} style={{ display: 'block', width: '100%', height: 'auto' }} />
        </div>
      ) : (
        <div style={{ flex: 1, minHeight: 0, display: 'grid', placeItems: 'center', padding: 24, textAlign: 'center', color: '#7a776f', fontSize: 13 }}>Loading this page…</div>
      )}
    </section>
  )
}
