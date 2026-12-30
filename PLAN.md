# GraphRAG over SEC 10-K filings: Phase Plan

Each phase ends with something you can **run and see**. Don't start a phase until the previous
one works. Exception: the long extraction run (Phase 8) continues in the background while
Phases 5–7 are built, once the development slice exists (see Phase 4).

## The core problem in one paragraph
Having an LLM read all ~38M tokens once would take ~6 months on the free API (200K tokens/day),
and weeks even with the Claude workaround. So the plan is built around **spending LLM tokens only
where they add value**:
- Do everything that doesn't need an LLM (structure, chunking, embeddings) without one.
- Skip text we've already processed. 10-Ks repeat a lot from year to year, so we only send
  *new or changed* paragraphs to the LLM.
- Make the pipeline resumable and budgeted, so it can run for weeks without wasting quota.

---

## Phase 0: Setup ✅ Completed 2026-11-24
**Goal:** a working environment and a "hello world" for every component.
- git repo, Python environment, project folder layout
- Docker + Neo4j running; open the Neo4j browser
- Local embedding model loads and embeds a sentence
- **LLM provider interface** with two backends: gpt-oss (free API) and Claude (`claude -p`).
  Both answer the same test prompt.

**You'll learn:** why we put LLMs behind an interface; how `claude -p` works as a backend.

