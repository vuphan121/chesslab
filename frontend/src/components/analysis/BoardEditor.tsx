'use client'

import { useEffect, useMemo, useRef, useState } from 'react'
import Square from '@/components/board/Square'
import Piece from '@/components/board/Piece'
import { useViewportWidth, clamp } from '@/hooks/useViewportWidth'
import type { Color, PieceType } from '@/lib/chess/types'
import { recognizeBoardImage } from '@/lib/chess/boardOcr'
import {
  EDITOR_FILES,
  EDITOR_RANKS,
  START_PLACEMENT,
  availableCastling,
  fenToSetup,
  placementToPieces,
  setupToFen,
  validateSetup,
  type EditorPieces,
} from '@/lib/chess/boardEditor'

interface Props {
  initialFen: string
  error: string | null
  onApply: (fen: string) => void
  onCancel: () => void
  applyLabel?: string
}

type Tool = { kind: 'move' } | { kind: 'erase' } | { kind: 'piece'; color: Color; type: PieceType }

const PIECE_ORDER: PieceType[] = ['k', 'q', 'r', 'b', 'n', 'p']
const CASTLING_LABELS: [string, string][] = [['K', 'White O-O'], ['Q', 'White O-O-O'], ['k', 'Black O-O'], ['q', 'Black O-O-O']]

