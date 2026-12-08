export interface SavedMove {
  uci: string
  parent: number
}

export interface SavedPositionSummary {
  id: number
  fen: string
  tags: string[]
  flipped: boolean
  createdAt: string
}

export interface SavedPosition extends SavedPositionSummary {
  note: string
  moves: SavedMove[]
}

export interface SavedPositionPatch {
  fen?: string
  tags?: string[]
  note?: string
  moves?: SavedMove[]
  flipped?: boolean
}
