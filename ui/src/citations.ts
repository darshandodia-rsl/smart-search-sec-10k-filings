/**
 * Turns the source citations in an answer into markdown links the UI can render
 * as clickable chips.
 *
 * Answers cite their numbered sources in several written forms: [G3], [G1, P2],
 * [ G1 ], ranges such as 【G1‑G11】 or [G1-11]. The pattern below is the same one the
 * Python claim check uses (`src/sec10k/retrieval/claim_check.py`), so the UI finds
 * exactly the citations the claim check reads. Each key becomes a link to
 * `#cite-<KEY>`; a range becomes one link to its first key.
 */

// One or more source keys inside [ ] or 【 】, with optional spaces and zero-width spaces.
const CITE = /[[【]\s*​?\s*([GYPC]\d+(?:\s*[-–‑,]\s*​?[GYPC]?\d+)*)\s*[\]】]/g

/** Prefix of the link target that marks a citation (as opposed to a normal link). */
export const CITE_PREFIX = '#cite-'

/**
 * Rewrite every citation in `answer` as markdown links, e.g. "[G1, P2]" →
 * "[G1](#cite-G1)[P2](#cite-P2)" and "【G1‑G11】" → "[G1‑G11](#cite-G1)".
 */
export function linkCitations(answer: string): string {
  return answer.replace(CITE, (_match, inner: string) =>
    inner
      .split(',')
      .map((part) => part.replace(/​/g, '').trim())
      .filter(Boolean)
      .map((part) => {
        const first = part.match(/^[GYPC]\d+/)?.[0] ?? part
        return `[${part}](${CITE_PREFIX}${first})`
      })
      .join(''),
  )
}
