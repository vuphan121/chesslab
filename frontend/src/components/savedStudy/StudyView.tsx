'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import Board from '@/components/board/Board'
import EvalBar from '@/components/analysis/EvalBar'
import BoardEditor from '@/components/analysis/BoardEditor'
import EngineSettingsButton from '@/components/analysis/EngineSettingsButton'
import { EVAL_DISPLAY_LABEL, EvalIcon, useEvalDisplay } from '@/components/analysis/EvalToggle'
import BookMoveHistory from '@/components/book/BookMoveHistory'
import TagField from './TagField'
import { LIBRARY_ORDER_KEY, formatSavedDate, primaryButton, secondaryButton, sideToMove } from './shared'
import { toBoardState } from '@/hooks/useChessGame'
import { useEngineAnalysis } from '@/hooks/useEngineAnalysis'
import { clamp, useViewportHeight, useViewportWidth } from '@/hooks/useViewportWidth'
import { deleteSavedPosition, updateSavedPosition, type FenEval } from '@/lib/api/client'
import { childrenOf, flatten, mainlineEnd } from '@/lib/chess/moveTree'
import { positionKey } from '@/lib/chess/positionKey'
import type { Square } from '@/lib/chess/types'
import { arrowShapes, type CandidateLine } from '@/lib/engine/arrows'
import { useEngineSettings } from '@/lib/engine/settings'
import { createSaver, type SaveStatus } from '@/lib/savedStudy/saver'
import type { TagCount } from '@/lib/savedStudy/tags'
import { loadStudyGame, serializeTree } from '@/lib/savedStudy/tree'
import type { SavedPosition } from '@/lib/savedStudy/types'
import { playMoveSound } from '@/lib/sound'

const NARROW_BREAKPOINT = 1040
const INFO_WIDTH = 290
const MOVES_WIDTH = 340
const GAP = 20
const EVAL_SLOT = 33
const EVAL_DISPLAY_STORAGE_KEY = 'chesslab.savedStudy.evalDisplay'
const STATUS_LABEL: Record<SaveStatus, string> = { saved: 'Saved', saving: 'Saving…', error: 'Not saved' }

function neighbours(id: number): { index: number; total: number; prev?: number; next?: number } | null {
  try {
    const order: number[] = JSON.parse(sessionStorage.getItem(LIBRARY_ORDER_KEY) ?? '[]')
    const index = order.indexOf(id)
    if (index < 0) return null
    return { index, total: order.length, prev: order[index - 1], next: order[index + 1] }
  } catch {
    return null
  }
}

