'use client'

import { useCallback, useMemo, useState } from 'react'
import Board from '@/components/board/Board'
import EvalBar from '@/components/analysis/EvalBar'
import BoardEditor from '@/components/analysis/BoardEditor'
import { LocalGame, START_FEN } from '@/lib/chess/localGame'
import { flatten } from '@/lib/chess/moveTree'
import { playMoveSound } from '@/lib/sound'
import { arrowShapes } from '@/lib/engine/arrows'
import { useEngineAnalysis } from '@/hooks/useEngineAnalysis'
import { useEngineSettings } from '@/lib/engine/settings'
import type { BoardState } from '@/lib/chess/types'
import type { GameState } from '@/lib/api/client'

const BOOK_ANALYSIS_DEPTH = 20

function toBoardState(gs: GameState, selected: string | null): BoardState {
  const pieces: BoardState['pieces'] = {}
  for (const [square, piece] of Object.entries(gs.pieces)) pieces[square] = { type: piece.type, color: piece.color }
  return {
    fen: gs.fen,
    pieces,
    turn: gs.turn,
    fullMove: gs.fullMove,
    selectedSquare: selected,
    legalMoves: selected ? gs.legalMoves.filter((m) => m.from === selected).map((m) => m.to) : [],
    lastMove: gs.lastMove ? { from: gs.lastMove.from, to: gs.lastMove.to } : null,
    isCheck: gs.isCheck,
    isGameOver: gs.isGameOver,
    gameOverReason: gs.isCheckmate ? 'checkmate' : gs.isStalemate ? 'stalemate' : gs.isDraw ? gs.gameOverReason : null,
    moveTree: gs.moveTree,
    currentNodeId: gs.currentNodeId,
  }
}

export default function PdfSideBoard({ squareSize, onClose }: { squareSize: number; onClose: () => void }) {
  const [game] = useState(() => new LocalGame())
  const [gs, setGs] = useState<GameState>(() => game.snapshot())
  const [selected, setSelected] = useState<string | null>(null)
  const [flipped, setFlipped] = useState(false)
  const [analysisOn, setAnalysisOn] = useState(false)
  const [editing, setEditing] = useState(false)
  const [editorError, setEditorError] = useState<string | null>(null)
  const [turnError, setTurnError] = useState<string | null>(null)
  const [sharedSettings] = useEngineSettings()
  const engineSettings = useMemo(() => ({ ...sharedSettings, limit: 'depth' as const, depth: BOOK_ANALYSIS_DEPTH }), [sharedSettings])

  const commit = useCallback((sound: boolean) => {
    setGs(game.snapshot())
    setSelected(null)
    setTurnError(null)
    if (sound) playMoveSound(game.currentSan.includes('x'))
  }, [game])

  const move = useCallback((from: string, to: string, promotion?: string) => {
    if (game.applyMove(from, to, promotion)) commit(true)
    else setSelected(null)
  }, [game, commit])

  const selectSquare = useCallback((square: string) => {
    if (selected === square) { setSelected(null); return }
    if (selected && gs.legalMoves.some((m) => m.from === selected && m.to === square)) { move(selected, square); return }
    const piece = gs.pieces[square]
    setSelected(piece && piece.color === gs.turn ? square : null)
  }, [gs, selected, move])

  const legalMovesFor = useCallback((square: string) => gs.legalMoves.filter((m) => m.from === square).map((m) => m.to), [gs])

  const toggleTurn = () => {
    const parts = gs.fen.split(' ')
    parts[1] = parts[1] === 'w' ? 'b' : 'w'
    parts[3] = '-'
    try {
      game.resetTo(parts.join(' '))
      commit(false)
    } catch {
      setTurnError('That side cannot be to move in this position.')
    }
  }

  const undo = () => {
    const parentId = flatten(gs.moveTree).get(gs.currentNodeId)?.parentId
    if (parentId && game.gotoNode(parentId)) commit(false)
  }

  const applyEdit = (fen: string) => {
    try {
      game.resetTo(fen)
    } catch {
      setEditorError('That position could not be loaded.')
      return
    }
    setEditorError(null)
    setEditing(false)
    commit(false)
  }

  const boardState = toBoardState(gs, selected)
  const { analysis, analysisFen, analyzing } = useEngineAnalysis({
    fen: gs.fen,
    gameOver: gs.isGameOver,
    enabled: analysisOn,
    settings: engineSettings,
  })
  const current = analysisFen === gs.fen ? analysis : null
  const arrows = useMemo(
    () => arrowShapes((current?.lines ?? []).map((line) => ({ uci: line.uciMoves?.[0], score: line.score, mate: line.mate })), gs.turn, 3),
    [current, gs.turn],
  )
  const boardSize = squareSize * 8
  const hasEval = analysisOn && (!!analysis?.depth || !!analysis?.tablebaseCategory)

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, padding: 12 }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <span style={{ fontSize: 13, fontWeight: 700, color: '#1c1b18' }}>Chessboard</span>
        <button onClick={onClose} aria-label="Close chessboard" title="Close chessboard" style={{ ...button, padding: '3px 9px' }}>×</button>
      </div>
      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
        <button onClick={() => setAnalysisOn((v) => !v)} title="Toggle engine analysis" style={{ ...button, ...(analysisOn ? active : null) }}>{analysisOn && analyzing ? 'Analyzing…' : 'Analysis'}</button>
        <button onClick={toggleTurn} title="Switch whose move it is" style={button}>{gs.turn === 'w' ? 'White' : 'Black'} to move ⇄</button>
        <button onClick={() => setFlipped((v) => !v)} title="Flip board" style={button}>⇅</button>
        <button onClick={() => { setEditorError(null); setEditing(true) }} title="Edit the pieces" style={button}>Edit</button>
        <button onClick={undo} disabled={gs.currentNodeId === gs.moveTree.id} title="Take back a move" style={button}>Undo</button>
        <button onClick={() => { game.resetTo(START_FEN); commit(false) }} title="Reset to the starting position" style={button}>Start</button>
      </div>
      {turnError && <div role="alert" style={{ fontSize: 11, color: '#b1453b' }}>{turnError}</div>}
      <div style={{ display: 'flex', gap: 8, alignItems: 'flex-start' }}>
        <Board boardState={boardState} onSquareClick={selectSquare} onMove={move} legalMovesFor={legalMovesFor} squareSize={squareSize} flipped={flipped} analysisMoves={analysisOn ? arrows : []} />
        <div style={{ width: 20, opacity: analysisOn ? 1 : 0, transition: 'opacity 160ms ease', pointerEvents: 'none' }}>
          <EvalBar score={analysis?.score ?? 0} mate={analysis?.mate ?? 0} height={boardSize} flipped={flipped} hasEval={hasEval} />
        </div>
      </div>
      {editing && (
        <div style={{ position: 'fixed', inset: 0, zIndex: 50, background: '#faf9f6', overflowY: 'auto', paddingBottom: 24 }}>
          <BoardEditor initialFen={gs.fen} error={editorError} onApply={applyEdit} onCancel={() => setEditing(false)} />
        </div>
      )}
    </div>
  )
}

const button: React.CSSProperties = { border: '1px solid #eae8e2', background: '#fff', borderRadius: 7, padding: '5px 10px', fontSize: 12, fontWeight: 600, color: '#6a675f', cursor: 'pointer' }
const active: React.CSSProperties = { background: '#e8f3fd', borderColor: '#bcd8f1', color: '#2f6db0' }
