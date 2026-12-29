import { Chess } from 'chess.js'
import type { LineNode } from '@/lib/books/types'

export function lineFrom(line: LineNode, fen: string): LineNode | null {
  const placement = fen.split(' ')[0]
  const chess = new Chess()
  let node = line
  while (chess.fen().split(' ')[0] !== placement) {
    const next = node.children?.[0]
    if (!next?.san) return null
    try {
      chess.move(next.san, { strict: false })
    } catch {
      return null
    }
    node = next
  }
  return { children: node.children }
}
