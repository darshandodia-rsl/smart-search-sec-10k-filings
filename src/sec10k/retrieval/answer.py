"""The hybrid GraphRAG answerer: turns one question into one cited answer.

Where it fits
-------------
This is the last stage of the project and the one the API (`api/app.py`) serves. Every
earlier stage (extraction, the Neo4j graph, the passage embeddings) exists so this file can
answer questions well. It combines two kinds of evidence:

  * the **graph**: exact, complete lists of facts pulled from many filings at once
    (e.g. "every company that names CrowdStrike as a competitor");
  * the **filing text**: the original wording, numbers and context behind those facts.

A short way to remember it: "the graph narrows, the text explains".

The pipeline (fixed steps, no agent, no loops)
----------------------------------------------
  1. Understand the question (`query.understand`, one cached LLM call). It picks a query
     *template* (a ready-made graph query, e.g. "named_by") and links the names in the
     question to graph nodes (e.g. "CrowdStrike" -> the CRWD company node).
  2. Run that template on the graph (`graph_search.search`) to get exact rows.
  3. If the question needs a query no template covers (route "cypher"), or the template
     found nothing, let an LLM write a read-only Cypher query (`text_to_cypher.run`).
  4. Find supporting filing passages with vector search, filtered by the years, sections
     and companies the question (or the graph rows) points to.
  5. Number every piece of evidence as a source ([G#] graph rows, [C#] computed rows,
     [P#] passages), put them in one prompt, and ask the LLM for an answer that cites a
     source key after every claim.
  6. Run the free claim check (`claim_check.py`, no LLM) on the answer to flag claims that
     are uncited or don't match their sources.

Worked example
--------------
"Which companies name CrowdStrike as a competitor?"
  -> step 1 routes it to "named_by" with entity CRWD
  -> step 2 returns one row per company that names CRWD, with fiscal years and quotes
  -> step 3 is skipped (the template found rows)
  -> step 4 searches passages from the companies in those rows
  -> step 5 the LLM writes "Palo Alto Networks names CrowdStrike ... [G1][P2]"
  -> step 6 checks that [G1] and [P2] exist and support the sentence.

Token budget
------------
Groq's free tier allows 8K tokens per minute, and one call bigger than that is refused. So
the prompt is kept small: graph and computed rows each get a fixed share, passages are cut
to their best-matching part, and if the answer would still have too little room, passages
are dropped from the end. Token counts here are estimates (characters / 4).

Plain RAG (`qa.py`) is kept separate so both approaches can be compared on the same questions.

Run from the project root:
    .venv/bin/python -m sec10k.retrieval.answer "question" [--backend groq] [--query-text question|topic]
"""

from __future__ import annotations

import argparse
import json
import re
import time
from dataclasses import dataclass, field

from sec10k.embeddings import get_embed_model
from sec10k.retrieval import claim_check, graph_search, text_to_cypher, vector_search
from sec10k.retrieval.graph_search import GraphResult
from sec10k.retrieval.query import Route, understand
from sec10k.retrieval.text_to_cypher import CypherResult
from sec10k.retrieval.vector_search import Hit

# --------------------------------------------------------------------------------------
# Settings
# --------------------------------------------------------------------------------------
# Answer length. For gpt-oss the limit also covers its hidden "thinking" tokens, so it
# has to be generous even though the visible answer is short.
MAX_ANSWER_TOKENS = 3000
# If less room than this is left for the answer, passages are dropped to make room.
MIN_ANSWER_TOKENS = 1500
# Reading many graph rows correctly needs more thinking than routing a question does.
ANSWER_REASONING_EFFORT = "medium"
# Safety room kept under a backend's tokens-per-minute limit, because our counts are estimates.
TPM_MARGIN = 300

# How much of the prompt each source kind may take (in estimated tokens).
GRAPH_TOKENS = 2200        # graph rows ([G#])
CYPHER_TOKENS = 700        # computed rows from model-written Cypher ([C#])
QUOTE_CHARS = 200          # each evidence quote inside a row is cut to this many characters

# Passage search ([P#]).
PASSAGES = 5               # how many filing passages to retrieve
PASSAGE_CHARS = 1400       # each passage is cut to about 350 tokens (its best-matching part)
FILTER_COMPANIES = 15      # at most this many companies from the graph rows filter the search
# Templates that ask about the named companies' own filings, so passages come from those companies.
FILER_TEMPLATES = ("facts_of", "text", "cypher")

