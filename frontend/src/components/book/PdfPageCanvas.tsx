'use client'

import { useEffect, useRef, useState } from 'react'
import type { PDFDocumentLoadingTask, PDFPageProxy, PDFWorker, RenderTask } from 'pdfjs-dist'
import { getBookPagePDF } from '@/lib/api/client'

let worker: PDFWorker | null = null

interface Props {
  bookId: string
  chapterId: string
  page: number
  width: number
  onError: () => void
}

export default function PdfPageCanvas({ bookId, chapterId, page, width, onError }: Props) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const [loaded, setLoaded] = useState<PDFPageProxy | null>(null)
  const failed = useRef(onError)
  useEffect(() => { failed.current = onError }, [onError])

  useEffect(() => {
    let active = true
    let task: PDFDocumentLoadingTask | null = null
    ;(async () => {
      try {
        const file = await getBookPagePDF(bookId, chapterId, page)
        const pdfjs = await import('pdfjs-dist')
        pdfjs.GlobalWorkerOptions.workerSrc = new URL('pdfjs-dist/build/pdf.worker.min.mjs', import.meta.url).toString()
        if (!active) return
        if (!worker || worker.destroyed) worker = new pdfjs.PDFWorker()
        task = pdfjs.getDocument({ data: new Uint8Array(await file.arrayBuffer()), wasmUrl: '/pdfjs/wasm/', worker })
        const first = await (await task.promise).getPage(1)
        if (active) setLoaded(first)
      } catch (err) {
        console.error('page load', page, err)
        if (active) failed.current()
      }
    })()
    return () => {
      active = false
      task?.destroy()
      setLoaded(null)
    }
  }, [bookId, chapterId, page])

  useEffect(() => {
    const target = canvas.current
    if (!loaded || !target || width <= 0) return
    const base = loaded.getViewport({ scale: 1 })
    const ratio = Math.min(window.devicePixelRatio || 1, 2)
    const viewport = loaded.getViewport({ scale: (width / base.width) * ratio })
    const buffer = document.createElement('canvas')
    buffer.width = Math.floor(viewport.width)
    buffer.height = Math.floor(viewport.height)
    const context = buffer.getContext('2d')
    if (!context) return
    const task: RenderTask = loaded.render({ canvasContext: context, canvas: buffer, viewport })
    task.promise
      .then(() => {
        target.width = buffer.width
        target.height = buffer.height
        target.getContext('2d')?.drawImage(buffer, 0, 0)
        target.dataset.rendered = String(page)
      })
      .catch(() => {})
    return () => task.cancel()
  }, [loaded, width, page])

  return (
    <div style={{ position: 'relative', width: '100%' }}>
      <canvas ref={canvas} aria-label={`Chapter page ${page}`} style={{ display: 'block', width: '100%', height: 'auto' }} />
      {!loaded && <div style={{ padding: 24, textAlign: 'center', color: '#7a776f', fontSize: 13 }}>Loading page {page}…</div>}
    </div>
  )
}
