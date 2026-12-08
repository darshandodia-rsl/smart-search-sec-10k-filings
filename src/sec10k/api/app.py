"""The FastAPI application: shared resources, the health check and the question endpoint.

What it does: when the server starts, it loads the embedding model and opens the shared
Neo4j store, and keeps both for the life of the process. `/health` reports whether both
are usable. `/query` answers a question with the hybrid GraphRAG pipeline
(`retrieval/answer.py`) and returns the answer with its numbered sources and route.

Why it is needed: this is how the project is used from outside Python (the UI, the RAGAS
evaluation). Every question needs the embedding model (about 440 MB, a few seconds to load)
and the graph, so loading them once at startup keeps requests from paying that cost.

Logging: every `/query` request, including failed ones, adds one JSON object per line to
`data/logs/api_requests.jsonl` (question, route, tokens, time, status). One record per
line with named fields can be read by a program (the Phase 7c evaluation reads latency and
token use from it) as easily as by a person.

Run it from the project root:  .venv/bin/python -m sec10k.api.app
Host and port come from API_HOST / API_PORT in `.env` (default 127.0.0.1:8000).
Then open http://127.0.0.1:8000/docs for the interactive API page.

Web UI: if the React UI has been built (`cd ui && npm run build`, output in `ui/dist/`),
the same server also serves it at http://127.0.0.1:8000/, so one command runs everything.
The UI is picked up when the server starts; rebuild it, then restart the server.
"""

import json
import logging
import threading
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from neo4j.exceptions import ServiceUnavailable
from pydantic import BaseModel, Field

from sec10k.config import API_HOST, API_PORT, API_REQUEST_LOG, EMBED_MODEL, NEO4J_URI, UI_DIST
from sec10k.embeddings import get_embed_model
from sec10k.graph.store import close_shared_graph_store, shared_graph_store
from sec10k.llm.providers import BudgetExceeded
from sec10k.retrieval import answer as hybrid
from sec10k.retrieval.claim_check import summary as claim_summary

# One question at a time. Each question makes several LLM calls, and the free Groq tier
# allows only 8K tokens per minute, so two questions at once would mostly wait on each
# other or break that limit. A second request waits here until the first is done.
_answer_lock = threading.Lock()

# The request log: messages are already JSON lines, so the handler writes them unchanged.
log = logging.getLogger("sec10k.api")


