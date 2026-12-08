import { LocalGame } from '@/lib/chess/localGame'
import { childrenOf } from '@/lib/chess/moveTree'
import type { MoveNode } from '@/lib/chess/types'
import type { SavedMove } from './types'

export function serializeTree(root: MoveNode): SavedMove[] {
  const moves: SavedMove[] = []
  const walk = (node: MoveNode, index: number) => {
    for (const child of childrenOf(node)) {
      moves.push({ uci: `${child.from}${child.to}${child.promotion ?? ''}`, parent: index })
      walk(child, moves.length - 1)
    }
  }
  walk(root, -1)
  return moves
}

export function loadStudyGame(fen: string, moves: SavedMove[]): LocalGame {
  const game = new LocalGame(fen, false)
  const rootId = game.currentId
  const ids: (string | null)[] = []
  for (const move of moves) {
    const parentId = move.parent < 0 ? rootId : ids[move.parent]
    const applied =
      !!parentId &&
      game.gotoNode(parentId) &&
      game.applyMove(move.uci.slice(0, 2), move.uci.slice(2, 4), move.uci.slice(4) || undefined)
    ids.push(applied ? game.currentId : null)
  }
  game.gotoNode(rootId)
  return game
}
