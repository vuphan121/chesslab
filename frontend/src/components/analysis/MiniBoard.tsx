import Piece from '@/components/board/Piece'
import type { Piece as PieceType } from '@/lib/chess/types'

const FILES = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h']
const RANKS = ['8', '7', '6', '5', '4', '3', '2', '1']

function parseFen(fen: string): Record<string, PieceType> {
  const pieces: Record<string, PieceType> = {}
  const rows = fen.split(' ')[0].split('/')
  for (let r = 0; r < 8; r++) {
    let f = 0
    for (const ch of rows[r]) {
      if (ch >= '1' && ch <= '8') {
        f += parseInt(ch, 10)
      } else {
        pieces[`${FILES[f]}${RANKS[r]}`] = {
          color: ch === ch.toUpperCase() ? 'w' : 'b',
          type: ch.toLowerCase() as PieceType['type'],
        }
        f++
      }
    }
  }
  return pieces
}

interface Props {
  fen: string
  squareSize?: number
  lastMove?: { from: string; to: string } | null
  flipped?: boolean
}

export default function MiniBoard({ fen, squareSize = 44, lastMove, flipped = false }: Props) {
  const pieces = parseFen(fen)
  const textureSize = squareSize * 8
  const files = flipped ? [...FILES].reverse() : FILES
  const ranks = flipped ? [...RANKS].reverse() : RANKS

  return (
    <div
      style={{
        display: 'inline-flex',
        flexDirection: 'column',
        borderRadius: 3,
        overflow: 'hidden',
        userSelect: 'none',
        boxShadow:
          '0 8px 32px rgba(0,0,0,0.22), 0 2px 8px rgba(0,0,0,0.14), inset 0 0 0 1px rgba(0,0,0,0.1)',
      }}
    >
      {ranks.map((rank) => (
        <div key={rank} style={{ display: 'flex' }}>
          {files.map((file) => {
            const square = `${file}${rank}`
            const piece = pieces[square]
            const spriteCol = files.indexOf(file)
            const spriteRow = ranks.indexOf(rank)
            const isLastMove = lastMove?.from === square || lastMove?.to === square

            return (
              <div
                key={square}
                style={{
                  width: squareSize,
                  height: squareSize,
                  backgroundColor: isLastMove ? 'var(--board-highlight, #7ecae8)' : undefined,
                  backgroundImage: isLastMove ? undefined : "var(--board-texture, url('/board-texture.png'))",
                  backgroundSize: isLastMove ? undefined : `${textureSize}px ${textureSize}px`,
                  backgroundPosition: isLastMove
                    ? undefined
                    : `-${spriteCol * squareSize}px -${spriteRow * squareSize}px`,
                  position: 'relative',
                }}
              >
                {piece && (
                  <div
                    style={{
                      position: 'absolute',
                      inset: 0,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                    }}
                  >
                    <Piece piece={piece} size={squareSize * 0.85} />
                  </div>
                )}
              </div>
            )
          })}
        </div>
      ))}
    </div>
  )
}