def _setup_request_log() -> None:
    """Send the request log to `API_REQUEST_LOG`, once per process.

    It does not pass records on to the root logger, so uvicorn's own console output stays
    as it is and the JSON lines go only to the file.
    """
    if log.handlers:
        return
    API_REQUEST_LOG.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(API_REQUEST_LOG)
    handler.setFormatter(logging.Formatter("%(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    log.propagate = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load shared resources when the server starts and release them when it stops.

    FastAPI runs the code before `yield` once at startup and the code after it once at
    shutdown. If Neo4j is down at startup, the server still starts; the store is opened
    on the next request that needs it, and `/health` reports the problem meanwhile.
    """
    _setup_request_log()
    started = time.perf_counter()
    app.state.embed_model = get_embed_model()
    app.state.embed_load_s = round(time.perf_counter() - started, 1)
    try:
        shared_graph_store()
    except Exception:  # noqa: BLE001 - reported by /health, retried on the next request
        pass
    yield
    close_shared_graph_store()


app = FastAPI(title="SEC 10-K GraphRAG", version="0.1.0", lifespan=lifespan)


def _check_graph() -> dict:
    """Run a tiny query against Neo4j and say whether it worked.

    It asks the database each time instead of trusting startup, because a connection can
    break later (say, the Docker container stopped) or come back after failing at startup.
    """
    try:
        shared_graph_store().structured_query("RETURN 1 AS ok")
        return {"ok": True, "uri": NEO4J_URI}
    except Exception as exc:  # noqa: BLE001 - report any database failure in the response
        return {"ok": False, "uri": NEO4J_URI, "error": f"{type(exc).__name__}: {exc}"}


@app.get("/health")
def health() -> JSONResponse:
    """Report whether the service can answer questions: graph reachable, model loaded.

    Returns HTTP 200 with status "ok" when both are fine, and HTTP 503 ("service
    unavailable") with status "degraded" otherwise, so tools that only look at the status
    code still notice a problem. It makes no LLM call and costs no quota.
    """
    graph = _check_graph()
    embeddings = {"ok": app.state.embed_model is not None, "model": EMBED_MODEL,
                  "load_seconds": app.state.embed_load_s}
    ok = graph["ok"] and embeddings["ok"]
    body = {"status": "ok" if ok else "degraded", "graph": graph, "embeddings": embeddings}
    return JSONResponse(body, status_code=200 if ok else 503)


class QueryRequest(BaseModel):
    """What a caller sends to `/query`: just the question.

    The LLM backend is not chosen per request: it comes from `LLM_BACKEND` in `.env`, so a
    caller cannot spend the quota of the workaround backends (Claude, Antigravity).
    """
    question: str = Field(min_length=3, max_length=1000,
                          examples=["Who does Microsoft consider its main competitors?"])


class SourceOut(BaseModel):
    """One numbered source the answer can cite: key ("G3", "P1"), kind and its text."""
    key: str
    kind: str
    text: str


class CheckOut(BaseModel):
    """One problem the free claim check found in the answer (e.g. an uncited statement)."""
    kind: str
    statement: str
    detail: str


class TokensOut(BaseModel):
    """Tokens used by one LLM call (plan, cypher or answer); `cached` means it cost nothing."""
    input: int
    output: int
    cached: bool


class QueryResponse(BaseModel):
    """The answer and everything needed to check it.

    `sources`: the numbered context the answer cites ([G#] graph facts, [Y#] year summary,
    [C#] computed rows, [P#] filing passages). `route`: which retrieval paths ran.
    `warnings`: notes from reading the question (e.g. a name that could not be linked).
    `claim_check`: problems found by checking the answer against its own sources.
    """
    question: str
    answer: str
    question_type: str
    sources: list[SourceOut]
    route: list[str]
    warnings: list[str]
    claim_check: list[CheckOut]
    tokens: dict[str, TokensOut]
    seconds: float


@app.post("/query", response_model=QueryResponse)
def query(req: QueryRequest) -> QueryResponse:
    """Answer one question with graph facts and filing passages, citing every claim.

    Defined as a plain (not async) function: the pipeline blocks on the database and the
    LLM, so FastAPI runs it in a worker thread and the server stays responsive meanwhile
    (e.g. `/health` still answers). Errors map to HTTP codes: 429 when today's LLM token
    budget is used up, 503 when Neo4j cannot be reached. Every outcome is logged (see
    `_log_request`); requests rejected as invalid input (422) never reach this function.
    """
    record = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "request_id": uuid.uuid4().hex[:12], "endpoint": "/query", "question": req.question}
    started = time.perf_counter()
    try:
        with _answer_lock:
            a = hybrid.answer(req.question)
    except BudgetExceeded as exc:
        _log_request(record, started, 429, error=str(exc))
        raise HTTPException(429, f"LLM token budget used up for today: {exc}") from exc
    except ServiceUnavailable as exc:
        _log_request(record, started, 503, error=str(exc))
        raise HTTPException(503, f"Graph database unavailable: {exc}") from exc
    except Exception as exc:
        _log_request(record, started, 500, error=f"{type(exc).__name__}: {exc}")
        raise
    _log_request(record, started, 200, a)
    return QueryResponse(
        question=a.question, answer=a.text, question_type=a.plan.qtype,
        sources=[SourceOut(key=s.key, kind=s.kind, text=s.text) for s in a.sources],
        route=a.route, warnings=list(a.plan.warnings),
        claim_check=[CheckOut(kind=f.kind, statement=f.statement, detail=f.detail) for f in a.checks],
        tokens={k: TokensOut(input=i, output=o, cached=c) for k, (i, o, c) in a.tokens.items()},
        seconds=round(a.seconds, 2),
    )


def _log_request(record: dict, started: float, status: int,
                 a: hybrid.HybridAnswer | None = None, error: str | None = None) -> None:
    """Write one JSON line for a finished `/query` request.

    `seconds` is the whole request, including any wait for the one-question-at-a-time lock.
    `new_tokens` counts only tokens actually sent to the LLM (calls served from the cache
    cost nothing), which is what uses up the daily budget.
    """
    record |= {"status": status, "seconds": round(time.perf_counter() - started, 2)}
    if a is not None:
        record |= {
            "question_type": a.plan.qtype,
            "route": a.route,
            "tokens": {k: {"input": i, "output": o, "cached": c} for k, (i, o, c) in a.tokens.items()},
            "new_tokens": sum(i + o for i, o, c in a.tokens.values() if not c),
            "n_sources": len(a.sources),
            "claim_check": claim_summary(a.checks),
        }
    if error:
        record["error"] = error
    log.info(json.dumps(record, ensure_ascii=False))


# The built web UI, served at "/". Mounted after every API route, so /health, /query and
# /docs are matched first and everything else is looked up in ui/dist/. Skipped when the UI
# has not been built: the API works on its own (and in development the Vite server runs the UI).
if (UI_DIST / "index.html").exists():
    app.mount("/", StaticFiles(directory=UI_DIST, html=True), name="ui")


def main() -> None:
    """Start the server on API_HOST:API_PORT from `.env` (default 127.0.0.1:8000).

    The default 127.0.0.1 keeps the API off the local network; it has no login yet.
    """
    import uvicorn

    uvicorn.run(app, host=API_HOST, port=API_PORT)


if __name__ == "__main__":
    main()
