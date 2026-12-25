import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { MAX_AGE_MS, MAX_ATTEMPTS, RETRY_DELAY_MS, REVALIDATE_TIMEOUT_MS,clearPdfCache, fetchPdfWithCache, getPdfCacheUsage, pruneExpiredPdfs, type PdfLoader } from './pdfCache'

const URL = 'https://api.test/book.pdf'

function fakeCaches() {
  const entries = new Map<string, Response>()
  const cache = {
    match: async (key: string) => entries.get(key)?.clone(),
    put: async (key: string, value: Response) => { entries.set(key, value) },
    delete: async (key: string) => entries.delete(key),
    keys: async () => [...entries.keys()],
  }
  return { entries, open: async () => cache, delete: async () => { entries.clear(); return true } }
}

const pdf = (body: string, etag?: string): PdfLoader => async () => new Response(body, { headers: etag ? { ETag: etag } : {} })
const status = (code: number): PdfLoader => async () => new Response(code === 304 ? null : 'failed', { status: code })
const text = async (load: PdfLoader) => (await fetchPdfWithCache(URL, load)).text()

describe('fetchPdfWithCache', () => {
  beforeEach(() => { vi.stubGlobal('caches', fakeCaches()) })
  afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers() })

  it('saves a tagged PDF and reuses it when the server says it is unchanged', async () => {
    expect(await text(pdf('first', '"v1"'))).toBe('first')
    const load = vi.fn<PdfLoader>(status(304))
    expect(await text(load)).toBe('first')
    expect(load.mock.calls[0][0]).toEqual({ 'If-None-Match': '"v1"' })
    expect(await getPdfCacheUsage()).toEqual({ files: 1, bytes: 5 })
  })

  it('replaces the saved copy when the file changed', async () => {
    await text(pdf('first', '"v1"'))
    expect(await text(pdf('second!', '"v2"'))).toBe('second!')
    expect(await text(status(304))).toBe('second!')
    expect(await getPdfCacheUsage()).toEqual({ files: 1, bytes: 7 })
  })

  it('does not save a PDF without a version tag', async () => {
    await text(pdf('untagged'))
    expect(await getPdfCacheUsage()).toEqual({ files: 0, bytes: 0 })
  })

  it('uses the saved copy when offline or the server fails', async () => {
    await text(pdf('saved', '"v1"'))
    expect(await text(async () => { throw new TypeError('offline') })).toBe('saved')
    expect(await text(status(502))).toBe('saved')
  })

  it('uses the saved copy when the version check is too slow', async () => {
    await text(pdf('saved', '"v1"'))
    vi.useFakeTimers()
    const slow = fetchPdfWithCache(URL, (_, signal) => new Promise((_, reject) => signal.addEventListener('abort', () => reject(new Error('aborted')))))
    await vi.advanceTimersByTimeAsync(REVALIDATE_TIMEOUT_MS)
    expect(await (await slow).text()).toBe('saved')
  })

  it('does not hide sign-in errors and drops removed files', async () => {
    await text(pdf('saved', '"v1"'))
    await expect(text(status(401))).rejects.toThrow('failed')
    await expect(text(status(404))).rejects.toThrow('failed')
    expect(await getPdfCacheUsage()).toEqual({ files: 0, bytes: 0 })
  })

  it('throws when nothing is saved and the request fails', async () => {
    await expect(text(status(502))).rejects.toThrow('failed')
  })

  it('retries network errors when nothing is saved', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout'] })
    let calls = 0
    const load = vi.fn<PdfLoader>(async (headers, signal) => {
      if (++calls < 3) throw new TypeError('Failed to fetch')
      return pdf('late')(headers, signal)
    })
    const pending = fetchPdfWithCache(URL, load)
    await vi.advanceTimersByTimeAsync(RETRY_DELAY_MS * 2)
    expect(await (await pending).text()).toBe('late')
    expect(load).toHaveBeenCalledTimes(3)
  })

  it('gives up after the last attempt', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout'] })
    const load = vi.fn<PdfLoader>(async () => { throw new TypeError('Failed to fetch') })
    const result = expect(fetchPdfWithCache(URL, load)).rejects.toThrow('Failed to fetch')
    await vi.advanceTimersByTimeAsync(RETRY_DELAY_MS * MAX_ATTEMPTS)
    await result
    expect(load).toHaveBeenCalledTimes(MAX_ATTEMPTS)
  })

  it('still loads PDFs without Cache Storage', async () => {
    vi.stubGlobal('caches', undefined)
    expect(await text(pdf('plain', '"v1"'))).toBe('plain')
  })

  it('keeps a copy for at most one day, even when the server keeps saying it is unchanged', async () => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(0)
    await text(pdf('first', '"v1"'))
    vi.setSystemTime(MAX_AGE_MS - 1)
    expect(await text(status(304))).toBe('first')
    vi.setSystemTime(MAX_AGE_MS)
    const load = vi.fn<PdfLoader>(pdf('again', '"v1"'))
    expect(await text(load)).toBe('again')
    expect(load.mock.calls[0][0]).toEqual({})
  })

  it('does not fall back to an expired copy', async () => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(0)
    await text(pdf('old', '"v1"'))
    vi.setSystemTime(MAX_AGE_MS)
    await expect(text(status(502))).rejects.toThrow('failed')
  })

  it('removes only expired copies when pruning', async () => {
    const store = fakeCaches()
    vi.stubGlobal('caches', store)
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(0)
    await text(pdf('old', '"v1"'))
    vi.setSystemTime(MAX_AGE_MS / 2)
    await fetchPdfWithCache('https://api.test/new.pdf', pdf('new', '"v1"'))
    store.entries.set('https://api.test/undated.pdf', new Response('undated'))
    vi.setSystemTime(MAX_AGE_MS)
    await pruneExpiredPdfs()
    expect([...store.entries.keys()]).toEqual(['https://api.test/new.pdf'])
  })

  it('clears saved PDFs', async () => {
    await text(pdf('saved', '"v1"'))
    await clearPdfCache()
    expect(await getPdfCacheUsage()).toEqual({ files: 0, bytes: 0 })
  })
})
