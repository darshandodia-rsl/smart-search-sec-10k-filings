# Project layout

What each folder and module of the project holds. Back to the [README](../README.md).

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
│   ├── query.py           router: question → one template + its fields (one cached LLM call), name linker
│   ├── graph_search.py    9 Cypher templates (facts_of, named_by, topic_trend, top_shared_risks, ...)
│   ├── text_to_cypher.py  guarded LLM-written Cypher when no template fits or a template finds nothing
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

docs/                  this layout, how to rebuild the corpus, README diagrams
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