export default function BoardEditor({ initialFen, error, onApply, onCancel, applyLabel = 'Analyze this position' }: Props) {
  const viewportWidth = useViewportWidth() ?? 375
  const squareSize = clamp(Math.floor(Math.min(viewportWidth - 32, 560) / 8), 34, 70)
  const start = useMemo(() => fenToSetup(initialFen) ?? { pieces: placementToPieces(START_PLACEMENT), turn: 'w' as Color, castling: 'KQkq' }, [initialFen])

  const [pieces, setPieces] = useState<EditorPieces>(start.pieces)
  const [turn, setTurn] = useState<Color>(start.turn)
  const [castling, setCastling] = useState(start.castling)
  const [flipped, setFlipped] = useState(false)
  const [tool, setTool] = useState<Tool>({ kind: 'move' })
  const [selected, setSelected] = useState<string | null>(null)
  const [fenDraft, setFenDraft] = useState<string | null>(null)
  const [scanning, setScanning] = useState(false)
  const [scanError, setScanError] = useState<string | null>(null)
  const fileInput = useRef<HTMLInputElement>(null)
  const erasing = useRef(false)

  useEffect(() => {
    const stop = () => { erasing.current = false }
    window.addEventListener('pointerup', stop)
    window.addEventListener('pointercancel', stop)
    return () => {
      window.removeEventListener('pointerup', stop)
      window.removeEventListener('pointercancel', stop)
    }
  }, [])

  const fen = setupToFen({ pieces, turn, castling })
  const errors = useMemo(() => validateSetup({ pieces, turn, castling }), [pieces, turn, castling])
  const available = availableCastling(pieces)
  const files = flipped ? [...EDITOR_FILES].reverse() : EDITOR_FILES
  const ranks = flipped ? [...EDITOR_RANKS].reverse() : EDITOR_RANKS

  const place = (square: string, piece: { color: Color; type: PieceType } | null) => {
    setFenDraft(null)
    setPieces((current) => {
      const next = { ...current }
      if (piece) next[square] = piece
      else delete next[square]
      return next
    })
  }

  const movePiece = (from: string, to: string) => {
    if (from === to) return
    setFenDraft(null)
    setPieces((current) => {
      if (!current[from]) return current
      const next = { ...current }
      next[to] = current[from]
      delete next[from]
      return next
    })
  }

  const eraseAt = (x: number, y: number) => {
    const square = document.elementFromPoint(x, y)?.closest('[data-square]')?.getAttribute('data-square')
    if (square) place(square, null)
  }

  const clickSquare = (square: string) => {
    if (tool.kind === 'erase') {
      place(square, null)
      return
    }
    if (tool.kind === 'piece') {
      const existing = pieces[square]
      const same = existing && existing.color === tool.color && existing.type === tool.type
      place(square, same ? null : { color: tool.color, type: tool.type })
      return
    }
    if (selected && selected !== square && pieces[selected]) {
      movePiece(selected, square)
      setSelected(null)
      return
    }
    setSelected(pieces[square] && selected !== square ? square : null)
  }

  const onDrop = (square: string, data: string) => {
    if (data.startsWith('new:')) place(square, { color: data[4] as Color, type: data[5] as PieceType })
    else if (data.startsWith('move:')) movePiece(data.slice(5), square)
    setSelected(null)
  }

  const changeFen = (text: string) => {
    const parsed = fenToSetup(text)
    if (!parsed || Object.keys(parsed.pieces).length === 0) {
      setFenDraft(text)
      return
    }
    setFenDraft(null)
    setPieces(parsed.pieces)
    setTurn(parsed.turn)
    setCastling(parsed.castling)
    setSelected(null)
  }

  const importImage = async (file: Blob) => {
    setScanning(true)
    setScanError(null)
    try {
      const placement = await recognizeBoardImage(file)
      const read = placementToPieces(placement)
      setPieces(read)
      setCastling([...availableCastling(read)].join(''))
      setFenDraft(null)
      setSelected(null)
    } catch (e) {
      setScanError(e instanceof Error ? e.message : 'Could not read the screenshot.')
    } finally {
      setScanning(false)
    }
  }

  useEffect(() => {
    const onPaste = (e: ClipboardEvent) => {
      const item = [...(e.clipboardData?.items ?? [])].find((i) => i.type.startsWith('image/'))
      const blob = item?.getAsFile()
      if (!blob) return
      e.preventDefault()
      void importImage(blob)
    }
    window.addEventListener('paste', onPaste)
    return () => window.removeEventListener('paste', onPaste)
  })

  const toggleCastling = (right: string) => {
    setCastling((current) => (current.includes(right) ? current.replace(right, '') : current + right))
  }

  const paletteRow = (color: Color) => (
    <div style={{ display: 'flex', gap: 10, width: squareSize * 8 }}>
      {PIECE_ORDER.map((type) => {
        const active = tool.kind === 'piece' && tool.color === color && tool.type === type
        return (
          <button
            key={type}
            draggable
            onDragStart={(e) => e.dataTransfer.setData('text/plain', `new:${color}${type}`)}
            onClick={() => { setTool(active ? { kind: 'move' } : { kind: 'piece', color, type }); setSelected(null) }}
            aria-label={`${color === 'w' ? 'White' : 'Black'} ${type}`}
            aria-pressed={active}
            style={{ flex: 1, minWidth: 0, height: squareSize * 1.05, border: active ? '2px solid #4a90d9' : '1px solid #eae8e2', background: active ? '#e8f3fd' : '#fff', borderRadius: 7, display: 'flex', alignItems: 'center', justifyContent: 'center', cursor: 'pointer', padding: 0 }}
          >
            <Piece piece={{ color, type }} size={squareSize * 0.8} />
          </button>
        )
      })}
    </div>
  )

  const blocked = errors.length > 0

  return (
    <div style={{ width: '100%', maxWidth: 980, margin: '24px auto 0', padding: '0 clamp(12px, 4vw, 24px)' }}>
      <h1 className="serif" style={{ fontSize: 24, fontWeight: 400, margin: '0 0 14px' }}>Board editor</h1>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 24, alignItems: 'flex-start' }}>
        <div style={{ width: squareSize * 8 }}>
          <div style={{ marginBottom: 12 }}>{paletteRow(flipped ? 'w' : 'b')}</div>
          <div
            onPointerDown={(e) => {
              if (tool.kind !== 'erase') return
              erasing.current = true
              eraseAt(e.clientX, e.clientY)
            }}
            onPointerMove={(e) => {
              if (tool.kind === 'erase' && erasing.current) eraseAt(e.clientX, e.clientY)
            }}
            style={{ borderRadius: 4, overflow: 'hidden', boxShadow: '0 6px 28px rgba(30,50,70,0.16)', display: 'inline-flex', flexDirection: 'column', userSelect: 'none', touchAction: tool.kind === 'erase' ? 'none' : undefined }}
          >
            {ranks.map((rank) => (
              <div key={rank} style={{ display: 'flex' }}>
                {files.map((file) => {
                  const square = `${file}${rank}`
                  const piece = pieces[square]
                  return (
                    <div
                      key={square}
                      data-square={square}
                      onClick={() => clickSquare(square)}
                      onDragOver={(e) => e.preventDefault()}
                      onDrop={(e) => { e.preventDefault(); onDrop(square, e.dataTransfer.getData('text/plain')) }}
                      style={{ position: 'relative', width: squareSize, height: squareSize, cursor: 'pointer' }}
                    >
                      <Square
                        square={square}
                        piece={null}
                        squareSize={squareSize}
                        spriteCol={EDITOR_FILES.indexOf(file)}
                        spriteRow={EDITOR_RANKS.indexOf(rank)}
                        isSelected={selected === square}
                        isLegalMove={false}
                        isLastMove={false}
                        isCheck={false}
                        rankLabel={file === files[0] ? rank : undefined}
                        fileLabel={rank === ranks[ranks.length - 1] ? file : undefined}
                      />
                      {piece && (
                        <div
                          draggable={tool.kind !== 'erase'}
                          onDragStart={(e) => e.dataTransfer.setData('text/plain', `move:${square}`)}
                          onDragEnd={(e) => { if (e.dataTransfer.dropEffect === 'none') place(square, null) }}
                          style={{ position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 10, cursor: 'grab' }}
                        >
                          <Piece piece={piece} size={squareSize * 0.9} />
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            ))}
          </div>
          <div style={{ marginTop: 12 }}>{paletteRow(flipped ? 'b' : 'w')}</div>
        </div>

        <div style={{ flex: '1 1 260px', minWidth: 240, maxWidth: 420, display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            <button title="Move pieces" aria-label="Move pieces" onClick={() => { setTool({ kind: 'move' }); setSelected(null) }} aria-pressed={tool.kind === 'move'} style={{ ...iconButton, ...(tool.kind === 'move' ? smallActive : null) }}>
              <svg width="18" height="18" viewBox="0 0 18 18" fill="none"><path d="M9 2V16M2 9H16M9 2L6.5 4.5M9 2L11.5 4.5M9 16L6.5 13.5M9 16L11.5 13.5M2 9L4.5 6.5M2 9L4.5 11.5M16 9L13.5 6.5M16 9L13.5 11.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" /></svg>
            </button>
            <button title="Erase (hold and drag to erase several)" aria-label="Erase" onClick={() => { setTool({ kind: 'erase' }); setSelected(null) }} aria-pressed={tool.kind === 'erase'} style={{ ...iconButton, ...(tool.kind === 'erase' ? smallActive : null) }}>
              <svg width="18" height="18" viewBox="0 0 18 18" fill="none"><path d="M7 15L2.8 10.8C2.4 10.4 2.4 9.8 2.8 9.4L9.4 2.8C9.8 2.4 10.4 2.4 10.8 2.8L15.2 7.2C15.6 7.6 15.6 8.2 15.2 8.6L8.8 15H7Z" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" /><path d="M5.5 7.5L11 13M7 15H16" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" /></svg>
            </button>
            <button title="Starting position" aria-label="Starting position" onClick={() => { setPieces(placementToPieces(START_PLACEMENT)); setTurn('w'); setCastling('KQkq'); setFenDraft(null) }} style={iconButton}>
              <svg width="18" height="18" viewBox="0 0 18 18" fill="none"><path d="M3.5 9A5.5 5.5 0 1 0 5.2 5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" /><path d="M2.8 2.5V5.6H5.9" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" /></svg>
            </button>
            <button title="Clear board" aria-label="Clear board" onClick={() => { setPieces({}); setCastling(''); setSelected(null); setFenDraft(null) }} style={iconButton}>
              <svg width="18" height="18" viewBox="0 0 18 18" fill="none"><path d="M3 5H15M7 5V3.2H11V5M4.5 5L5.3 15H12.7L13.5 5M7.5 8V12M10.5 8V12" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" /></svg>
            </button>
            <button title="Flip board" aria-label="Flip board" onClick={() => setFlipped((value) => !value)} style={iconButton}>
              <svg width="18" height="18" viewBox="0 0 18 18" fill="none"><path d="M2.5 6.5H14.5M14.5 6.5L11.5 3.5M14.5 6.5L11.5 9.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" /><path d="M15.5 12H3.5M3.5 12L6.5 9M3.5 12L6.5 15" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" /></svg>
            </button>
          </div>

          <div>
            <input
              ref={fileInput}
              type="file"
              accept="image/*"
              hidden
              onChange={(e) => {
                const file = e.target.files?.[0]
                e.target.value = ''
                if (file) void importImage(file)
              }}
            />
            <button onClick={() => fileInput.current?.click()} disabled={scanning} title="Read the pieces from a screenshot of a board. You can also paste an image (Ctrl+V)." style={smallButton}>
              {scanning ? 'Reading screenshot…' : 'Add screenshot (OCR)'}
            </button>
            {scanError && <div role="alert" style={{ marginTop: 6, fontSize: 12, color: '#b1453b' }}>{scanError}</div>}
          </div>

          <div>
            <div className="lbl" style={{ color: '#b4b1a8', marginBottom: 6 }}>Side to move</div>
            <div style={{ display: 'flex', gap: 6 }}>
              {([['w', 'White'], ['b', 'Black']] as [Color, string][]).map(([value, label]) => (
                <button key={value} onClick={() => setTurn(value)} aria-pressed={turn === value} style={{ ...smallButton, ...(turn === value ? smallActive : null) }}>{label}</button>
              ))}
            </div>
          </div>

          <div>
            <div className="lbl" style={{ color: '#b4b1a8', marginBottom: 6 }}>Castling</div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>
              {CASTLING_LABELS.map(([right, label]) => {
                const enabled = available.includes(right)
                return (
                  <label key={right} style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, color: enabled ? '#37352f' : '#b4b1a8' }}>
                    <input type="checkbox" disabled={!enabled} checked={enabled && castling.includes(right)} onChange={() => toggleCastling(right)} />
                    {label}
                  </label>
                )
              })}
            </div>
          </div>

          <label style={{ display: 'flex', flexDirection: 'column', gap: 6, fontSize: 11, color: '#77746c' }}>
            FEN
            <input
              value={fenDraft ?? fen}
              onChange={(e) => changeFen(e.target.value)}
              spellCheck={false}
              aria-label="FEN"
              style={{ padding: '7px 9px', border: `1px solid ${fenDraft !== null ? '#d88' : '#dedbd3'}`, borderRadius: 7, fontSize: 12, fontFamily: 'monospace' }}
            />
          </label>

          {(blocked || error) && (
            <ul role="alert" style={{ margin: 0, paddingLeft: 18, fontSize: 12, color: '#b1453b' }}>
              {errors.map((message) => <li key={message}>{message}</li>)}
              {error && <li>{error}</li>}
            </ul>
          )}

          <div style={{ display: 'flex', gap: 8 }}>
            <button disabled={blocked} onClick={() => onApply(fen)} style={{ ...primaryButton, opacity: blocked ? 0.5 : 1, cursor: blocked ? 'default' : 'pointer' }}>{applyLabel}</button>
            <button onClick={onCancel} style={smallButton}>Cancel</button>
          </div>
        </div>
      </div>
    </div>
  )
}

const smallButton: React.CSSProperties = { border: '1px solid #eae8e2', background: '#fff', borderRadius: 7, padding: '6px 11px', fontSize: 12, fontWeight: 600, color: '#6a675f', cursor: 'pointer' }
const iconButton: React.CSSProperties = { width: 38, height: 38, border: '1px solid #eae8e2', background: '#fff', borderRadius: 8, color: '#6a675f', cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 0 }
const smallActive: React.CSSProperties = { background: '#e8f3fd', borderColor: '#bcd8f1', color: '#2f6db0' }
const primaryButton: React.CSSProperties = { border: 'none', background: '#4a90d9', color: '#fff', borderRadius: 8, padding: '8px 18px', fontSize: 13, fontWeight: 600 }