export default function StudyView({ position, allTags }: { position: SavedPosition; allTags: TagCount[] }) {
  const router = useRouter()
  const [game, setGame] = useState(() => loadStudyGame(position.fen, position.moves))
  const [snapshot, setSnapshot] = useState(() => game.snapshot())
  const [selected, setSelected] = useState<Square | null>(null)
  const [animate, setAnimate] = useState(false)
  const [flipped, setFlipped] = useState(position.flipped)
  const [tags, setTags] = useState(position.tags)
  const [note, setNote] = useState(position.note)
  const [editing, setEditing] = useState(false)
  const [status, setStatus] = useState<SaveStatus>('saved')
  const [deleteError, setDeleteError] = useState<string | null>(null)
  const [around] = useState(() => neighbours(position.id))

  const [saver] = useState(() => createSaver((patch, leaving) => updateSavedPosition(position.id, patch, leaving), setStatus))

  useEffect(() => {
    const leave = () => void saver.flush(true)
    window.addEventListener('pagehide', leave)
    return () => {
      window.removeEventListener('pagehide', leave)
      void saver.flush()
    }
  }, [saver])

  const boardState = toBoardState(snapshot, selected)
  const rootFen = snapshot.moveTree.fen

  const refresh = useCallback(
    (moved: boolean) => {
      const next = game.snapshot()
      setSnapshot(next)
      setSelected(null)
      if (moved) playMoveSound(game.currentSan.includes('x'))
    },
    [game],
  )

  const saveTree = () => saver.queue({ moves: serializeTree(game.snapshot().moveTree) })

  const play = (from: Square, to: Square, promotion?: string) => {
    const before = game.snapshot().moveTree
    if (!game.applyMove(from, to, promotion)) {
      setSelected(null)
      return
    }
    setAnimate(false)
    refresh(true)
    if (game.snapshot().moveTree !== before) saveTree()
  }

  const selectSquare = (square: Square) => {
    if (selected === square) {
      setSelected(null)
      return
    }
    if (selected && snapshot.legalMoves.some((m) => m.from === selected && m.to === square)) {
      play(selected, square)
      return
    }
    setSelected(snapshot.pieces[square]?.color === snapshot.turn ? square : null)
  }

  const goTo = useCallback(
    (nodeId: string | null | undefined, step = false) => {
      if (!nodeId || nodeId === game.currentId || !game.gotoNode(nodeId)) return
      setAnimate(step)
      refresh(true)
    },
    [game, refresh],
  )

  const entry = flatten(snapshot.moveTree).get(snapshot.currentNodeId)
  const atStart = snapshot.currentNodeId === snapshot.moveTree.id
  const atEnd = !entry || childrenOf(entry.node).length === 0

  const navPrev = useCallback(() => {
    goTo(flatten(game.snapshot().moveTree).get(game.currentId)?.parentId, true)
  }, [game, goTo])
  const navNext = useCallback(() => {
    const node = flatten(game.snapshot().moveTree).get(game.currentId)?.node
    goTo(node && childrenOf(node)[0]?.id, true)
  }, [game, goTo])

  useEffect(() => {
    if (editing) return
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA') return
      if (e.key === 'ArrowLeft') {
        e.preventDefault()
        navPrev()
      } else if (e.key === 'ArrowRight') {
        e.preventDefault()
        navNext()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [editing, navPrev, navNext])

  const [evalDisplay, cycleEvalDisplay] = useEvalDisplay(EVAL_DISPLAY_STORAGE_KEY, 'off')
  const [engineSettings, updateEngineSettings, resetEngineSettings] = useEngineSettings()
  const { analysis, analysisFen, engineError } = useEngineAnalysis({
    fen: boardState.fen,
    immediate: !animate,
    gameOver: boardState.isGameOver,
    enabled: evalDisplay !== 'off' && !editing,
    settings: engineSettings,
  })

  const [evals, setEvals] = useState<Record<string, FenEval>>({})
  const lastEval = useRef('')
  useEffect(() => {
    if (!analysis || !analysisFen || !analysis.depth) return
    const stamp = `${analysisFen}|${analysis.depth}|${analysis.score}|${analysis.mate}`
    if (lastEval.current === stamp) return
    lastEval.current = stamp
    void Promise.resolve().then(() =>
      setEvals((prev) => ({ ...prev, [analysisFen]: { score: analysis.score, mate: analysis.mate, depth: analysis.depth } })),
    )
  }, [analysis, analysisFen])

  const analysisIsCurrent = boardState.isGameOver || (!!analysis && (analysisFen === null || positionKey(analysisFen) === positionKey(boardState.fen)))
  const candidates: CandidateLine[] = []
  if (analysis && analysisIsCurrent && !boardState.isGameOver) {
    for (const line of analysis.lines ?? []) candidates.push({ uci: line.uciMoves?.[0], score: line.score, mate: line.mate })
    if (candidates.length === 0) candidates.push({ uci: analysis.bestMove, score: analysis.score, mate: analysis.mate })
  }
  const arrows = evalDisplay === 'eval-moves' ? arrowShapes(candidates, boardState.turn, engineSettings.lines) : []

  const viewportWidth = useViewportWidth() ?? 1280
  const viewportHeight = useViewportHeight() ?? 800
  const narrow = viewportWidth < NARROW_BREAKPOINT
  const phone = viewportWidth < 640
  const squareSize = narrow
    ? clamp(Math.floor(Math.min(viewportWidth - 20 - (phone ? 0 : EVAL_SLOT), 576) / 8), 30, 72)
    : clamp(
        Math.min(Math.floor((viewportWidth - INFO_WIDTH - MOVES_WIDTH - GAP * 2 - EVAL_SLOT - 48) / 8), Math.floor((viewportHeight - 58 - 56) / 8)),
        40,
        100,
      )
  const boardSize = squareSize * 8

  const checkmateWinner = boardState.isGameOver && boardState.gameOverReason === 'checkmate' ? (boardState.turn === 'w' ? -1 : 1) : 0
  const evalBar = {
    score: boardState.isGameOver ? 0 : (analysis?.score ?? 0),
    mate: boardState.isGameOver ? checkmateWinner : (analysis?.mate ?? 0),
    hasEval: !boardState.isGameOver && (!!analysis?.depth || !!analysis?.tablebaseCategory),
    height: boardSize,
    flipped,
  }

  const removeMove = (nodeId: string) => {
    if (!game.deleteNode(nodeId)) return
    refresh(false)
    saveTree()
  }
  const promoteMove = (nodeId: string) => {
    if (!game.promoteNode(nodeId)) return
    refresh(false)
    saveTree()
  }

  const onMainline = (() => {
    const flat = flatten(snapshot.moveTree)
    for (let e = entry; e && e.parentId !== null; e = flat.get(e.parentId)) {
      if (flat.get(e.parentId)?.node.children[0]?.id !== e.node.id) return false
    }
    return true
  })()

  const applyEdit = (fen: string) => {
    if (fen !== rootFen) {
      if (childrenOf(snapshot.moveTree).length > 0 && !window.confirm('Changing the board removes the moves saved on this position. Continue?')) return
      const next = loadStudyGame(fen, [])
      setGame(next)
      setSnapshot(next.snapshot())
      setSelected(null)
      setAnimate(false)
      setEvals({})
      saver.queue({ fen, moves: [] }, true)
    }
    setEditing(false)
  }

  const remove = async () => {
    if (!window.confirm('Delete this saved position, with its note and moves?')) return
    setDeleteError(null)
    saver.discard()
    try {
      await saver.flush()
      await deleteSavedPosition(position.id)
      router.push('/saved-study')
    } catch (err) {
      setDeleteError(err instanceof Error ? err.message : 'Could not delete the position.')
    }
  }

  if (editing) {
    return <BoardEditor initialFen={rootFen} applyLabel="Use this position" error={null} onCancel={() => setEditing(false)} onApply={applyEdit} />
  }

  const square: React.CSSProperties = { ...secondaryButton, width: 40, padding: 0 }

  const controls = (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: 6 }}>
      <span className="mono" style={{ marginRight: 'auto', fontSize: 11, color: '#8a8780' }}>
        {engineError ? 'Engine unavailable' : evalDisplay !== 'off' && analysis?.depth ? `depth ${analysis.depth}` : ''}
      </span>
      <EngineSettingsButton size={phone ? 40 : 34} settings={engineSettings} onChange={updateEngineSettings} onReset={resetEngineSettings} />
      <button className="tap" onClick={cycleEvalDisplay} title={EVAL_DISPLAY_LABEL[evalDisplay]} aria-label={EVAL_DISPLAY_LABEL[evalDisplay]} style={square}>
        <EvalIcon state={evalDisplay} size={15} />
      </button>
      <button className="tap" onClick={() => setEditing(true)} title="Edit board" aria-label="Edit board" style={square}>
        <svg width="14" height="14" viewBox="0 0 14 14" fill="none" aria-hidden="true">
          <path d="M2 12L2.6 9.2L9.6 2.2C10.1 1.7 10.9 1.7 11.4 2.2L11.8 2.6C12.3 3.1 12.3 3.9 11.8 4.4L4.8 11.4L2 12Z" stroke="currentColor" strokeWidth="1.3" strokeLinejoin="round" />
        </svg>
      </button>
      <button
        className="tap"
        onClick={() => {
          setFlipped(!flipped)
          saver.queue({ flipped: !flipped })
        }}
        title="Flip board"
        aria-label="Flip board"
        style={square}
      >
        <svg width="14" height="14" viewBox="0 0 14 14" fill="none" aria-hidden="true">
          <path d="M1.5 4.5H11M11 4.5L8 1.5M11 4.5L8 7.5M12.5 9.5H3M3 9.5L6 6.5M3 9.5L6 12.5" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
    </div>
  )

  const board = (
    <div style={{ display: 'flex', flexDirection: phone ? 'column' : 'row', gap: phone ? 0 : 11, alignItems: 'flex-start' }}>
      <Board
        boardState={boardState}
        animateLastMove={animate}
        onSquareClick={selectSquare}
        onMove={play}
        legalMovesFor={(from: Square) => snapshot.legalMoves.filter((m) => m.from === from).map((m) => m.to)}
        squareSize={squareSize}
        flipped={flipped}
        analysisMoves={arrows}
      />
      <div style={{ width: phone ? boardSize : 22, height: phone ? (evalDisplay === 'off' ? 0 : 20) : boardSize, opacity: analysisIsCurrent ? 1 : 0.45 }}>
        {evalDisplay !== 'off' && <EvalBar horizontal={phone} {...evalBar} />}
      </div>
    </div>
  )

  const moves = (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: 8 }}>
        {([
          ['Start', '⟨⟨', () => goTo(snapshot.moveTree.id), atStart],
          ['Previous move', '⟨', navPrev, atStart],
          ['Next move', '⟩', navNext, atEnd],
          ['End', '⟩⟩', () => goTo(entry && mainlineEnd(entry.node).id), atEnd],
        ] as const).map(([label, glyph, onClick, disabled]) => (
          <button key={label} className="tap" onClick={onClick} disabled={disabled} aria-label={label} title={label} style={{ ...secondaryButton, opacity: disabled ? 0.4 : 1 }}>
            {glyph}
          </button>
        ))}
      </div>
      <BookMoveHistory
        moveTree={snapshot.moveTree}
        currentNodeId={snapshot.currentNodeId}
        busy={false}
        evals={evals}
        hasSaved={false}
        onGoto={(nodeId) => goTo(nodeId)}
        onDeleteMove={removeMove}
        onPromoteMove={promoteMove}
        onRestore={() => {}}
      />
      {!atStart && (
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button className="tap" onClick={() => removeMove(snapshot.currentNodeId)} style={secondaryButton}>
            Delete from here
          </button>
          {!onMainline && (
            <button className="tap" onClick={() => promoteMove(snapshot.currentNodeId)} style={secondaryButton}>
              Make main line
            </button>
          )}
        </div>
      )}
    </div>
  )

  const info = (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12, padding: 14, background: '#fff', border: '1px solid #eae8e2', borderRadius: 12 }}>
      <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 8 }}>
        <div>
          <h1 className="serif" style={{ fontSize: 21, fontWeight: 400 }}>
            {formatSavedDate(position.createdAt)}
          </h1>
          <span style={{ fontSize: 12, color: '#6a675f' }}>{sideToMove(rootFen)} to move</span>
        </div>
        <span role="status" style={{ fontSize: 12, color: status === 'error' ? '#b34343' : '#8a8780' }}>
          {STATUS_LABEL[status]}
        </span>
      </div>
      {status === 'error' && (
        <button className="tap" onClick={() => saver.queue({}, true)} style={secondaryButton}>
          Try saving again
        </button>
      )}
      <TagField
        value={tags}
        all={allTags}
        onChange={(next) => {
          setTags(next)
          saver.queue({ tags: next }, true)
        }}
        label="Add a tag"
        allowCreate
        floating
      />
      <textarea
        value={note}
        onChange={(e) => {
          setNote(e.target.value)
          saver.queue({ note: e.target.value })
        }}
        rows={narrow ? 5 : 10}
        maxLength={10000}
        placeholder="Write a note about this position"
        aria-label="Note"
        style={{ resize: 'vertical', padding: '9px 10px', border: '1px solid #d9d6cf', borderRadius: 8, fontSize: 13.5, lineHeight: 1.5, fontFamily: 'inherit', color: '#37352f' }}
      />
      <Link href={`/?fen=${encodeURIComponent(boardState.fen)}`} className="tap" style={primaryButton}>
        Open in Analysis Board
      </Link>
      <button className="tap" onClick={remove} style={{ ...secondaryButton, color: '#a33232' }}>
        Delete
      </button>
      {deleteError && (
        <p role="alert" style={{ fontSize: 12, color: '#b34343' }}>
          {deleteError}
        </p>
      )}
    </div>
  )

  const library = (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
      <Link href="/saved-study" className="tap" style={{ ...secondaryButton, background: '#f0efe9' }}>
        ‹ All positions
      </Link>
      {around && around.total > 1 && (
        <span style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, color: '#6a675f' }}>
          {around.index + 1} of {around.total}
          {([['Previous position', '‹', around.prev], ['Next position', '›', around.next]] as const).map(([label, glyph, target]) =>
            target === undefined ? (
              <span key={label} style={{ ...square, opacity: 0.4, cursor: 'default' }}>{glyph}</span>
            ) : (
              <Link key={label} href={`/saved-study/${target}`} aria-label={label} title={label} className="tap" style={square}>
                {glyph}
              </Link>
            ),
          )}
        </span>
      )}
    </div>
  )

  if (narrow) {
    const width = phone ? boardSize : boardSize + EVAL_SLOT
    return (
      <div style={{ width, margin: '12px auto 0', display: 'flex', flexDirection: 'column', gap: 12 }}>
        {library}
        {board}
        {controls}
        {moves}
        {info}
      </div>
    )
  }

  return (
    <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'flex-start', gap: GAP, padding: '16px 24px' }}>
      <div style={{ width: INFO_WIDTH, flexShrink: 0, display: 'flex', flexDirection: 'column', gap: 12 }}>
        {library}
        {info}
      </div>
      <div style={{ flexShrink: 0 }}>{board}</div>
      <div style={{ width: MOVES_WIDTH, flexShrink: 0, display: 'flex', flexDirection: 'column', gap: 10 }}>
        {controls}
        {moves}
      </div>
    </div>
  )
}
