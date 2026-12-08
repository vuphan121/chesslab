export const secondaryButton: React.CSSProperties = {
  display: 'inline-flex',
  alignItems: 'center',
  justifyContent: 'center',
  gap: 7,
  minHeight: 34,
  padding: '0 12px',
  borderRadius: 8,
  border: '1px solid #eae8e2',
  background: '#fff',
  color: '#37352f',
  fontSize: 13,
  fontWeight: 600,
  cursor: 'pointer',
  textDecoration: 'none',
}

export const primaryButton: React.CSSProperties = {
  ...secondaryButton,
  border: '1px solid #2f6db0',
  background: '#2f6db0',
  color: '#fff',
}

export const LIBRARY_ORDER_KEY = 'chesslab.savedStudy.order'

export function sideToMove(fen: string): string {
  return fen.split(' ')[1] === 'b' ? 'Black' : 'White'
}

export function formatSavedDate(iso: string): string {
  return new Date(iso).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
}

export function TagPill({ name }: { name: string }) {
  return (
    <span style={{ background: '#e8f1fb', color: '#2f6db0', borderRadius: 999, padding: '3px 10px', fontSize: 12, fontWeight: 500, whiteSpace: 'nowrap' }}>
      {name}
    </span>
  )
}

export function BookmarkIcon({ size = 15, filled = false }: { size?: number; filled?: boolean }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill={filled ? 'currentColor' : 'none'} stroke="currentColor" strokeWidth="1.9" strokeLinejoin="round" aria-hidden="true">
      <path d="M6 3h12v18l-6-4-6 4z" />
    </svg>
  )
}
