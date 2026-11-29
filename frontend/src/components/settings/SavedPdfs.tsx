'use client'

import { useEffect, useState } from 'react'
import { clearPdfCache, getPdfCacheUsage, type PdfCacheUsage } from '@/lib/books/pdfCache'

function describe({ files, bytes }: PdfCacheUsage) {
  if (files === 0) return 'No PDFs are saved on this device.'
  const size = bytes / 1e6
  return `${files} ${files === 1 ? 'PDF' : 'PDFs'} saved on this device (${size < 10 ? size.toFixed(1) : Math.round(size)} MB).`
}

export default function SavedPdfs() {
  const [usage, setUsage] = useState<PdfCacheUsage | null>(null)
  const [clearing, setClearing] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    getPdfCacheUsage()
      .then((value) => { if (active) setUsage(value) })
      .catch(() => { if (active) setError('Could not read saved PDFs.') })
    return () => { active = false }
  }, [])

  const clear = async () => {
    setClearing(true)
    setError('')
    try {
      await clearPdfCache()
      setUsage(await getPdfCacheUsage())
    } catch {
      setError('Could not clear saved PDFs. Please try again.')
    } finally {
      setClearing(false)
    }
  }

  return (
    <div style={{ marginTop: 10, paddingTop: 20, borderTop: '1px solid #eeece6' }}>
      <p aria-live="polite" style={{ fontSize: 13, color: error ? '#b3483f' : '#77736b', marginBottom: 12, lineHeight: 1.55 }}>
        {error || (usage ? `${describe(usage)} Opened PDFs are kept for up to 1 day so they do not download again.` : 'Checking saved PDFs…')}
      </p>
      <button
        type="button"
        onClick={clear}
        disabled={clearing || !usage || usage.files === 0}
        style={{
          fontSize: 14,
          fontWeight: 700,
          color: '#1c1b18',
          background: '#fff',
          border: '1px solid #1c1b18',
          borderRadius: 999,
          padding: '12px 24px',
          cursor: clearing || !usage || usage.files === 0 ? 'default' : 'pointer',
          opacity: clearing || !usage || usage.files === 0 ? 0.45 : 1,
        }}
      >
        {clearing ? 'Clearing…' : 'Clear saved PDFs'}
      </button>
    </div>
  )
}
