/**
 * The UI's only connection to the backend: typed calls to the FastAPI service.
 *
 * The types mirror the Pydantic models in `src/sec10k/api/app.py`, so the rest of
 * the UI can rely on field names being right.
 *
 * Where calls go: in development every call goes to `/api/...`, which the Vite dev
 * server forwards to FastAPI (see vite.config.ts). The production build is served by
 * FastAPI itself, so `.env.production` sets the prefix to empty and calls go straight
 * to `/health` and `/query` on the same server.
 */

/** Prefix of every API path: "/api" in development, "" in the production build. */
const BASE = import.meta.env.VITE_API_BASE ?? '/api'

/** Body of `GET /health`: whether the graph database and embedding model are ready. */
export interface HealthResponse {
  status: 'ok' | 'degraded'
  graph: { ok: boolean; uri: string; error?: string }
  embeddings: { ok: boolean; model: string; load_seconds: number | null }
}

/** One numbered source an answer can cite: key ("G3", "P1"), kind and its text. */
export interface Source {
  key: string
  kind: string
  text: string
}

/** One problem the claim check found in the answer (e.g. a number its sources lack). */
export interface Check {
  kind: string
  statement: string
  detail: string
}

/** Tokens used by one LLM call; `cached` means it was served from the cache (free). */
export interface Tokens {
  input: number
  output: number
  cached: boolean
}

/** Body of a successful `POST /query`: the answer plus everything used to make it. */
export interface QueryResponse {
  question: string
  answer: string
  question_type: string
  sources: Source[]
  route: string[]
  warnings: string[]
  claim_check: Check[]
  tokens: Record<string, Tokens>
  seconds: number
}

/**
 * Fetch the service status.
 *
 * `/health` answers 200 when ready and 503 when degraded, but both carry the same
 * JSON body, so the body is returned for either code. Any other failure (server not
 * running, proxy error) is thrown as an Error for the caller to show.
 */
export async function getHealth(): Promise<HealthResponse> {
  const res = await fetch(`${BASE}/health`)
  if (res.status !== 200 && res.status !== 503) {
    throw new Error(`API not reachable (HTTP ${res.status}). Is the FastAPI server running?`)
  }
  return (await res.json()) as HealthResponse
}

/**
 * Ask one question and return the answer.
 *
 * The API answers one question at a time and may take tens of seconds. Its error
 * codes are turned into messages a user can act on: 429 (today's LLM token budget
 * is used up), 503 (graph database down), 422 (question too short or too long);
 * anything else shows the server's own error text.
 */
export async function postQuery(question: string): Promise<QueryResponse> {
  let res: Response
  try {
    res = await fetch(`${BASE}/query`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question }),
    })
  } catch {
    throw new Error('Could not reach the server. Is it still running?')
  }
  if (res.ok) return (await res.json()) as QueryResponse

  // FastAPI puts the reason in `detail`; the proxy sends no JSON when the API is down.
  const body = await res.json().catch(() => null)
  const detail = typeof body?.detail === 'string' ? body.detail : ''
  switch (res.status) {
    case 429:
      throw new Error(`Today's LLM token budget is used up. Try again tomorrow. (${detail})`)
    case 503:
      throw new Error(`The graph database is unavailable. Is Neo4j running? (${detail})`)
    case 422:
      throw new Error('The question must be between 3 and 1,000 characters.')
    default:
      throw new Error(
        body ? `The server failed to answer (HTTP ${res.status}). ${detail}`
             : 'The API is not reachable. Is the FastAPI server running?',
      )
  }
}