# The instructions the answer LLM gets with every question. They define the three source
# kinds and the citation and honesty rules the claim check later relies on.
SYSTEM_PROMPT = """You answer questions about US tech companies from their SEC 10-K filings, \
using only the numbered sources given.

Source kinds:
- [G#] rows of a graph query for the question (the query is named above them). The rows are \
the complete result unless the header says some were left out; the header also gives the \
number of rows and of distinct companies. "years" are the fiscal years of the filings that \
state a fact; "quote(s)" are supporting text from those filings.
- [C#] rows computed by a model-written database query from stated facts only.
- [P#] passages of filing text.

Rules:
- Use ONLY the sources. No outside knowledge; never add companies, products or facts no source states.
- Cite after every claim with source keys, e.g. [G2][P1].
- Give fiscal years. A fact's year is the fiscal year of the filing that mentions it, not \
necessarily when it happened: write "mentioned in its FY2022 10-K", not "in 2022".
- For competitor and partner facts, say who named whom.
- When the question asks for a list, include every graph row that answers it. Take totals \
from the header; do not count rows yourself.
- Computed rows and answers to "not" questions only reflect what filings state; say so.
- If the sources do not answer the question, or only part of it, say so plainly; never fill \
the gap with a guess.
- Be concise: short paragraphs or a short list."""


# --------------------------------------------------------------------------------------
# Result types
# --------------------------------------------------------------------------------------
@dataclass
class Source:
    """One numbered piece of evidence shown to the answer LLM.

    `key` is the label the LLM cites (e.g. "G3"), `kind` is "graph", "cypher" or "passage",
    and `text` is exactly what the LLM sees. The same list is returned to the API and given
    to the claim check, so a citation in the answer can always be traced back to its source.
    """
    key: str
    kind: str
    text: str


@dataclass
class HybridAnswer:
    """The answer to one question, plus everything used to produce it.

    The API returns all of this so a user (or a test) can see *why* the answer says what it
    says, not only the answer itself.

    - `question` / `text`: the question asked and the final answer.
    - `plan`: how the question was understood (template, linked names, warnings).
    - `graph`: the template's rows. `cypher`: computed rows, or None if that step didn't run.
    - `passages`: the filing passages the LLM was given, in order ([P1], [P2], ...).
    - `sources`: every numbered source, exactly as shown to the LLM.
    - `route`: short human-readable notes on which steps ran and with which filters.
    - `tokens`: per LLM call ("plan", "cypher", "answer") as (input, output, came from cache).
    - `seconds`: total time. `checks`: what the free claim check found.
    """
    question: str
    text: str
    plan: Route
    graph: GraphResult
    cypher: CypherResult | None
    passages: list[Hit]
    sources: list[Source]
    route: list[str] = field(default_factory=list)
    tokens: dict[str, tuple[int, int, bool]] = field(default_factory=dict)
    seconds: float = 0.0
    checks: list[claim_check.Finding] = field(default_factory=list)


# --------------------------------------------------------------------------------------
# Helpers: turning rows and passages into sources that fit the token budget
# --------------------------------------------------------------------------------------
def _estimate_tokens(text: str) -> int:
    """Roughly count tokens as characters / 4.

    Exact counting would need the backend's own tokenizer; this estimate is close enough to
    keep the prompt under the tokens-per-minute limit, with TPM_MARGIN covering the error.
    """
    return len(text) // 4 + 1


def _row_text(row: dict) -> str:
    """Write one graph row as compact JSON, with long quotes cut to QUOTE_CHARS.

    Rows carry evidence quotes from the filings, which can be long. Cutting them lets many
    more rows fit in the budget; the full wording is what the [P#] passages are for.
    Only fields whose name starts with "quote" are cut (a single quote or a list of them).
    """
    def shorten(value):
        """Cut one quote string, or each string in a list of quotes; leave anything else as is."""
        if isinstance(value, str) and len(value) > QUOTE_CHARS:
            return value[:QUOTE_CHARS] + "…"
        if isinstance(value, list) and value and isinstance(value[0], str):
            return [shorten(item) for item in value]
        return value

    compact = {key: shorten(value) if key.startswith("quote") else value for key, value in row.items()}
    return json.dumps(compact, ensure_ascii=False, default=str)


