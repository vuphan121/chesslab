'use client'

import { arrowShapes } from '@/lib/engine/arrows'
import { useEffect, useState } from 'react'
import Board from '@/components/board/Board'
import TopBar from '@/components/layout/TopBar'
import BookPicker from '@/components/book/BookPicker'
import BookMoveHistory from '@/components/book/BookMoveHistory'
import BookMoveHistoryFlat from '@/components/book/BookMoveHistoryFlat'
import BookLineView from '@/components/book/BookLineView'
import EvalBar from '@/components/analysis/EvalBar'
import MaterialCorners, { MATERIAL_CORNERS_WIDTH } from '@/components/board/MaterialCorners'
import ChapterSections from '@/components/book/ChapterSections'
import ChapterDropdown from '@/components/book/ChapterDropdown'
import { GAME_LESSON_BOOKS } from '@/lib/books/gameLessonBooks'
import BookPDFViewer from '@/components/book/BookPDFViewer'
import BookPageImage from '@/components/book/BookPageImage'
import BookPageReader from '@/components/book/BookPageReader'
import { useBookDrill } from '@/hooks/useBookDrill'
import { useBookStudySession } from '@/hooks/useBookStudySession'
import { useViewportWidth, useViewportHeight, clamp } from '@/hooks/useViewportWidth'
import { sourcePageForItem } from '@/lib/books/sourcePages'
import { writeLastItem, writeLastStudied } from '@/lib/books/lastStudied'

const DESKTOP_SQUARE_SIZE = 72
const SECTIONS_WIDTH = 190
const PDF_WIDTH = 460
const NARROW_BREAKPOINT = 1360
const OUTER_PADDING = 24
const COLUMN_GAP = 16
const EVAL_SLOT_WIDTH = 30
const MATERIAL_GAP = 8

