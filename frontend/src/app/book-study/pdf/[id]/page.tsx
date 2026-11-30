'use client'

import { use } from 'react'
import TopBar from '@/components/layout/TopBar'
import ChapterPdfReader from '@/components/book/ChapterPdfReader'

export default function PdfBookPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params)

  return (
    <main style={{ height: '100dvh', display: 'flex', flexDirection: 'column', background: '#e8e8e6' }}>
      <TopBar right={<span />} />
      <ChapterPdfReader key={id} bookId={id} />
    </main>
  )
}