> **Finding (2026-11-24):** `claude -p` works on the Pro plan. But a 2-token prompt used ~26K
> tokens of overhead (Claude Code's system prompt + tools + our CLAUDE.md), and it defaulted to Opus.
> In Phase 0, test: a cheaper model (`--model`), replacing the system prompt, disabling tools,
> running from a folder without CLAUDE.md, and batching several chunks per call. Check flags
> with `claude --help`.

## Phase 1: Know the data ✅ Completed 2026-11-24
**Goal:** understand the corpus before designing anything.
- Load all filings, check section quality (empty or broken sections, leftover HTML, tables)
- Measure: tokens per section, per company, per year
- **Measure year-over-year repetition** (how much of a 2023 risk section also appears in 2022).
  This number tells us how much LLM budget the "only process changes" trick saves.

**You'll learn:** why data profiling comes first and drives the cost estimates.

> **Results** (`src/sec10k/analysis/profile_corpus.py`, details in `data/profile/`):
> - Quality: 3 broken sections (EVTC 2023 Item 1, ALRM 2015 Item 7A, DBX 2022 Item 1A) → trim/skip
>   in the Phase 2 loader. Page footers in ~5% of sections, flattened tables in 17 MD&As. No HTML.
> - Size: **37.7M tokens** (gpt-oss tokenizer). Item 1A = 49%, Item 7 = 29%, Item 1 = 20%.
> - Repetition vs previous filing: 33% at paragraph level, **57% at sentence level**.
> - Cost: Claude tokenizer = 1.62× gpt-oss. Days to finish with both backends: ~21–30 without a
>   filter, **~6–15** if the Phase 3 filter keeps 30–50% of chunks (filter share, prompt/output sizes
>   and real Claude Pro capacity still to be measured).

## Phase 2: Structural graph + vector baseline (no LLM) ✅ Completed 2026-11-25
**Goal:** a working plain RAG system, used as the baseline to compare against.
- Structural graph straight from metadata: `Company → Filing → Section → Chunk`
- Chunking strategy (section-aware, sized for both embedding and extraction)
- Embed every chunk locally and store in a Neo4j vector index
- Simple vector-search Q&A

**You'll learn:** chunking trade-offs; how much you get "for free" without any LLM extraction.

## Phase 3: Graph schema + extraction prototype ✅ Completed 2026-11-26
**Goal:** decide *what* the graph holds, and test LLM extraction on a few filings.
- Schema built for your question types: relationships (competitors, suppliers, customers,
  partners), risks, products/segments and themes, all tagged with the fiscal year
  (for change over time)
- **Cheap extraction tiers first (no LLM), run on every chunk:**
  - *Tier 2, pattern/dictionary:* match our 130 known companies (names, tickers) and
    phrases like "competitors include…" → `MENTIONS` edges
  - *Tier 3, local NLP model* (e.g. spaCy or GLiNER): find other companies, products and places
- **Use tiers 2–3 as a filter:** only chunks likely to hold a relationship (e.g. 2+ entities)
  go to the LLM; boilerplate is skipped. Measure how much LLM usage this saves.
- Extraction prompt with a strict output format (schema-guided), using LlamaIndex
- Run it on ~3 filings, inspect the results by hand, iterate on the prompt
- Measure **tokens per chunk** to get a real full-corpus cost estimate

**You'll learn:** schema-guided vs free-form extraction; why the schema follows from the questions;
the tiered "cheapest method that's good enough" approach (structure → patterns → local NLP → LLM).

## Phase 4: Production ingestion pipeline ✅ Completed 2026-11-26
**Goal:** the full-corpus pipeline, built properly. Each step is one stage of the pipeline, in the
order data flows through it (so the pipeline diagram follows this list):

```
manifest → 4.1 planner → 4.2 job store → 4.3 batcher → 4.4 router → 4.5 worker → 4.6 graph writer
                                                                         ↓
                                                             4.7 progress + alerts
```
- ✅ **4.1 Work planner:** pick a wave of filings from `manifest.csv` (in priority order: the
  development slice comes first, see below). For each filing, build its work items: new risk
  titles (route A) and new or flagged chunks (route B). **Change detection** happens here: text
  unchanged from the previous year never becomes a work item
- ✅ **4.2 Job store:** every work item gets a status (pending / running / done / failed) and an
  attempt count, saved to disk, so a crash or sleep resumes where it stopped (**resumable**)
- ✅ **4.3 Batcher:** groups pending items into requests (50 titles per route-A call, 8 chunks per
  route-B call; 25 / 4 on Groq), one company per batch, across its fiscal years, so the prompt
  overhead is paid once per batch
- ✅ **4.4 Backend router:** backends run **in parallel**, each on whole companies (taxi rank:
  a free backend claims the next company in priority order and keeps it). Gates per backend:
  Groq daily budget (per API key), Antigravity 5-hour ≥ 95% / weekly ≥ 90%, Sonnet schedule
  (night + weekly < 75%; daytime only with the user's allowance; never at weekly ≥ 90% unless
  overridden)
- ✅ **4.5 Worker:** sends the batch (through the **LLM cache**, never pay twice), validates the
  answer, **retries** with backoff on errors, then marks items done or failed (with the reason
  logged). Re-running a finished batch costs nothing (**idempotent**)
- ✅ **4.6 Graph writer:** loads validated facts into Neo4j, linked to their chunk and fiscal year.
  Uses merge-style writes so re-runs never create duplicates
- ✅ **4.7 Progress + alerts:** per-batch log, totals, ETA; push events (gates, company done, errors,
  hourly summary, run stopped); one status command
- ✅ **4.8 Run skills:** `/extract-run`, `/extract-sonnet`, `/extract-status`, invocable only by the
  user; every runner start under `caffeinate -i`; graceful stop by SIGINT/SIGTERM
- ✅ **4.9 First wave:** PANW CRWD TENB RPD QLYS × first 2 years end to end (started by the
  user), checked by hand, loaded into Neo4j
- ✅ **4.9 Tuning + freeze:** prompt v4 → v6, schema v1 → v3 (new risk categories, `INTEGRATES_WITH`,
  no "Item 1A" titles), `jobs replan` for selective re-extraction, per-account Groq budget;
  **schema v3 / prompt v6 frozen**
- ✅ **4.10 Stop-when-blocked:** `/extract-run` stops each backend when its limits block it; the
  user restarts it once they are restored
- ✅ **4.11 `--with-sonnet`:** opt-in Sonnet runner from `/extract-run` (also stop-when-blocked)
- ✅ **4.12 Queue + per-backend runners:** `/extract-add TICKERS` queues companies; `/extract-run groq|agy|sonnet [PCT]`
  starts exactly the named backends, one runner process each (replaces 4.11's flag and `/extract-sonnet`)

**You'll learn:** idempotency, backpressure, and how real ingestion survives crashes and limits.

### Milestone: development slice → start Phases 5–7 in parallel
The full-corpus extraction takes weeks, so later phases don't wait for it. Once Phase 4 works
(4.9 done), the runner extracts a **development slice** first, then keeps going in the background
(Phase 8) while we build Phases 5–7 on the data that exists.
- **Slice (proposed, 17 companies, all years):** the security group PANW CRWD TENB RPD QLYS FTNT
  ZS OKTA NET S VRNS + the companies they name most: MSFT GOOGL GEN CRM ORCL NOW. Covers every
  question type: relationships between corpus companies, multi-hop, cross-company and change
  over time. ~138 filings left; **≈3.3M LLM tokens** (measured on wave 1), about **6–7 days**
  with Groq + Antigravity, ~4–5 with Sonnet nights (the earlier "1–2 days" was too optimistic)
- **"Sufficient data" = the slice is done** and spot-checked
- **Status (2026-11-27):** slice **extracted** (4,838 / 4,838 items, 0 failed, done 01:33 IST, about
  one night with all three backends in parallel); **not yet spot-checked, not yet loaded into Neo4j**
- **Rule for Phases 5–7:** their steps must be **re-runnable** as new filings arrive (entity
  resolution merges new entities into existing ones; retrieval is never tuned to the slice only)
- **Watch memory:** the background run and our development share the 16 GB laptop

## Phase 5: Entity resolution ✅ Completed 2026-11-27
**Goal:** one node per real-world thing.
- "NVIDIA", "NVIDIA Corporation" and "Nvidia Corp." → one entity; link to `companies.csv` (CIK/ticker)
- Merge duplicate risks and themes using embeddings and rules

**Decisions (user, 2026-11-27):**
- Resolution is a step **before** the graph writer: a canonical-name map (alias → one entity) that
  `graph/facts.py` looks up, so it re-runs as new filings arrive (no one-off merges inside Neo4j)
- Rules + embeddings first; **an LLM judges only the leftover unclear pairs** (small, cached; runs
  only when the user says so)
- Risks and themes: keep each company's node as written and add a **cluster layer** on top
  (e.g. `Risk → RiskCluster`) for cross-company queries
- The dev-slice spot-check is folded into 5.1 (looking at the entity names)
- **5.2 design** (diagram `~/Desktop/sec10k_entity_resolution.png`): input = names in the job store
  results; stages rules → hand overrides (CSV in git, always win) → alias table → candidate pairs
  (bge embeddings, same first word, type clashes) → LLM judge per pair (SAME / PRODUCT_OF /
  SUBSIDIARY_OF / DIFFERENT, cached); output = generated entity map CSV in `data/` with the method
  of every decision; `graph.facts` looks names up in it (unknown names: as today)
- Resolution links become graph edges `PRODUCT_OF` / `SUBSIDIARY_OF` (origin = resolution; the
  extraction schema stays frozen); a subsidiary keeps its own node (AWS → Amazon)
- **5.7 risk/theme clusters (user, 2026-11-27):** cluster across all categories (a cluster takes
  its majority category), bge similarity ≥ 0.85, average linkage; cluster named after its most
  central member (no LLM); clusters rebuilt from scratch on every run (graph is a view); same
  method for themes; `scipy` pinned in `requirements.txt`

**Steps (all ✅, details in the progress log):**
```
job store results → names (stages 1–3) → candidates (4) → LLM judge (5) → entity_map ─┐
                  → risk/theme names → clusters ──────────────────────────────────────┴→ graph.facts → Neo4j
```
- ✅ **5.1 Survey + spot-check:** `analysis/entity_names.py`; dev slice spot-check 13 / 15 facts correct
- ✅ **5.2 Design** (diagram on the Desktop, decisions above)
- ✅ **5.3 Stages 1–4** (`resolve/names.py`, `resolve/candidates.py`): rule key, spacing and version
  rules, alias table, hand overrides, prefix + embedding candidate pairs, LLM scope (`to_llm`)
- ✅ **5.4 LLM judge** (`resolve/judge.py`): per-pair decisions in `data/resolution/decisions.csv`,
  run on Sonnet (540 pairs, 22 calls); re-runs only send new pairs
- ✅ **5.5 Entity map** (`resolve/entity_map.py`): union-find over SAME chains + corpus aliases,
  canonical ids/names/types, PRODUCT_OF / SUBSIDIARY_OF links, conflicts reported
- ✅ **5.6 Graph writer uses the map** (`resolve/keys.py`, `graph/facts.py`): corpus companies land
  on their structural nodes, links written as edges
- ✅ **5.7 Risk/theme clusters** (`analysis/risk_names.py`, `resolve/clusters.py`): RiskCluster /
  ThemeCluster nodes with IN_CLUSTER edges
- ✅ **5.8 Geography names** (`resolve/geography_aliases.csv` + "N countries" rule)
- ✅ **5.9 Full pipeline incl. SNAP** (all 37 companies in the job store)
- ✅ **5.10–5.12 Fixes:** products named like their corpus company get their own node (Facebook
  app → Meta), self-loop facts dropped

**Result (37 companies):** 28.8K fact edges; Company nodes 1,124 → 727, Product 1,433 → 1,346,
Geography 105 → 72; 340 product/subsidiary links; risks 4,892 → 1,824 clusters (74% of risk edges
in clusters shared by >1 company, vs 22% with exact wording); themes 178 → 142; 0 conflicts,
0 self-loops. **To re-run when new filings arrive:** `resolve.candidates` → `resolve.judge --run`
(only new pairs; user starts it) → `resolve.entity_map` → `resolve.clusters` → `graph.facts` →
`graph.entity_embed` (entity-name vectors + full-text index for retrieval, added in Phase 6).
**Parked:** parents with unrelated names (Instagram → Meta, LinkedIn → Microsoft), item 20 in
`COMEBACK_LATER.md`.

**You'll learn:** why entity resolution makes or breaks GraphRAG quality.

## Phase 6: Retrieval ✅ Completed 2026-12-04
**Goal:** answer all four question types.
- Hybrid retrieval: vector search + graph traversal + text-to-Cypher
- Time-aware queries (compare years)
- Cross-company queries (aggregate across the graph)
- Answers cite their sources (company, year, section)
- Compare against the Phase 2 baseline on a handful of questions

**Decisions (user, 2026-11-30):** Cypher templates first, text-to-Cypher as fallback; thin own
retrieval code on LlamaIndex's Neo4j store (its `TextToCypherRetriever` tried in 6.5); answers on Groq.
**No agentic RAG** (user, 2026-11-30): a fixed pipeline (understand → retrieve → answer); the LLM
does not pick tools or loop. Keep Phase 6 to GraphRAG.

**Steps:**
- ✅ **6.1 Question set:** Q4–Q10 added to `benchmark.md` (relationship, multi-hop, cross-company,
  change over time) with expected answers checked in the graph (62 companies)
- ✅ 6.2 Query understanding, **LLM-based** (user, 2026-11-30): one cached Groq call turns the question into
  JSON (entities, pattern steps `(subject, relation, object)` with `?x` for unknowns, years, compare,
  sections, rank_by, unexpressed, topic, topic alternatives; prompt now **v7**); our code links names (alias table → entity
  map → geography aliases → entity vector index), validates steps against `VALIDATION_SCHEMA`, derives
  the question type from the steps and splits places out of risk topics; regex only to check years
  - ✅ 6.2a Entity name embeddings (`graph/entity_embed.py`)
  - ✅ 6.2b Linker + validation (`retrieval/query.py`, no LLM)
  - ✅ 6.2c Prompt + LLM parse on the 10 benchmark questions + tricky variants
- ✅ 6.3 Filtered vector search (company / year / section)
- ✅ 6.4 Graph retrieval (`retrieval/graph_search.py`): validated steps compiled into Cypher (values only as
  parameters), competitor/partner both directions, hybrid topics (vector + full-text) + clusters,
  same-filing joins through shared non-company nodes, facts / by_year / ranked
- ✅ 6.5 Text-to-Cypher fallback (`retrieval/text_to_cypher.py`): LlamaIndex `TextToCypherRetriever` with its
  default prompt + auto schema; ours: LLM adapter, read-only validator, name hints; triggers on lost structure
- ✅ 6.6 Hybrid answerer (`retrieval/answer.py`): plan → graph → Cypher (if triggered) → filtered vector
  search → typed sources [G#]/[Y#]/[C#]/[P#] → one cited answer; facts per direction, full per-year lists,
  totals and 'not shown' counts written into the sources by code
- ✅ 6.7 Benchmark run 2 vs the Phase 2 baseline (2026-12-04: 6 of 10 right or nearly right, 2 partly, 2 failed; see `benchmark.md` Run 2), then fixes and re-tests (6.7a–t, Runs 2b / 2c). **Carried forward:** recount expected answers Q1–Q25 on the 96-company graph, then Run 3 on all 25 questions
- ✅ 6.8 Retrieval rewrite on templates (user, 2026-12-10; benchmark 2026-12-11): the 6.2 planner and 6.4
  compiler replaced by a **router** (one cached Groq call, temperature 0, Pydantic-checked reading: template,
  entities, exclude, relations, topic + alternatives, years, sections) + the kept linker, and **9 Cypher
  templates** in `graph_search.py` (facts_of, named_by, named_by_both, then_later, topic_companies,
  topic_trend, neighbor_topic, top_shared_risks, top_named). Text-to-Cypher runs when the router picks
  "cypher" or a template returns no rows. Retrieval code 1,906 → 1,108 lines. Benchmark Run 6, Q1–Q35:
  **18 ✅, 14 ⚠️, 3 ❌** (`benchmark.md`). Visual guide adapted 2026-12-15. **Open:** 7 proposed fixes
  (answer misreading JSON rows, two-part questions, context budget, eager sections, product expansion,
  weak text-to-Cypher rows, held-out questions), user to decide

**You'll learn:** when graph retrieval beats vector search, and when it doesn't.

## Phase 7: FastAPI service ✅ Completed 2026-12-07
**Goal:** deployable API.
- `/query` endpoint, `/health` (ingestion status endpoint **dropped**, user 2026-12-07: not needed)
- Config via environment variables, structured logging

**Decisions (user, 2026-12-07):** `/query` answers **one question at a time** (lock; Groq's 8K TPM); the
**LLM backend comes from `.env`** only, never per request; **errors map to HTTP codes** (429 budget, 503
Neo4j down, 422 bad input); endpoints are **plain `def`, not `async`** (the pipeline blocks, so FastAPI runs
it in a worker thread).

**Steps:**
- ✅ **7.1 App skeleton + `/health`** (`api/app.py`): lifespan loads the embedding model and opens one Neo4j
  connection at startup (server still starts if Neo4j is down); `/health` runs `RETURN 1` each call and
  returns 200 `ok` or 503 `degraded`. Run: `.venv/bin/python -m sec10k.api.app` (127.0.0.1:8000)
- ✅ **7.2 `/query`** (POST `{question}`): runs `answer.answer`, returns answer, question type, numbered sources,
  route, plan warnings, claim-check findings, tokens per call, seconds. One question at a time (lock: Groq's 8K
  TPM); backend only from `.env`; 429 on token budget, 503 on Neo4j down, 422 on bad input. Retrieval and the
  API share one Neo4j store per process (`graph.store.shared_graph_store`)
- ✅ **7.3 Config + structured logging**: `API_HOST` / `API_PORT` from `.env` (in `config.py`, `.env.example`);
  every `/query` request (200 / 429 / 503 / 500) adds one JSON line to `data/logs/api_requests.jsonl`
  (ts, request_id, question, status, seconds, question type, route, tokens per call, `new_tokens`, sources, claim check, error)

## Phase 7b: UI (added 2026-12-04, user) ✅ Completed 2026-12-07
**Goal:** a simple front end on the Phase 7 API (ask a question, see the answer with its
sources and route).

**Decisions (user, 2026-12-07):** **React + TypeScript** (Vite) in `ui/`; ~~Claude-style chat window~~ →
**search page** (user, later the same day): a Google-style home page (title + one large search box), then a
results page with the search box in a top bar and one answer (a new search replaces it). Details in a **side
panel, closed by default**, opened only by the reader ("Details" button or a citation chip), closed with × /
Esc, closed again on every new search (answer type, route, time, tokens, plan warnings, claim check,
sources; a `[G3]` citation highlights its source). Dev server proxies `/api` → FastAPI (no CORS change to the API); plain CSS, no UI
library; each question stands alone (the API has no conversation memory).

**Steps:**
- ✅ **7b.1 Scaffold + `/health`**: Vite react-ts template, demo files removed; `vite.config.ts` proxy
  (`SEC10K_API_URL` overrides 127.0.0.1:8000); `src/api.ts` typed client; page shows service status.
  Run: API as in Phase 7, then `cd ui && npm run dev` → http://localhost:5173
- ✅ **7b.2 Chat:** input box (Enter sends, Shift+Enter new line), `/query` call, loading state, 429 / 503 /
  422 messages; answers rendered as markdown (**react-markdown + remark-gfm**, user 2026-12-07: answers use
  tables and bold); citations in every form the claim check reads become chips (hover = source start, click =
  select); status dot in the header from `/health`
- ✅ **7b.3 Results side panel** (`src/ResultsPanel.tsx`): question type, time, new tokens, tokens per LLM call
  (cached / new), route, plan warnings, claim-check findings, sources grouped G / Y / C / P (clamped to 3
  lines, click to expand); a citation chip selects, expands and scrolls to its source; the panel follows the
  newest answer or the turn last clicked; below 900 px it moves under the chat
- ✅ **7b.4 One command + README:** `cd ui && npm run build` once; then `.venv/bin/python -m sec10k.api.app`
  serves UI + API on http://127.0.0.1:8000/ (`ui/dist` mounted at `/` after the API routes, only if built).
  The build calls `/health`, `/query` directly (`ui/.env.production`: `VITE_API_BASE=`), dev keeps `/api` +
  proxy, so the API's paths are unchanged. `npm run dev` (localhost:5173) for live reload while editing

## Phase 7c: Evaluation with RAGAS (added 2026-12-04, user: after FastAPI and the UI)
**Goal:** measured quality instead of hand checks, run against the API on the benchmark set.
- **RAGAS metrics:** faithfulness (claims supported by the sources; this is the LLM claim judge,
  so it is not built separately in Phase 6), answer relevancy, context precision, context
  recall and answer correctness (the last two need reference answers)
- **Retrieval metrics:** Recall@k / Hit@k, Precision@k, MRR, nDCG@k for passages; need relevance
  labels per question (hand-labelled, or LLM-labelled and checked by the user)
- **Citation precision / recall**; **GraphRAG-specific:** entity-linking accuracy, plan accuracy
  (incl. direction stability across prompt versions), text-to-Cypher execution accuracy,
  extraction precision / recall on a hand-labelled sample, graph coverage
- **Operational:** latency p50 / p95, tokens per answer, cache hit rate
- Budget: RAGAS faithfulness makes several LLM calls per answer; fine for ~10 benchmark
  questions on Groq, not for every request. Expected answers so far are counted from the graph
  itself, so they measure "returns what the graph holds", not "what the filings say"

**Status (2026-12-17): RAGAS part done (Eval Run 1).** Decided (user): 3 metrics (faithfulness,
context recall, answer correctness); context precision and answer relevancy skipped (graph rows
have no meaningful rank; relevancy penalizes correct "filings don't say" answers). Answers
collected in-process via `answer.answer()` (the judge needs full source text; `/query` runs the
same function). Judge: Claude Sonnet via `claude -p` (workaround, night window), after smoke and
planted-error tests on Groq, Hydrogen and Sonnet. Code: `src/sec10k/analysis/ragas_eval.py`
(`collect`, `score`); references `eval/references.json`.
- ✅ Results on Q1–Q35: faithfulness 0.865, context recall 0.669, answer correctness 0.564;
  answer correctness tracks the hand grades (Spearman ρ +0.71). Details and the score-based fix
  ranking: `benchmark.md`, "Eval Run 1"
- Not done: retrieval metrics (need relevance labels), citation metrics, GraphRAG-specific and
  operational metrics above

## Phase 8: Full-corpus run ✅ Completed 2026-12-09
**Goal:** process all 950 filings (from `manifest.csv`) in waves until done.
- Run waves as quota allows, monitor progress, spot-check quality
- **Status (2026-11-27 14:00 IST):** 37 of 130 companies in the job store, **304 of 950 filings (32%)**;
  9,500 / 9,567 items done, 0 failed. **Done (36):** PANW CRWD TENB RPD QLYS FTNT ZS OKTA NET S VRNS
  MSFT GEN GOOGL CRM ORCL NOW AAPL META ADBE INTU ADP CDNS SNPS ADSK WDAY SHOP PLTR HUBS TEAM ZM TWLO
  MDB DDOG SNOW PINS. **In progress:** SNAP (67 route-B items left, Antigravity, after its 5-hour reset).
  Per backend: Sonnet 23 companies, Antigravity 12, Groq 2. Loaded into Neo4j: all 37 companies in the
  job store incl. SNAP, with entity resolution + clusters (2026-11-27 18:10)
- **Status (2026-12-03, read from the job store):** **78 of 130 companies, 620 of 950 filings (65%)**;
  72 companies fully done; VRSN 64 items pending; failed items: FIVN 4, GDDY 8, GTLB 14, MTCH 8, VRSK 8.
  **Loaded into Neo4j: 62 companies** (2026-11-30, full resolution incl. judge + clusters + entity
  embeddings). Done but **not yet loaded (13):** CTSH EPAM FDS GWRE JKHY MANH OTEX PTC SSNC TTWO TYL
  VEEV XYZ (load = the Phase 5 re-run order; the judge step needs the user's go)
- **Status (2026-12-04, read from the job store):** **96 of 130 companies, 739 of 950 filings (78%)**;
  95 companies fully done, RBLX 28 items pending, 0 failed. **Loaded into Neo4j: all 96** (Phase 5
  re-run 2026-12-04, incl. RBLX's partial results: reload RBLX alone once it finishes).
  73,770 fact edges (99.6% verified). Not yet in the job store: 34 companies
- **Status (2026-12-07 14:45 IST, read from the job store):** **115 of 130 companies** queued and claimed;
  31,191 / 31,625 items done (99%), **0 failed**. Only PPLI route B is open (434 items, owned by Groq).
  Added this day: APPF DUOL SAIC DOCS TEM KD (6 companies) and INTA MBLY MQ (3). **Not yet queued (15):**
  QTWO ACIW DJT NCNO AGYS LIF BLKB AUR PRGS ALRM TRIP APLD YOU NTCT EVTC. **Not yet loaded into Neo4j:**
  every company finished after the 96-company load
- **Status (2026-12-08 16:45 IST, read from the job store and Neo4j): extraction complete.** **130 of 130
  companies, 950 of 950 filings**; 36,711 / 36,711 extract items done (31,842 more reused without an LLM
  call), **0 failed**, queue empty, no runner alive. Companies per backend: Antigravity 58, Sonnet 55,
  Groq 17. This day: BLKB PRGS EVTC NTCT (Antigravity), TRIP ALRM (Sonnet), PPLI finished (Groq).
  **Neo4j:** structure (filings, chunks, embeddings) loaded for all 130 companies; **fact edges only for the
  same 96 companies as on 2026-12-04** (73,770 edges). **Not yet loaded (34):** ACIW AGYS ALRM APLD APPF AUR
  BLKB BSY CARG CCC CERT CLVT DJT DOCS DUOL DXC EVTC INTA KD LIF MBLY MQ NCNO NTCT PPLI PRGS QTWO SAIC SPT
  TEM TRIP U VERX YOU (load = `graph.facts`, then the Phase 5 re-run order; the judge step needs the
  user's go). **RBLX is only partly loaded** (checked 2026-12-08): it finished 2026-12-05, after its
  2026-12-04 load, so FY2024 is incomplete (22 of 119 route-B chunks with facts missing from the edges, all in
  filing 0001315098-25-000033; 68 FY2024 edges against ~210 for each of FY2021-2023). Reload it
  (`graph.facts RBLX`) together with the 34 pending companies (user's choice). **Known
  limit (user: leave it):** Groq's 17 companies likely miss Route B facts, see the 2026-12-08 control tests
  in the progress log
- **Status (2026-12-09 00:40 IST): all 130 companies loaded into Neo4j** with the full Phase 5 re-run
  (candidates → judge on Sonnet, 484 new pairs → entity map + 6 overrides, 0 conflicts → clusters →
  `graph.facts` → `graph.entity_embed`): 96,563 fact edges (99.6% verified), 118,012 mentions, 5,805 risk /
  405 theme clusters, 7,138 resolved Company/Product entities, RBLX complete

---

## Open questions (decide when we get there)
- Evaluation suite: **decided 2026-12-04:** RAGAS + retrieval metrics in Phase 7c, after FastAPI and the UI.

**Resolved (2026-11-24):** Python 3.12 in one root `.venv`; code in `src/`, corpus in
`data/edgar-software-corpus/`; free API = Groq.

---

## Progress log
Moved to [`PROGRESS_LOG.md`](PROGRESS_LOG.md) (one row per completed step; new rows at the bottom).