export default function BookStudyPage() {
  const {
    phase, book, loadError, loading, flatItems, current, boardState,
    busy, moveError, flipped, toggleFlipped, toggleSideToMove, showingBookPosition, toggleStartPosition, standardStartBook, lineNotes, solutionShown, revealSolution, puzzleFeedback, analysisEnabled, analysis, barAnalysis, analysisIsCurrent, analysisLoading, toggleAnalysis, completedItemIds, completionBusy, completionError, markCurrentComplete, currentPly, canStepBack, canStepForward,
    stepBack, stepForward, loadStart, goToIndex, goToMove, selectSquare,
    move, legalMovesFor, restart,
    moveEvals, savedLine, deleteMove, promoteMove, restoreSavedLine,
  } = useBookStudySession()

  const isDrill = current?.item.type === 'drill'
  const drill = useBookDrill(isDrill ? current.item.fen : null, current?.item.id ?? '')
  const viewportWidth = useViewportWidth()
  const viewportHeight = useViewportHeight()
  const [sidebarsHidden, setSidebarsHidden] = useState(false)
  const [viewSolution, setViewSolution] = useState(false)
  const currentItemId = current?.item.id
  const studiedBookId = phase === 'setup' ? undefined : book?.id
  const studiedChapterId = current?.chapterId
  useEffect(() => {
    if (studiedBookId && studiedChapterId) writeLastStudied(studiedBookId, studiedChapterId)
  }, [studiedBookId, studiedChapterId])
  useEffect(() => {
    if (studiedBookId && studiedChapterId && currentItemId) writeLastItem(studiedBookId, studiedChapterId, currentItemId)
  }, [studiedBookId, studiedChapterId, currentItemId])
  const [urlReady, setUrlReady] = useState(false)
  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    const bookId = params.get('book')
    if (!bookId) { setUrlReady(true); return }
    loadStart(bookId, undefined, params.get('item') ?? undefined).finally(() => setUrlReady(true))
  }, [loadStart])
  useEffect(() => {
    if (!urlReady) return
    const url = new URL(window.location.href)
    if (phase === 'studying' && studiedBookId && currentItemId) {
      url.searchParams.set('book', studiedBookId)
      url.searchParams.set('item', currentItemId)
    } else if (phase === 'setup') {
      url.searchParams.delete('book')
      url.searchParams.delete('item')
    } else return
    window.history.replaceState(null, '', url)
  }, [urlReady, phase, studiedBookId, currentItemId])
  useEffect(() => {
    setViewSolution(false)
  }, [currentItemId])
  useEffect(() => {
    window.localStorage.removeItem('book-study-sidebars-hidden')
  }, [])
  const toggleSidebars = () => setSidebarsHidden((value) => !value)
  const isNarrow = viewportWidth != null && viewportWidth < NARROW_BREAKPOINT
  const wideBoard = !isNarrow && sidebarsHidden
  const sideReserve = OUTER_PADDING * 2 + MATERIAL_GAP + MATERIAL_CORNERS_WIDTH + EVAL_SLOT_WIDTH + 24
  const wideSquare = clamp(
    Math.floor(Math.min((viewportWidth ?? 1400) - sideReserve, (viewportHeight ?? 900) - 130) / 8),
    DESKTOP_SQUARE_SIZE,
    112,
  )
  const squareSize = wideBoard ? wideSquare : isNarrow
    ? clamp(
        Math.floor(((viewportWidth ?? NARROW_BREAKPOINT) - 28 - MATERIAL_GAP - MATERIAL_CORNERS_WIDTH) / 8),
        38,
        DESKTOP_SQUARE_SIZE,
      )
    : DESKTOP_SQUARE_SIZE
  const boardSize = squareSize * 8

  const centerWidth = boardSize + MATERIAL_GAP + MATERIAL_CORNERS_WIDTH + EVAL_SLOT_WIDTH
  const sideExtras = MATERIAL_GAP + MATERIAL_CORNERS_WIDTH + EVAL_SLOT_WIDTH
  const shellWidth = sidebarsHidden ? centerWidth + sideExtras + OUTER_PADDING * 2 : SECTIONS_WIDTH + centerWidth + PDF_WIDTH + COLUMN_GAP * 2 + OUTER_PADDING * 2
  const frameHeight = Math.max(720, boardSize + 370)

  const chapterItems = current ? flatItems.filter((f) => f.chapterId === current.chapterId) : []
  const pdfFollowsItem = book?.id === 'chess-structures' || chapterItems.some((f) => !!f.item.solutionPage)
  const sourceChapterId = current ? current.item.sourceChapterId ?? current.chapterId : ''
  const sourcePage = current ? (viewSolution && current.item.solutionPage ? current.item.solutionPage : sourcePageForItem(book?.id ?? '', current.item.id, current.item.sourcePage)) : undefined
  const exercisePage = book?.author === 'Jacob Aagaard' && current?.item.type === 'puzzle' ? sourcePage : undefined
  const chapterStartIndex = current ? flatItems.findIndex((f) => f.chapterId === current.chapterId) : 0
  const usesDropdown = GAME_LESSON_BOOKS.has(book?.id ?? '')
  const analysisMoves = arrowShapes(
    (analysis?.lines ?? []).map((line) => ({ uci: line.uciMoves?.[0], score: line.score, mate: line.mate })),
    boardState?.turn ?? 'w',
    3,
  )

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      const tag = (event.target as HTMLElement | null)?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA') return
      if (event.key === 'ArrowLeft') { event.preventDefault(); stepBack() }
      if (event.key === 'ArrowRight') { event.preventDefault(); stepForward() }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [stepBack, stepForward])

  const topWrap: React.CSSProperties = {
    width: isNarrow ? '100%' : shellWidth,
    maxWidth: '100vw',
    margin: '0 auto',
    padding: isNarrow ? '0 14px' : `0 ${OUTER_PADDING}px`,
  }

  if (phase === 'setup') {
    return <main className="min-h-screen bg-[#e8e8e6] pb-6 sm:pb-10"><TopBar right={<span />} /><BookPicker onStart={loadStart} starting={loading} startError={loadError} /></main>
  }
  if (phase === 'done') {
    return (
      <main className="min-h-screen bg-[#e8e8e6] pb-6 sm:pb-10">
        <TopBar right={<span />} />
        <div style={{ width: 'min(480px, calc(100vw - 32px))', margin: '24px auto', background: '#fff', borderRadius: 11, boxShadow: '0 1px 3px rgba(0,0,0,.06)', padding: 28, textAlign: 'center' }}>
          <h1 className="serif" style={{ fontSize: 20, fontWeight: 500, marginBottom: 10 }}>Chapter complete</h1>
          <p style={{ fontSize: 13, color: '#7a776f', marginBottom: 20 }}>You&rsquo;ve worked through every position in {book?.title}.</p>
          <button onClick={restart} style={primaryButton}>Choose another book</button>
        </div>
      </main>
    )
  }
  if (!boardState || !book || !current) return <main className="min-h-screen bg-[#e8e8e6] pb-6 sm:pb-10"><TopBar right={<span />} /></main>

  return (
    <main className="min-h-screen bg-[#e8e8e6] pb-6 sm:pb-10" style={{ paddingBottom: 320 }}>
      <TopBar right={<span style={{ fontSize: 12, fontWeight: 600, color: '#6a675f', background: '#f0efe9', padding: '6px 13px', borderRadius: 8 }}>{book.title}</span>} />
      <div style={{ display: 'flex', padding: '4px 6px 0' }}>
        <button onClick={restart} title="Back to the book list" className="tap" style={backButton}>← Back</button>
      </div>
      <div style={{ ...topWrap, background: '#e8e8e6', marginTop: 0 }}>
        <div style={{ display: 'grid', gridTemplateColumns: isNarrow ? '1fr' : sidebarsHidden ? `${centerWidth}px` : `${SECTIONS_WIDTH}px ${centerWidth}px ${PDF_WIDTH}px`, gap: COLUMN_GAP, alignItems: 'stretch', paddingLeft: sidebarsHidden && !isNarrow ? sideExtras : 0 }}>
          {!(sidebarsHidden && !isNarrow) && <aside style={{ height: usesDropdown ? undefined : isNarrow ? 260 : frameHeight, minHeight: 0, order: isNarrow ? 1 : undefined, display: 'flex', flexDirection: 'column' }}>
            {usesDropdown ? (
              <ChapterDropdown key={current.chapterId} items={chapterItems} startIndex={chapterStartIndex} activeItemId={current.item.id} completedItemIds={completedItemIds} busy={busy} onSelect={goToIndex} />
            ) : (
              <ChapterSections items={chapterItems} startIndex={chapterStartIndex} activeItemId={current.item.id} completedItemIds={completedItemIds} busy={busy} onSelect={goToIndex} />
            )}
          </aside>}

          <section style={{ width: isNarrow ? '100%' : centerWidth, display: 'flex', flexDirection: 'column', gap: 14, alignItems: 'flex-start', order: isNarrow ? 2 : undefined }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', width: centerWidth, minHeight: 30 }}>
              <button onClick={toggleSideToMove} disabled={busy} title="Switch whose move it is (resets the position)" style={{ fontSize: 14, fontWeight: 700, color: '#37352f', background: 'none', border: 'none', padding: 0, cursor: 'pointer' }}>{boardState.turn === 'w' ? 'White' : 'Black'} to move ⇄</button>
              <div style={{ display: 'flex', gap: 7 }}>
                {standardStartBook && !isDrill && !current.item.bookStart && <button onClick={toggleStartPosition} disabled={busy} title={showingBookPosition ? 'Reset the board to the standard starting position' : "Set up the book's exercise position"} style={{ ...analysisButton, background: showingBookPosition ? '#e8f3fd' : '#fff', color: showingBookPosition ? '#2f6db0' : '#77746c' }}>{showingBookPosition ? 'Start position' : 'Book position'}</button>}
                <button onClick={markCurrentComplete} disabled={completionBusy || completedItemIds.has(current.item.id)} style={{ ...completeButton, background: completedItemIds.has(current.item.id) ? '#e5f6eb' : '#fff', color: completedItemIds.has(current.item.id) ? '#25864d' : '#427e59', borderColor: completedItemIds.has(current.item.id) ? '#b9e5c8' : '#d6e8dd' }}>
                  {completedItemIds.has(current.item.id) ? '✓ Complete' : completionBusy ? 'Saving…' : 'Mark complete'}
                </button>
                {completionError && <span title={completionError} style={{ color: '#b1453b', fontSize: 11 }}>Not saved</span>}
                {moveError && <span role="alert" title={moveError} style={{ color: '#b1453b', fontSize: 11 }}>Move failed — try again</span>}
                {current.item.solutionPage && (
                  <button
                    onClick={() => {
                      if (viewSolution) { setViewSolution(false); return }
                      setViewSolution(true)
                      if (sidebarsHidden && !isNarrow) setSidebarsHidden(false)
                      if (current.item.type === 'puzzle' && current.item.line && !solutionShown) revealSolution()
                    }}
                    title={viewSolution ? 'Back to the exercise page' : "Open the author's solution page"}
                    style={{ ...analysisButton, background: viewSolution ? '#fff5df' : '#fff', color: '#a46b15', borderColor: '#edd9ae' }}
                  >
                    {viewSolution ? 'Back to exercise' : 'View solution'}
                  </button>
                )}
                <button onClick={toggleAnalysis} title="Toggle engine analysis" style={{ ...analysisButton, background: analysisEnabled ? '#e8f3fd' : '#fff', color: analysisEnabled ? '#2f6db0' : '#77746c' }}>{analysisLoading ? 'Analyzing…' : 'Analysis'}</button>
                {!isNarrow && <button onClick={toggleSidebars} title={sidebarsHidden ? 'Show the chapter list and book PDF' : 'Hide the chapter list and book PDF and enlarge the board'} style={{ ...analysisButton, background: sidebarsHidden ? '#e8f3fd' : '#fff', color: sidebarsHidden ? '#2f6db0' : '#77746c' }}>{sidebarsHidden ? 'Show sidebars' : 'Hide sidebars'}</button>}
                <button onClick={toggleFlipped} title="Flip board" style={flipButton}>⇅</button>
              </div>
            </div>
            <div style={{ display: 'flex', gap: MATERIAL_GAP, alignItems: 'flex-start' }}>
              {isDrill && drill.boardState ? (
                <Board boardState={drill.boardState} onSquareClick={drill.selectSquare} onMove={drill.move} legalMovesFor={drill.legalMovesFor} squareSize={squareSize} flipped={drill.flipped !== flipped} analysisMoves={drill.hintMoves.map((uci) => ({ uci, scale: 1, color: 'rgba(0, 48, 136, 0.4)' }))} />
              ) : (
                <Board boardState={boardState} onSquareClick={selectSquare} onMove={move} legalMovesFor={legalMovesFor} squareSize={squareSize} flipped={flipped} analysisMoves={analysisEnabled ? analysisMoves : []} />
              )}
              <MaterialCorners pieces={(isDrill && drill.boardState ? drill.boardState : boardState).pieces} flipped={isDrill ? drill.flipped !== flipped : flipped} height={boardSize} />
              <div style={{ width: 22, opacity: analysisEnabled ? (analysisIsCurrent ? 1 : 0.45) : 0, transition: 'opacity 160ms ease', pointerEvents: 'none' }}>
                <EvalBar score={barAnalysis?.score ?? 0} mate={barAnalysis?.mate ?? 0} height={boardSize} flipped={flipped} hasEval={analysisEnabled && (!!barAnalysis?.depth || !!barAnalysis?.tablebaseCategory)} />
              </div>
            </div>
            {isDrill && (
              <div style={{ width: boardSize, display: 'flex', flexDirection: 'column', gap: 10 }}>
                <span aria-live="polite" style={{ minHeight: 20, fontSize: 13, fontWeight: 600, color: drill.feedback?.tone === 'bad' ? '#b34343' : drill.feedback?.tone === 'good' ? '#2f6db0' : '#37352f' }}>{drill.feedback?.text ?? (drill.status === 'opponent' ? 'Opponent is thinking…' : '')}</span>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <button onClick={drill.restart} style={analysisButton}>Restart</button>
                  <button onClick={drill.showHint} disabled={drill.mode === 'free'} title={drill.mode === 'free' ? 'Hints need the tablebase (7 pieces or fewer)' : 'Show the best moves'} style={{ ...analysisButton, opacity: drill.mode === 'free' ? 0.45 : 1 }}>Hint</button>
                  <span className="mono" style={{ fontSize: 12, color: '#7a776f', marginLeft: 'auto' }}>{drill.mode === 'free' ? 'Stockfish defends' : `${drill.mode === 'win' ? 'Win' : 'Hold'} · ${drill.movesLeft ?? 0} moves left · ${drill.mistakes} mistakes`}</span>
                </div>
              </div>
            )}
            {!isDrill && <div style={{ width: boardSize, display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', gap: 6 }}><button onClick={stepBack} disabled={!canStepBack} title="Previous move (←)" style={navBtn(canStepBack)}>⟨</button><button onClick={stepForward} disabled={!canStepForward} title="Next move (→)" style={navBtn(canStepForward)}>⟩</button></div>
              <span className="mono" style={{ fontSize: 12, color: '#a3a099' }}>{currentPly > 0 || canStepBack ? `ply ${currentPly}` : ' '}</span>
            </div>}
            {current.item.type === 'puzzle' && current.item.line && !solutionShown && (
              <div style={{ width: boardSize, display: 'flex', alignItems: 'center', gap: 10, fontSize: 12 }}>
                <span style={{ color: '#6a675f', flex: 1 }}>{/find the best (move|continuation)\.?$/.test(current.item.prompt) ? '' : current.item.prompt}</span>
                {puzzleFeedback?.result === 'correct' && (
                  <span style={{ fontWeight: 700, color: '#25864d' }}>
                    {`✓ ${puzzleFeedback.played} is the author's move`}
                  </span>
                )}
              </div>
            )}
            {!isDrill && <div style={{ width: boardSize }}>
              {!standardStartBook && current.item.line && (current.item.type !== 'puzzle' || solutionShown) ? (
                <BookLineView moveTree={boardState.moveTree} notes={lineNotes} currentNodeId={boardState.currentNodeId} busy={busy} onGoto={goToMove} />
              ) : (
              standardStartBook ? (
              <BookMoveHistory
                moveTree={boardState.moveTree}
                currentNodeId={boardState.currentNodeId}
                busy={busy}
                evals={moveEvals}
                hasSaved={!!savedLine}
                onGoto={goToMove}
                onDeleteMove={deleteMove}
                onPromoteMove={promoteMove}
                onRestore={restoreSavedLine}
              />
              ) : (
              <BookMoveHistoryFlat
                moveTree={boardState.moveTree}
                currentNodeId={boardState.currentNodeId}
                busy={busy}
                evals={moveEvals}
                hasSaved={!!savedLine}
                onGoto={goToMove}
                onDeleteMove={deleteMove}
                onRestore={restoreSavedLine}
              />
              )
              )}
            </div>}
          </section>

          {!(sidebarsHidden && !isNarrow) && <aside style={{ height: isNarrow ? 680 : frameHeight, minHeight: 0, order: isNarrow ? 3 : undefined }}>
            {(() => {
              const followKey = pdfFollowsItem ? `${current.item.id}:${viewSolution ? 's' : 'e'}` : 'chapter'
              const reader = (
                <BookPageReader
                  key={`${book.id}:${sourceChapterId}`}
                  bookId={book.id}
                  chapterId={sourceChapterId}
                  title="Chapter source"
                  startPage={sourcePage ?? 1}
                  targetKey={followKey}
                  fallback={<BookPDFViewer key={`${book.id}:${sourceChapterId}`} bookId={book.id} chapterId={sourceChapterId} navigationKey={followKey} sourcePage={sourcePage} />}
                />
              )
              return exercisePage ? (
                <BookPageImage key={`${book.id}:${sourceChapterId}:${current.item.id}:${exercisePage}`} bookId={book.id} chapterId={sourceChapterId} page={exercisePage} homeLabel={viewSolution ? 'Back to solution page' : 'Back to exercise page'} fallback={reader} />
              ) : reader
            })()}
          </aside>}
        </div>
      </div>
    </main>
  )
}

function navBtn(enabled: boolean): React.CSSProperties {
  return { width: 34, height: 30, border: '1px solid #eae8e2', background: '#fff', borderRadius: 6, color: enabled ? '#37352f' : '#d6d3ca', cursor: enabled ? 'pointer' : 'default', fontSize: 14 }
}

const primaryButton: React.CSSProperties = { fontSize: 13, fontWeight: 600, padding: '9px 20px', borderRadius: 8, border: 'none', background: '#4a90d9', color: '#fff', cursor: 'pointer' }
const backButton: React.CSSProperties = { height: 22, border: '1px solid #dddbd4', borderRadius: 5, background: '#fff', color: '#6a675f', padding: '0 7px', cursor: 'pointer', fontSize: 11, fontWeight: 600, lineHeight: 1 }
const flipButton: React.CSSProperties = { width: 30, height: 30, border: '1px solid #eae8e2', background: '#fff', borderRadius: 6, color: '#77746c', cursor: 'pointer', fontSize: 16, lineHeight: 1 }
const analysisButton: React.CSSProperties = { height: 30, border: '1px solid #dbe8f4', borderRadius: 6, padding: '0 9px', cursor: 'pointer', fontSize: 11, fontWeight: 700 }
const completeButton: React.CSSProperties = { height: 30, border: '1px solid', borderRadius: 6, padding: '0 9px', cursor: 'pointer', fontSize: 11, fontWeight: 700 }