def _rows_as_sources(prefix: str, kind: str, rows: list[dict], budget: int) -> tuple[list[Source], int]:
    """Number rows as sources ("G1", "G2", ...) until `budget` estimated tokens are used.

    Rows arrive in the order the query ranked them, so stopping early keeps the most
    relevant ones. Returns the sources and how many rows fit, so the graph header can tell
    the LLM that the rest were left out (otherwise it would treat a cut list as complete).
    """
    sources, used = [], 0
    for number, row in enumerate(rows, start=1):
        text = _row_text(row)
        cost = _estimate_tokens(text)
        if used + cost > budget:
            break
        sources.append(Source(f"{prefix}{number}", kind, text))
        used += cost
    return sources, len(sources)


def _graph_header(route: Route, graph_result: GraphResult, shown: int) -> str:
    """Write the title above the graph rows: which query ran, the totals, and what was left out.

    The system prompt tells the LLM to take totals from this header instead of counting rows
    itself (LLMs miscount long lists). Notes from the graph search and warnings from question
    understanding (e.g. "name X could not be linked") are added so the LLM can mention them.
    """
    header = f"Graph rows from the '{graph_result.template}' query ({graph_result.summary}"
    if shown < len(graph_result.rows):
        header += f"; only the first {shown} shown, the rest left out for length)"
    else:
        header += ")"
    # Topic-matching notes are internal detail; everything else is useful to the LLM.
    notes = [note for note in graph_result.notes if not note.startswith("topic ")] + route.warnings
    return header + "".join(f"\nNote: {note}" for note in notes)


def _passage_filter(route: Route, graph_result: GraphResult) -> tuple[list[str] | None, int | None, str]:
    """Decide which companies' filings passage search may use.

    Returns (tickers to search or None for all, max passages per company or None for no cap,
    a short reason for the route notes). Three cases:

    1. The question is about named companies' own filings (facts_of, text, cypher):
       search only those companies. One company gets no cap; several get 2 each so one
       company can't fill every slot.
    2. Otherwise, if the graph found rows: search the companies in those rows (the ones that
       state the facts), at most FILTER_COMPANIES of them, 2 passages each. This is the
       "graph narrows" idea: the graph decides whose text is worth reading.
    3. Otherwise no company filter, still at most 2 passages per company.
    """
    if route.qtype in FILER_TEMPLATES and route.tickers:
        per_company = None if len(route.tickers) == 1 else 2
        return route.tickers, per_company, "companies named in the question"
    if graph_result.companies:
        return graph_result.companies[:FILTER_COMPANIES], 2, "companies in the graph rows"
    return None, 2, "no company filter"


def _best_matching_window(text: str, query_vector: list[float]) -> str:
    """Cut a long passage down to the part (at most PASSAGE_CHARS) that best matches the search.

    Many chunks are longer than PASSAGE_CHARS, and the sentence that answers the question is
    often not at the start (a risk factor opens with a general title and gets specific later).
    Keeping only the first characters would often lose that sentence.

    How it works:
      1. Split the passage into sentences.
      2. For each starting sentence, take as many whole consecutive sentences as fit in
         PASSAGE_CHARS (a "window").
      3. Embed every window with the same local model the search used, and keep the window
         whose vector is closest to `query_vector` (highest dot product).
    "…" marks text left out at either end. A single sentence longer than the limit is cut.
    """
    if len(text) <= PASSAGE_CHARS:
        return text

    sentences = [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]
    windows: list[tuple[int, int, str]] = []   # (first sentence, one past last sentence, text)
    for start in range(len(sentences)):
        body, end = sentences[start][:PASSAGE_CHARS], start + 1
        while end < len(sentences) and len(body) + 1 + len(sentences[end]) <= PASSAGE_CHARS:
            body, end = body + " " + sentences[end], end + 1
        windows.append((start, end, body))
        if end == len(sentences):
            # This window already reaches the last sentence; later starts would only give
            # shorter windows ending at the same place, so there is nothing new to try.
            break

    vectors = get_embed_model().get_text_embedding_batch([body for _, _, body in windows])
    scores = [sum(a * b for a, b in zip(vector, query_vector)) for vector in vectors]
    start, end, body = windows[max(range(len(windows)), key=lambda k: scores[k])]
    return ("… " if start > 0 else "") + body + (" …" if end < len(sentences) else "")


