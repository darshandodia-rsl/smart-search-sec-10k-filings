# Smart Search over SEC 10-K Filings (GraphRAG)

A GraphRAG system over 10-K filings of 130 US tech companies (fiscal years 2015–2024,
950 filings, ~38M tokens), built with LlamaIndex and Neo4j. It is a learning project, built the way a
production team would: resumable, budgeted ingestion and swappable LLM backends.

**Status (2026-12-07):** Phases 0–7 done (ingestion, extraction pipeline, entity resolution,
hybrid retrieval, FastAPI service) and the web UI (7b). Phase 8 (full-corpus run) in progress: 115 of
130 companies extracted. Next: RAGAS evaluation (7c). See [`PLAN.md`](PLAN.md) for phases and
[`PROGRESS_LOG.md`](PROGRESS_LOG.md) for the progress log.

## Stack
- **Graph + vector store:** Neo4j 5.26 Community (Docker)
- **Embeddings:** `BAAI/bge-base-en-v1.5`, run locally (Apple Silicon GPU via MPS)
- **LLM:** swappable backend (`src/sec10k/llm/providers.py`)
  - Groq `openai/gpt-oss-120b` (free tier)
  - Claude Sonnet via `claude -p` (a workaround for free-tier limits)
  - Gemini via Google Antigravity `agy` (a second workaround, with its own quota)
- **API:** FastAPI + uvicorn
- **UI:** React + TypeScript (Vite), markdown answers via react-markdown; needs Node.js

## Setup
Requires Python 3.12, Docker (e.g. OrbStack), and optionally the `claude` and `agy` CLIs.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install -e .     # our code as the editable package `sec10k` (src/sec10k/)

cp .env.example .env          # then fill in NEO4J_PASSWORD and GROQ_API_KEY
docker compose up -d          # Neo4j browser: http://localhost:7474 (connect to bolt://localhost:7687)

.venv/bin/python -m sec10k.llm.providers   # smoke test: same prompt to all three LLM backends
```

## Run it
Every step is resumable and idempotent: re-running skips finished work. Optional `TICKER ...`
arguments limit a step to some companies.

```bash
# 1. Structural graph + chunk embeddings (no LLM)
.venv/bin/python -m sec10k.graph.structure [TICKER ...]   # Company → Filing → Section → Chunk
.venv/bin/python -m sec10k.ingest.embed [TICKER ...]      # chunk vectors into Neo4j

# 2. LLM extraction: driven by Claude Code skills (see .claude/skills/)
#    /extract-add TICKERS   queue companies (starts nothing)
#    /extract-run groq|agy|sonnet [PCT]   start the named backends
#    /extract-status        progress (read-only);  /wind-down   stop runners

# 3. Entity resolution + load facts into the graph (in this order)
.venv/bin/python -m sec10k.resolve.candidates
.venv/bin/python -m sec10k.resolve.judge --dry-run                 # estimate first (no LLM)
.venv/bin/python -m sec10k.resolve.judge --run --backend groq      # LLM judge, only new pairs (spends quota)
.venv/bin/python -m sec10k.resolve.entity_map
.venv/bin/python -m sec10k.resolve.clusters
.venv/bin/python -m sec10k.graph.facts
.venv/bin/python -m sec10k.graph.entity_embed

# 4. Ask questions
.venv/bin/python -m sec10k.retrieval.answer "question"   # command line
.venv/bin/python -m sec10k.api.app                        # API on 127.0.0.1:8000 (GET /health, POST /query)
```

### Web UI
A search page over the API: ask a question from a Google-style home page, read the answer with clickable
source citations, and open its details (question type, route, time, tokens, plan warnings, claim check,
sources) in a side panel, which stays closed until you ask for it.

```bash
cd ui && npm install && npm run build && cd ..   # once, and after every UI change
.venv/bin/python -m sec10k.api.app                # UI + API: http://127.0.0.1:8000/

# While working on the UI: live reload on http://localhost:5173 (API must be running too)
cd ui && npm run dev
```

## Layout
```
src/sec10k/            GraphRAG code, one Python package (run: .venv/bin/python -m sec10k.<module>)
├── config.py            shared paths and settings (the only place that knows where files live)
├── embeddings.py        local embedding model (bge-base), shared by ingestion and retrieval
├── llm/
│   ├── providers.py     swappable LLM backends (Groq gpt-oss-120b; workarounds: Claude via `claude -p`,
│   │                      Gemini via Antigravity), with rate limits and token budgets
│   └── llamaindex_adapter.py  lets LlamaIndex components use those backends (budgets + cache kept)
├── ingest/              pipeline
│   ├── loader.py          load + clean filings, selected via manifest.csv
│   ├── headings.py        recover section headings
│   ├── chunker.py         split sections into chunks
│   └── embed.py           embed chunks into Neo4j + vector index (resumable)
├── extract/             extraction tiers: aliases/patterns, local NER (GLiNER), LLM (`llm_extract.py`)
├── extraction_pipeline/ LLM extraction at scale: planner, job store, batcher, router, worker, progress
├── resolve/             entity resolution: names, candidate pairs, LLM judge, entity map, risk/theme clusters
├── graph/               Neo4j
│   ├── store.py           connection (LlamaIndex Neo4jPropertyGraphStore)
│   ├── structure.py       structural graph: Company → Filing → Section → Chunk
│   ├── schema.py          extraction schema: entity types, relations, risk categories
│   ├── facts.py           writes extracted facts (resolved) into the graph
│   └── entity_embed.py    entity-name vectors + full-text index (used by retrieval)
├── retrieval/           question answering
│   ├── qa.py              Phase 2 plain-RAG baseline (vector search + cited answer)
│   ├── vector_search.py   vector search, optionally filtered by company / year / section
│   ├── query.py           query understanding: question → checked query plan
│   ├── graph_search.py    graph facts for a plan (compiled Cypher, by year, ranked)
│   ├── text_to_cypher.py  guarded LLM-written Cypher for what the plan cannot express
│   ├── answer.py          hybrid GraphRAG answerer: graph + text, one cited answer
│   └── claim_check.py     free checks of an answer against its own sources (no LLM)
├── api/
│   └── app.py             FastAPI service: GET /health, POST /query, JSON request log
└── analysis/            one-off studies, not part of the pipeline

