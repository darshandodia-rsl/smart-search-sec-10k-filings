/**
 * The search box: one text field plus a search button.
 *
 * It is used twice: large and centred on the home page, and compact in the top bar
 * of the results page, so a new question can be asked from either. Enter submits.
 * While an answer is being made the button shows a spinner and nothing new can be
 * sent, because the API answers one question at a time.
 */

interface SearchBoxProps {
  value: string
  onChange: (value: string) => void
  onSubmit: () => void
  /** True while a question is being answered. */
  busy: boolean
  /** "large" on the home page, "compact" in the results top bar. */
  size: 'large' | 'compact'
  autoFocus?: boolean
}

/** Render the search field and its button. */
export default function SearchBox({ value, onChange, onSubmit, busy, size, autoFocus }: SearchBoxProps) {
  const ready = !busy && value.trim().length >= 3
  return (
    <form className={`search search-${size}`} onSubmit={(e) => { e.preventDefault(); if (ready) onSubmit() }}>
      <svg className="search-icon" viewBox="0 0 24 24" aria-hidden>
        <circle cx="11" cy="11" r="7" />
        <line x1="16.5" y1="16.5" x2="21" y2="21" />
      </svg>
      <input
        type="text"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="Ask a question about the filings…"
        maxLength={1000}
        autoFocus={autoFocus}
        aria-label="Question"
      />
      <button type="submit" className="search-go" disabled={!ready} aria-label="Search"
              title={busy ? 'Answering…' : 'Search (Enter)'}>
        {busy ? <span className="spinner" /> : '→'}
      </button>
    </form>
  )
}
