export const BACKEND_WAIT_MS = 10 * 60 * 1000

export function updateReady(current: string | undefined, frontendLatest: unknown, backendBuild: string | null, waitedMs: number): string | null {
  if (typeof frontendLatest !== 'string' || frontendLatest === 'unknown' || frontendLatest === current) return null
  const behind = backendBuild !== null && backendBuild !== 'unknown' && backendBuild !== frontendLatest
  if (behind && waitedMs < BACKEND_WAIT_MS) return null
  return frontendLatest
}