ui/                    React + TypeScript web UI (Vite)
├── vite.config.ts       dev server; proxies /api to the FastAPI service
└── src/
    ├── api.ts             typed calls to /health and /query (types mirror api/app.py)
    ├── App.tsx            home page + results page, service status, opens / closes the details panel
    ├── SearchBox.tsx      the search box (large on the home page, compact in the results top bar)
    ├── Answer.tsx         answer markdown with clickable citation chips
    ├── citations.ts       finds citations ([G3], [G1, P2], 【G1‑G11】) in an answer
    ├── text.ts            shows LLM no-break spaces as normal spaces
    └── ResultsPanel.tsx   details panel: route, time, tokens, warnings, claim check, sources

corpus/                scripts + frozen snapshot to rebuild the corpus (see below)
├── step1_candidates.py, step1b_extras.py, step2_select.py   company selection
├── step3_manifest.py    builds manifest.csv
├── spot_check.py        by-eye check of extractions
├── setup_crawler.sh     sets up edgar-crawler (+ throttle patch, config template)
├── requirements.txt     pinned versions that reproduce the corpus
└── snapshot/            frozen company list and build outputs

data/                  corpus + Neo4j data + pipeline state (git-ignored)
docker-compose.yml     Neo4j
pyproject.toml         makes src/sec10k installable; versions stay pinned in requirements.txt
requirements.txt       pinned dependencies for the project venv
.env.example           every setting; copy to .env (git-ignored) for secrets
PLAN.md                phases and plans
PROGRESS_LOG.md        progress log, one row per completed step
COMEBACK_LATER.md      open items parked for later, grouped by phase (local only, git-ignored)
benchmark.md           benchmark questions, expected answers and recorded runs per method
CLAUDE.md              working rules for Claude Code sessions
.claude/skills/        Claude Code skills that run the extraction and the working day
```

## Rebuild the corpus
The corpus (~5 GB, in `data/edgar-software-corpus/`) is not in git; it is rebuilt from SEC EDGAR.
Filings never change once filed, so freezing the **company list** is enough to get the same corpus.
That frozen list and the build outputs are in `corpus/snapshot/`.

**One-time setup** (set `SEC_USER_AGENT` in `.env` first; SEC requires a name and email):
```bash
.venv/bin/pip install -r corpus/requirements.txt
corpus/setup_crawler.sh        # edgar-crawler at a pinned commit + our rate-limit patch + config.json
```

**A. Exact rebuild from the frozen company list (recommended)**
```bash
cp corpus/snapshot/companies.csv data/edgar-software-corpus/
cp corpus/snapshot/ciks.txt      data/edgar-software-corpus/scripts/

cd data/edgar-software-corpus/edgar-crawler
../../../.venv/bin/python download_filings.py   # 10-Ks 2015–2025, throttled to 8 req/s
../../../.venv/bin/python extract_items.py      # Items 1, 1A, 7, 7A -> JSON (1,018 filings)
cd ../../..

.venv/bin/python corpus/step3_manifest.py       # keep FY2015–2024, dedupe -> manifest.csv (950)
cmp data/edgar-software-corpus/manifest.csv corpus/snapshot/manifest.csv && echo "corpus matches snapshot"
```

**B. Re-run the company selection from scratch** (replaces the two `cp` lines in A)
```bash
.venv/bin/python corpus/step1_candidates.py  # all SEC tickers -> software SIC 7370–7374 with an FY2024 10-K
.venv/bin/python corpus/step1b_extras.py     # adds PANW, FTNT, AAPL (hardware SIC codes)
.venv/bin/python corpus/step2_select.py      # fixes known data errors, ranks by public float, keeps top 130
```
SEC's live data (tickers, floats, new filings) keeps changing, so route B will **not** give
exactly the same 130 companies today; check the floats for new data errors as `step2_select.py`
does. To reproduce the original selection, copy `corpus/snapshot/step1_raw.csv` and `extra.csv`
into `data/edgar-software-corpus/scripts/` and run only `step2_select.py`.

`corpus/spot_check.py` prints 5 random extractions next to the raw filing, for a by-eye check.