def build_prompt(question: str, sources: list[Source], graph_title: str) -> str:
    """Build the user prompt: sources grouped by kind under a title, then the question.

    Example layout:
        Graph rows from the 'named_by' query (12 rows, 12 distinct companies):
        [G1] {...}
        [G2] {...}

        Filing passages:
        [P1] PANW (PANW FY2023, Item 1 Business) | Competition
        ...

        Question: Which companies name CrowdStrike as a competitor?
    """
    blocks = []
    for kind, title in [("graph", graph_title),
                        ("cypher", "Computed rows (stated facts only)"),
                        ("passage", "Filing passages")]:
        of_kind = [s for s in sources if s.kind == kind]
        if of_kind:
            blocks.append(f"{title}:\n" + "\n".join(f"[{s.key}] {s.text}" for s in of_kind))
    return "\n\n".join(blocks) + f"\n\nQuestion: {question}"


def _answer_limit(llm, prompt: str) -> int:
    """Work out how many tokens the answer may use.

    Normally MAX_ANSWER_TOKENS. But a backend with a tokens-per-minute limit (Groq: 8K)
    refuses any single call where prompt + answer exceed one minute's allowance, so a long
    prompt leaves less room for the answer. Backends without such a limit always get the max.
    """
    tpm = getattr(llm, "tpm", None)
    if tpm is None:
        return MAX_ANSWER_TOKENS
    room_left = tpm.limit - _estimate_tokens(SYSTEM_PROMPT + prompt) - TPM_MARGIN
    return min(MAX_ANSWER_TOKENS, room_left)


# --------------------------------------------------------------------------------------
# The pipeline
# --------------------------------------------------------------------------------------
def answer(question: str, backend: str | None = None, query_text: str = "topic") -> HybridAnswer:
    """Answer one question from graph rows, computed rows and filing passages, citing every claim.

    `backend`: which LLM backend to use (None = LLM_BACKEND from .env).
    `query_text`: what passage search embeds. "topic" = the short search phrase found in
    step 1 (usually finds more focused passages); "question" = the full question.

    Follows the six steps in the module docstring. If no source at all is found, the
    answer LLM is not called (it would have nothing to cite).
    """
    # Imported here so that importing this module stays cheap (e.g. for the API's startup).
    from sec10k.extract.llm_extract import call_cached, drop_cached
    from sec10k.llm.providers import get_llm

    started = time.time()
    notes: list[str] = []   # becomes HybridAnswer.route: a readable log of what ran

    # ---- Step 1: understand the question (pick a template, link names) -----------------
    route = understand(question, backend)
    reading = route.reading   # the parsed question: template, years, sections, topic, ...
    tokens = {"plan": route.tokens}
    notes.append(f"route: {route.qtype}")

    # ---- Step 2: run the graph template ------------------------------------------------
    graph_result = graph_search.search(route)
    if route.qtype in graph_search.TEMPLATES:
        notes.append(f"graph: {graph_result.summary}")

    # ---- Step 3: model-written Cypher, only when no template fits or it found nothing --
    # Free-form Cypher is where LLMs make the most mistakes, so it is the fallback, not the default.
    cypher = None
    template_found_nothing = route.qtype in graph_search.TEMPLATES and not graph_result.rows
    if route.qtype == "cypher" or template_found_nothing:
        cypher = text_to_cypher.run(question, backend, route)
        tokens["cypher"] = (cypher.input_tokens, cypher.output_tokens, cypher.cached)
        notes.append(f"cypher: {cypher.error or f'{len(cypher.rows)} rows'}")

    # ---- Step 4: find supporting filing passages ---------------------------------------
    tickers, per_company, filter_reason = _passage_filter(route, graph_result)
    search_text = route.search_text if query_text == "topic" else question
    hits = vector_search.search(search_text, PASSAGES, tickers, reading.year_from, reading.year_to,
                                list(reading.sections) or None, per_company)
    filter_detail = f": {', '.join(tickers)}" if tickers else ""
    notes.append(f"vector: {len(hits)} passages ({filter_reason}{filter_detail})")

    # ---- Step 5a: number everything as sources, each kind within its token share -------
    graph_sources, graph_rows_shown = _rows_as_sources("G", "graph", graph_result.rows, GRAPH_TOKENS)
    cypher_sources = _rows_as_sources("C", "cypher", cypher.rows, CYPHER_TOKENS)[0] if cypher else []
    sources = graph_sources + cypher_sources
    query_vector = get_embed_model().get_query_embedding(search_text) if hits else None
    for number, hit in enumerate(hits, start=1):
        body = _best_matching_window(hit.text, query_vector)
        label = f"{hit.company} ({hit.citation()}) | {hit.heading or '-'}"
        sources.append(Source(f"P{number}", "passage", f"{label}\n{body}"))

    if not sources:
        return HybridAnswer(question, "No relevant facts or passages were found.", route, graph_result,
                            cypher, hits, sources, notes, tokens, time.time() - started)

    # ---- Step 5b: build the prompt and make sure the answer has room -------------------
    header = _graph_header(route, graph_result, graph_rows_shown)
    prompt = build_prompt(question, sources, header)
    llm = get_llm(backend)
    # A long prompt leaves the answer too little room under the tokens-per-minute limit, so
    # the answer would be cut off mid-sentence. Passages are the least specific sources (the
    # graph rows hold the exact facts), so drop passages from the end until there is room.
    passages_dropped = 0
    while (_answer_limit(llm, prompt) < MIN_ANSWER_TOKENS
           and any(s.kind == "passage" for s in sources)):
        last_passage = max(i for i, s in enumerate(sources) if s.kind == "passage")
        sources.pop(last_passage)
        passages_dropped += 1
        prompt = build_prompt(question, sources, header)
    if passages_dropped:
        notes.append(f"context: {passages_dropped} passages dropped to leave the answer "
                     f"{_answer_limit(llm, prompt):,} tokens")

    # ---- Step 5c: ask the LLM (cached: the same prompt is never paid for twice) --------
    call = call_cached(llm, SYSTEM_PROMPT, prompt, _answer_limit(llm, prompt), ANSWER_REASONING_EFFORT)
    reply = call.response
    tokens["answer"] = (reply.input_tokens, reply.output_tokens, call.cached)
    if reply.finish_reason == "length":
        # The answer hit its token limit and is incomplete. Remove it from the cache: the
        # cache key doesn't include the limit, so a kept cut-off answer would keep coming
        # back even after the limit is raised. Asking again costs a new call.
        drop_cached(llm, SYSTEM_PROMPT, prompt, ANSWER_REASONING_EFFORT)
        notes.append(f"answer cut off: it reached the {reply.output_tokens:,}-token answer limit (not cached)")
    text = reply.text.strip()

    # ---- Step 6: free claim check (no LLM): are claims cited, and do citations match? --
    checks = claim_check.check(text, {s.key: s.text for s in sources}, claim_check.route_topics(route))
    notes.append(f"claim check: {claim_check.summary(checks)}")

    # Passages were only ever dropped from the end, so the ones kept are the first N hits.
    passages_kept = hits[:sum(s.kind == "passage" for s in sources)]
    return HybridAnswer(question, text, route, graph_result, cypher, passages_kept, sources,
                        notes, tokens, time.time() - started, checks)


