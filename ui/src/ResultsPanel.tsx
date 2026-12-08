/**
 * The details side panel: everything behind one answer, so a reader can see how
 * it was made and check it. It is opened by the reader (the "Details" button or a
 * citation chip) and closed with its × button.
 *
 * At the top, summary tiles show the question type the planner chose, the time
 * and the new (non-cached) tokens. Below come the tokens of each LLM call, the
 * retrieval route, the plan warnings, the claim-check findings and every numbered
 * source. Sources are grouped by kind (G graph facts, Y year summaries, C computed
 * rows, P filing passages); clicking a citation chip in the answer selects its
 * source here, which expands it and scrolls it into view.
 */
import { useEffect, useState } from 'react'
import type { QueryResponse, Source } from './api'
import { tidySpaces } from './text'

/** Source groups in display order, keyed by the first letter of the source key. */
const GROUPS: [string, string][] = [
  ['G', 'Graph facts'],
  ['Y', 'Year summaries'],
  ['C', 'Computed rows'],
  ['P', 'Filing passages'],
]

interface ResultsPanelProps {
  /** The answer whose details are shown. */
  response: QueryResponse
  /** Key of the source selected from a citation chip, if any. */
  selected: string | null
  /** Called with a source key when the reader clicks a source here. */
  onSelect: (key: string | null) => void
  /** Called when the reader closes the panel. */
  onClose: () => void
}

/** Render the details of one answer. */
export default function ResultsPanel({ response, selected, onSelect, onClose }: ResultsPanelProps) {
  const r = response
  const calls = Object.entries(r.tokens)
  const newTokens = calls.reduce((n, [, t]) => (t.cached ? n : n + t.input + t.output), 0)
  const missing = selected && !r.sources.some((s) => s.key === selected)

  // Bring the selected source into view whenever a citation chip selects it.
  useEffect(() => {
    if (selected) document.getElementById(`src-${selected}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }, [selected])

  return (
    <aside className="panel">
      <div className="panel-head">
        <h2>Details</h2>
        <button type="button" className="panel-close" onClick={onClose} aria-label="Close details" title="Close (Esc)">×</button>
      </div>
      <div className="tiles">
        <div className="tile">
          <div className="tile-label">Question type</div>
          <div className="tile-value">{r.question_type}</div>
        </div>
        <div className="tile">
          <div className="tile-label">Time</div>
          <div className="tile-value">{r.seconds.toFixed(1)} s</div>
        </div>
        <div className="tile">
          <div className="tile-label">New tokens</div>
          <div className="tile-value">{newTokens.toLocaleString()}</div>
        </div>
      </div>

      <section className="panel-section">
        <h3>Tokens per LLM call</h3>
        <table className="tokens">
          <thead>
            <tr><th>Call</th><th className="num">In</th><th className="num">Out</th><th></th></tr>
          </thead>
          <tbody>
            {calls.map(([name, t]) => (
              <tr key={name}>
                <td>{name}</td>
                <td className="num">{t.input.toLocaleString()}</td>
                <td className="num">{t.output.toLocaleString()}</td>
                <td><span className={`badge ${t.cached ? 'badge-muted' : 'badge-accent'}`}>{t.cached ? 'cached' : 'new'}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="panel-section">
        <h3>Route</h3>
        <ol className="route">
          {r.route.map((step, i) => <li key={i}>{step}</li>)}
        </ol>
      </section>

      <section className="panel-section">
        <h3>Plan warnings <span className="count">{r.warnings.length}</span></h3>
        {r.warnings.length === 0
          ? <p className="muted">None.</p>
          : r.warnings.map((w, i) => <div key={i} className="callout callout-warn">{w}</div>)}
      </section>

      <section className="panel-section">
        <h3>Claim check <span className="count">{r.claim_check.length}</span></h3>
        {r.claim_check.length === 0
          ? <p className="muted">No problems found.</p>
          : r.claim_check.map((c, i) => (
              <div key={i} className="callout callout-warn">
                <span className="badge badge-warn">{c.kind.replace(/_/g, ' ')}</span>
                <div className="clamp check-statement">{tidySpaces(c.statement)}</div>
                <div className="muted">{c.detail}</div>
              </div>
            ))}
      </section>

      <section className="panel-section">
        <h3>Sources <span className="count">{r.sources.length}</span></h3>
        {missing && <div className="callout callout-bad">The answer cites {selected}, which is not among its sources.</div>}
        {GROUPS.map(([letter, label]) => {
          const group = r.sources.filter((s) => s.key.startsWith(letter))
          if (group.length === 0) return null
          return (
            <div key={letter} className="source-group">
              <h4>{label} · {group.length}</h4>
              {group.map((s) => (
                <SourceItem key={s.key} source={s} open={s.key === selected}
                            onToggle={() => onSelect(s.key === selected ? null : s.key)} />
              ))}
            </div>
          )
        })}
      </section>
    </aside>
  )
}

interface SourceItemProps {
  source: Source
  /** Whether this source is selected (shown in full and highlighted). */
  open: boolean
  onToggle: () => void
}

/** One source card: its key, kind and text; clamped to a few lines until it is opened. */
function SourceItem({ source, open, onToggle }: SourceItemProps) {
  // A source also expands on its own click without becoming "selected" elsewhere.
  const [expanded, setExpanded] = useState(false)
  const full = open || expanded
  return (
    <div id={`src-${source.key}`} className={`source${open ? ' source-selected' : ''}`}>
      <button type="button" className="source-head" onClick={onToggle} title="Select this source">
        <span className="source-key">{source.key}</span>
        <span className="muted">{source.kind.replace(/_/g, ' ')}</span>
      </button>
      <div className={full ? 'source-text' : 'source-text clamp'} onClick={() => setExpanded(!expanded)}
           title={full ? 'Click to collapse' : 'Click to read all'}>
        {tidySpaces(source.text)}
      </div>
    </div>
  )
}
