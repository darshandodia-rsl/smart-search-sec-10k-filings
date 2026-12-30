# Smart Search over SEC 10-K Filings (GraphRAG)

A smart search over the 10-K filings of 130 US tech companies (fiscal years 2015–2024) built with
GraphRAG. For a question, it gives an AI-generated answer, the graph facts and filing passages that
answer cites, and a check of every claim against those sources. It is a learning project, built the
way a production team would: resumable, budgeted ingestion and swappable LLM backends.

Sample Output -> [Link](https://drive.google.com/drive/folders/1433868gHZgvGY9_DUHrGXUUdPJjI3els?usp=sharing)

**Status (2026-12-15):** Phases 0–8 done: all 950 filings extracted and all 130 companies in the
graph. Next: RAGAS evaluation (7c). See [`PLAN.md`](PLAN.md) for phases and
[`PROGRESS_LOG.md`](PROGRESS_LOG.md) for the progress log.

## Inputs and outputs

- **Filings:** 950 10-K filings (one per company and fiscal year, listed in `manifest.csv`), downloaded
  from SEC EDGAR with edgar-crawler. Four sections are used: Item 1 (Business), Item 1A (Risk Factors),
  Item 7 (MD&A) and Item 7A (Market Risk), about 38M tokens in all. How to rebuild it:
  [`docs/CORPUS.md`](docs/CORPUS.md).
- **Input:** a question in natural language, typed on the web page, sent to `POST /query` or passed to
  `python -m sec10k.retrieval.answer`. Examples: "Which companies name CrowdStrike as a competitor?",
  "How many companies mention AI as a risk each year?"
- **Output:** JSON (see `QueryResponse` in `src/sec10k/api/app.py`): `answer` (Markdown with inline
  citations such as `[G3]` or `[P2]`), the numbered `sources` behind them (`[G#]` graph rows, `[C#]`
  computed rows, `[P#]` filing passages, each with company, year and section), the `route` that ran,
  `warnings`, `claim_check` findings, and tokens and time per LLM call.

## How it works

<img width="100%" alt="sec10k_pipeline" src="docs/images/pipeline.svg" />

**Ingestion**
- **Chunking:** each section is split along its own headings and risk-factor titles into 170,187
  chunks of at most 400 tokens (median 227), each with a company / year / section / heading header.
  A chunk never mixes two risk factors.
- **Structural graph (no LLM):** Neo4j holds `Company → Filing → Section → Chunk`.
- **Embeddings:** the local `BAAI/bge-base-en-v1.5` model (Apple GPU) embeds every chunk into a Neo4j
  vector index.
- **Cheap tiers before the LLM:** a dictionary of the 130 companies and a local NER model (GLiNER) flag
  the chunks that name other companies. Only those chunks (route B) and each new risk-factor title
  (route A) go to the LLM. Text repeated from an earlier year is not sent again; its facts are copied.
- **LLM extraction:** a fixed schema (6 entity types, 14 relation types, 19 risk categories, frozen at
  schema v3 / prompt v6) over 31,625 work items. Three backends run in parallel, each on whole
  companies: `openai/gpt-oss-120b` on Groq (free tier) and two workarounds for free-tier limits,
  Claude Sonnet via `claude -p` and Gemini via Antigravity `agy`. Every call is cached, rate-limited
  and budgeted, and the job store makes the run resumable.
- **Entity resolution:** rules, embeddings and an LLM judge for the unclear pairs merge names into
  7,138 entities ("NVIDIA Corp." = "NVIDIA") and add `PRODUCT_OF` / `SUBSIDIARY_OF` links
  (AWS → Amazon). Risks and themes keep each company's wording and get a cluster layer on top for
  cross-company questions (5,805 risk clusters, 405 theme clusters).
- **Fact graph:** 96,563 fact edges, one per fact and fiscal year, each with the source chunk and a
  supporting quote (99.6% of them verified against the chunk text).

**Retrieval and answering**
- **Router:** one cached LLM call (temperature 0, Pydantic-checked) picks one of 9 Cypher templates
  (`facts_of`, `named_by`, `named_by_both`, `then_later`, `topic_companies`, `topic_trend`,
  `neighbor_topic`, `top_shared_risks`, `top_named`) and fills its fields: entities, relations,
  topic, years, sections. A linker maps names to graph nodes (ticker → alias table → entity map → entity
  vector index).
- **Graph rows:** the template runs with values passed only as parameters; counts and rankings are
  computed in code.
- **Text-to-Cypher fallback:** when no template fits or a template finds nothing, LlamaIndex's
  `TextToCypherRetriever` writes a query, which runs only after a read-only check.
- **Passages:** vector search filtered by the companies, years and sections the question or the graph
  rows point to.
- **LLM:** `openai/gpt-oss-120b` on Groq writes one answer that cites a source after every claim, from
  a prompt kept under the free tier's 8K tokens per minute.
- **Claim check (no LLM):** flags statements that are uncited or don't match their sources.
- **Evaluation:** 35 benchmark questions with expected answers counted from the graph
  ([`benchmark.md`](benchmark.md)). Latest run: 18 right, 14 partly right, 3 wrong. Plain RAG and a
  stock LlamaIndex `PropertyGraphIndex` on the same graph are the baselines.

**Neo4j schema**

<img width="100%" alt="sec10k_neo4j_schema" src="docs/images/neo4j_schema.svg" />

Stack: Python 3.12, LlamaIndex (`PropertyGraphIndex`, Neo4j store), Neo4j 5.26 Community (Docker),
local bge embeddings, GLiNER, FastAPI, and a React + TypeScript (Vite) page in `ui/`.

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

### Demo
Start or stop everything a demo needs with one command each. Neither makes an LLM call; questions
are answered with the backend set by `LLM_BACKEND` in `.env` (Groq by default).

```bash
.venv/bin/python -m sec10k.demo.start   # Docker (OrbStack) + Neo4j + API/UI, waits until /health is ok
.venv/bin/python -m sec10k.demo.stop    # stops the API server and the Neo4j container (graph is kept)
```

`start` skips whatever is already running and leaves the server running in the background
(log: `data/logs/api_server.log`); then open http://127.0.0.1:8000/. `stop` leaves Docker itself running.

What every folder and module holds: [`docs/LAYOUT.md`](docs/LAYOUT.md).
