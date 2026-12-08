/**
 * Top-level component of the 10-K Smart Search UI: a search page over the
 * FastAPI service, laid out like a web search engine.
 *
 * Home page: a title and one large search box. After a search, the results page
 * shows the question in a compact search box at the top and its answer below,
 * with clickable source citations. One result is shown at a time; a new search
 * replaces it (the backend keeps no conversation memory, so questions stand alone).
 *
 * The details side panel (route, tokens, warnings, claim check, sources) is closed
 * by default. It opens only when the reader asks for it: the "Details" button or a
 * citation chip. It closes with its × button or Esc, and every new search starts
 * with it closed. The service status from `/health` is shown in the corner, since
 * no question can be answered while the graph or the embedding model is down.
 */
import { useEffect, useState } from 'react'
import { getHealth, postQuery, type HealthResponse, type QueryResponse } from './api'
import Answer from './Answer'
import ResultsPanel from './ResultsPanel'
import SearchBox from './SearchBox'

/** The current search: nothing yet (home page), waiting, answered or failed. */
type Search =
  | { status: 'idle' }
  | { status: 'loading'; question: string }
  | { status: 'done'; question: string; response: QueryResponse }
  | { status: 'error'; question: string; error: string }

/** Render the home page or the results page, plus the details panel when open. */
export default function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [healthError, setHealthError] = useState<string | null>(null)
  const [search, setSearch] = useState<Search>({ status: 'idle' })
  const [draft, setDraft] = useState('')
  const [panelOpen, setPanelOpen] = useState(false)
  const [selected, setSelected] = useState<string | null>(null)
  const busy = search.status === 'loading'

  // Ask for the service status once, when the page loads.
  useEffect(() => {
    getHealth().then(setHealth).catch((e: Error) => setHealthError(e.message))
  }, [])

  // Esc closes the details panel.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setPanelOpen(false) }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  /** Send the question in the search box; the panel starts closed for every new search. */
  async function runSearch() {
    const question = draft.trim()
    if (question.length < 3 || busy) return
    setPanelOpen(false)
    setSelected(null)
    setSearch({ status: 'loading', question })
    try {
      const response = await postQuery(question)
      setSearch({ status: 'done', question, response })
    } catch (e) {
      setSearch({ status: 'error', question, error: (e as Error).message })
    }
  }

  /** Go back to the home page (only when no answer is being made). */
  function goHome() {
    if (busy) return
    setSearch({ status: 'idle' })
    setDraft('')
    setPanelOpen(false)
    setSelected(null)
  }

  /** Open the panel on one source (from a citation chip). */
  function openSource(key: string) {
    setSelected(key)
    setPanelOpen(true)
  }

  const statusOk = health?.status === 'ok' && !healthError
  const status = (
    <span className={`status ${statusOk ? 'status-ok' : 'status-bad'}`} title={
      health ? `Graph: ${health.graph.ok ? 'reachable' : health.graph.error}\n` +
               `Embeddings: ${health.embeddings.ok ? 'loaded' : 'not loaded'}` : undefined
    }>
      {healthError ?? (health ? `Service ${health.status}` : 'Checking service…')}
    </span>
  )

  if (search.status === 'idle') {
    return (
      <div className="home">
        <div className="home-status">{status}</div>
        <div className="home-center">
          <h1 className="home-title">10-K Smart Search</h1>
          <p className="home-sub">GraphRAG over the 10-K filings of 130 US tech companies, fiscal years 2015–2024</p>
          <SearchBox value={draft} onChange={setDraft} onSubmit={runSearch} busy={busy} size="large" autoFocus />
          <p className="home-note">Each question is answered on its own, with cited sources.</p>
        </div>
      </div>
    )
  }

  const response = search.status === 'done' ? search.response : null

  return (
    <div className="results-page">
      <header className="topbar">
        <button type="button" className="logo" onClick={goHome} title="Back to the home page">
          10-K Smart Search
        </button>
        <SearchBox value={draft} onChange={setDraft} onSubmit={runSearch} busy={busy} size="compact" />
        {status}
      </header>

      <div className="results-body">
        <main className="results">
          <div className="results-inner">
            {search.status === 'loading' && (
              <div className="loading">
                <span className="dots"><i /><i /><i /></span>
                Searching the graph and filings… this can take up to a minute.
              </div>
            )}
            {search.status === 'error' && <div className="error-box">{search.error}</div>}
            {response && (
              <>
                <div className="meta">
                  <span>{response.question_type}</span>
                  <span>{response.seconds.toFixed(1)} s</span>
                  <span>{response.sources.length} sources</span>
                  <span className={response.claim_check.length ? 'meta-warn' : ''}>
                    {response.claim_check.length === 0
                      ? 'claim check passed'
                      : `${response.claim_check.length} claim-check findings`}
                  </span>
                  <button type="button" className={`details-btn${panelOpen ? ' details-btn-open' : ''}`}
                          onClick={() => setPanelOpen(!panelOpen)}>
                    {panelOpen ? 'Hide details' : 'Details'}
                  </button>
                </div>
                <Answer text={response.answer} sources={response.sources}
                        selected={panelOpen ? selected : null} onCite={openSource} />
              </>
            )}
          </div>
        </main>
        {response && panelOpen && (
          <ResultsPanel response={response} selected={selected} onSelect={setSelected}
                        onClose={() => setPanelOpen(false)} />
        )}
      </div>
    </div>
  )
}
