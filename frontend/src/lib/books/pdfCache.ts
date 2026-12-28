const CACHE_NAME = 'pdf-files-v1'
const SIZE_HEADER = 'X-Pdf-Bytes'
const SAVED_AT_HEADER = 'X-Pdf-Saved-At'
export const MAX_AGE_MS = 24 * 60 * 60 * 1000
export const REVALIDATE_TIMEOUT_MS = 6000
export const MAX_ATTEMPTS = 20
export const RETRY_DELAY_MS = 3000

export type PdfLoader = (headers: Record<string, string>, signal: AbortSignal) => Promise<Response>

export interface PdfCacheUsage {
  files: number
  bytes: number
}

async function openCache(): Promise<Cache | null> {
  try {
    return typeof caches === 'undefined' ? null : await caches.open(CACHE_NAME)
  } catch {
    return null
  }
}

async function readBlob(response: Response): Promise<Blob> {
  return new Blob([await response.arrayBuffer()], { type: response.headers.get('Content-Type') ?? 'application/pdf' })
}

async function store(cache: Cache, url: string, blob: Blob, etag: string): Promise<void> {
  await cache.put(url, new Response(blob, { headers: { 'Content-Type': blob.type || 'application/pdf', ETag: etag, [SIZE_HEADER]: String(blob.size), [SAVED_AT_HEADER]: String(Date.now()) } }))
}

function isExpired(response: Response): boolean {
  const age = Date.now() - Number(response.headers.get(SAVED_AT_HEADER))
  return !(age >= 0 && age < MAX_AGE_MS)
}

async function pruneExpired(cache: Cache): Promise<void> {
  try {
    for (const request of await cache.keys()) {
      const response = await cache.match(request)
      if (response && isExpired(response)) await cache.delete(request)
    }
  } catch {}
}

export async function pruneExpiredPdfs(): Promise<void> {
  const cache = await openCache()
  if (cache) await pruneExpired(cache)
}

export async function fetchPdfWithCache(url: string, load: PdfLoader, immutable = false): Promise<Blob> {
  for (let attempt = 1; ; attempt++) {
    try {
      return await fetchPdfOnce(url, load, immutable)
    } catch (err) {
      if (!(err instanceof TypeError) || attempt >= MAX_ATTEMPTS) throw err
      await new Promise((resolve) => setTimeout(resolve, RETRY_DELAY_MS))
    }
  }
}

async function fetchPdfOnce(url: string, load: PdfLoader, immutable: boolean): Promise<Blob> {
  const cache = await openCache()
  if (cache && !immutable) await pruneExpired(cache)
  const saved = await cache?.match(url).catch(() => undefined)
  const cached = saved && !isExpired(saved) ? saved : undefined
  if (cached && immutable) return readBlob(cached)
  const savedTag = cached?.headers.get('ETag')
  const controller = new AbortController()
  const timer = cached ? setTimeout(() => controller.abort(), REVALIDATE_TIMEOUT_MS) : undefined

  let res: Response
  try {
    res = await load(savedTag ? { 'If-None-Match': savedTag } : {}, controller.signal)
  } catch (err) {
    if (cached) return readBlob(cached)
    throw err
  } finally {
    clearTimeout(timer)
  }

  if (res.status === 304 && cached) return readBlob(cached)
  if (!res.ok) {
    if (cached && res.status >= 500) return readBlob(cached)
    if (res.status === 404) await cache?.delete(url).catch(() => false)
    throw new Error((await res.text()) || res.statusText)
  }

  let blob: Blob
  try {
    blob = await readBlob(res)
  } catch (err) {
    if (cached) return readBlob(cached)
    throw err
  }
  if (cache) {
    const etag = res.headers.get('ETag')
    try {
      await cache.delete(url)
      if (etag || immutable) await store(cache, url, blob, etag ?? '')
    } catch {}
  }
  return blob
}

export async function getPdfCacheUsage(): Promise<PdfCacheUsage> {
  const usage = { files: 0, bytes: 0 }
  const cache = await openCache()
  if (!cache) return usage
  await pruneExpired(cache)
  for (const request of await cache.keys()) {
    const response = await cache.match(request)
    if (!response) continue
    usage.files += 1
    usage.bytes += Number(response.headers.get(SIZE_HEADER)) || 0
  }
  return usage
}

export async function clearPdfCache(): Promise<void> {
  if (typeof caches !== 'undefined') await caches.delete(CACHE_NAME)
}
