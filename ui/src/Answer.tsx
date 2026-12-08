/**
 * Shows one answer: its markdown (tables, lists, bold) with every source citation
 * turned into a small clickable chip.
 *
 * The chips are how a reader checks a claim: hovering shows the start of the cited
 * source, clicking selects it (the results panel shows the selected source in full).
 */
import Markdown, { type Components } from 'react-markdown'
import remarkGfm from 'remark-gfm'
import type { Source } from './api'
import { CITE_PREFIX, linkCitations } from './citations'
import { tidySpaces } from './text'

interface AnswerProps {
  /** The answer text as returned by `/query`. */
  text: string
  /** The answer's numbered sources, to look up what a citation points to. */
  sources: Source[]
  /** Key of the currently selected source, highlighted among the chips. */
  selected: string | null
  /** Called with a source key when its chip is clicked. */
  onCite: (key: string) => void
}

/** Render the answer's markdown with citation chips. */
export default function Answer({ text, sources, selected, onCite }: AnswerProps) {
  const byKey = new Map(sources.map((s) => [s.key, s]))

  const components: Components = {
    // Citation links become chips; any other link opens in a new tab.
    a({ href, children }) {
      if (href?.startsWith(CITE_PREFIX)) {
        const key = href.slice(CITE_PREFIX.length)
        const source = byKey.get(key)
        return (
          <button
            type="button"
            className={`cite${key === selected ? ' cite-selected' : ''}${source ? '' : ' cite-missing'}`}
            title={source ? source.text.slice(0, 300) : `Source ${key} is not in this answer's context`}
            onClick={() => onCite(key)}
          >
            {children}
          </button>
        )
      }
      return <a href={href} target="_blank" rel="noreferrer">{children}</a>
    },
  }

  return (
    <div className="answer">
      <Markdown remarkPlugins={[remarkGfm]} components={components}>
        {linkCitations(tidySpaces(text))}
      </Markdown>
    </div>
  )
}