# --------------------------------------------------------------------------------------
# Printing and command line
# --------------------------------------------------------------------------------------
def show(result: HybridAnswer, with_sources: bool = True) -> str:
    """Format an answer for reading in the terminal.

    Prints the question and answer, then the route notes (what ran, with which filters),
    optionally the first line of each source, the claim-check findings, and the token use
    per LLM call. Used by the command line below and when testing benchmark questions by hand.
    """
    lines = [f"Q: {result.question}", "", result.text, "", "Route:"]
    lines += [f"  {note}" for note in result.route]
    lines += [f"  plan warning: {warning}" for warning in result.plan.warnings]
    if with_sources:
        lines.append("Sources:")
        for source in result.sources:
            first_line = source.text.splitlines()[0]
            ellipsis = "…" if len(first_line) > 160 else ""
            lines.append(f"  [{source.key}] {first_line[:160]}{ellipsis}")
    if result.checks:
        lines.append(claim_check.show(result.checks))
    token_parts = [f"{step} in={tokens_in:,} out={tokens_out:,}{' (cached)' if cached else ''}"
                   for step, (tokens_in, tokens_out, cached) in result.tokens.items()]
    lines.append("Tokens: " + "  ".join(token_parts) + f"  | {result.seconds:.1f} s")
    return "\n".join(lines)


def main() -> None:
    """Answer one question from the command line and print the answer, route and sources."""
    parser = argparse.ArgumentParser(description="Answer a question with the hybrid GraphRAG pipeline.")
    parser.add_argument("question")
    parser.add_argument("--backend", help="LLM backend (default: LLM_BACKEND from .env)")
    parser.add_argument("--query-text", choices=["question", "topic"], default="topic",
                        help="what passage search embeds: the full question or the short search phrase")
    args = parser.parse_args()
    print(show(answer(args.question, args.backend, args.query_text)))


if __name__ == "__main__":
    main()
