"""The hybrid GraphRAG answerer: graph facts + filing text, one answer with citations.

What it does, as a fixed pipeline (no agent, no loops):
  1. reads the question into a checked query plan (`query.understand`, one cached LLM call);
  2. looks up graph facts for the plan's pattern (`graph_search.search`);
  3. if the plan says part of the question could not be expressed, lets an LLM write a
     read-only Cypher query for it (`text_to_cypher.run`);
  4. finds supporting filing passages with vector search, filtered by the plan's years and
     sections and by the companies the plan or the graph facts point to ("the graph
     narrows, the text explains");
  5. puts everything into one numbered context and asks the LLM for an answer that cites a
     source key after every claim: [G#] graph facts, [Y#] year summary, [C#] computed rows,
     [P#] passages.

Why it is needed: this is the end product of Phase 6 and what the API (Phase 7) will serve.
The graph gives complete, exact lists and links across many filings; the text gives the
wording and context. The Phase 2 plain-RAG baseline (`qa.py`) stays unchanged so the two can
be compared on the same questions.

Size: the context is kept near `CONTEXT_TOKENS` (estimated as characters / 4), so the answer
call fits Groq's free-tier limit of 8K tokens per minute.

Run from the project root:
    .venv/bin/python -m sec10k.retrieval.answer "question" [--backend groq] [--query-text question|topic]
"""

from __future__ import annotations

import argparse
import time
from dataclasses import dataclass, field

from sec10k.graph.store import get_graph_store
from sec10k.retrieval import graph_search, text_to_cypher, vector_search
from sec10k.retrieval.graph_search import GraphResult
from sec10k.retrieval.query import QueryPlan, understand
from sec10k.retrieval.text_to_cypher import CypherResult
from sec10k.retrieval.vector_search import Hit

MAX_ANSWER_TOKENS = 1500   # answer limit; for gpt-oss this includes its thinking tokens
CONTEXT_TOKENS = 5000      # target size of all sources together
GRAPH_TOKENS = 1800        # most of the context graph facts may take
CYPHER_TOKENS = 700        # most of the context computed rows may take
CYPHER_ROWS = 30           # most computed rows shown
PASSAGES = 5               # filing passages retrieved
PASSAGE_CHARS = 1400       # each passage is cut to about 350 tokens
FILTER_COMPANIES = 15      # most companies taken from graph facts as a vector-search filter

SYSTEM_PROMPT = """You answer questions about US tech companies from their SEC 10-K filings, \
using only the numbered sources given.

Source kinds:
- [G#] graph facts extracted from the filings, for the pattern shown above them. Each gives the \
matched companies or items and, per direction, the fiscal years of the filings that state it \
and who stated it (ticker of the filing company), plus supporting quotes. "as asked" is the \
direction of the pattern; "reverse" means the other company said it (e.g. the other company \
names this one as a competitor). Years of one direction never apply to the other.
- Facts listed under "Reverse direction only" were stated by the other company (e.g. the named \
company lists them as its competitors). They do not answer a "which companies name X" \
question; mention them only as separate context.
- [Y#] a year-by-year summary computed from graph facts: for each fiscal year, the full list \
and what changed from the year before. Use these lists as given.
- [C#] rows computed by a database query from stated facts only.
- [P#] passages of filing text.

Rules:
- Use ONLY the sources. No outside knowledge; never add companies, products or facts no source states.
- Cite after every claim with source keys, e.g. [G2][P1].
- Give fiscal years. A fact's year is the fiscal year of the filing that mentions it, not \
necessarily when it happened: write "mentioned in its FY2022 10-K", not "in 2022".
- For competitor and partner facts, say who named whom.
- When the question asks for a list, include every graph fact in the direction asked, not just \
a selection. If the header says only some results are shown, say how many there are in total.
- Counts from graph facts are out of the companies in the graph (given in the header), not all \
130 companies.
- Computed rows and answers to "not" / "outside" questions only reflect what filings state; say so.
- Passages may mention companies that the graph facts do not; you may use them, cited.
- If the sources do not answer the question, or only part of it, say so plainly.
- Be concise: short paragraphs or a short list."""


@dataclass
class Source:
    """One numbered source in the context: its key ("G3"), kind, and the text given to the LLM."""
    key: str
    kind: str
    text: str


@dataclass
class HybridAnswer:
    """The answer to one question and everything used to make it.

    `route`: short notes on which retrieval paths ran and with which filters. `tokens`: per
    LLM call (plan, cypher, answer) as (input, output, from cache).
    """
    question: str
    text: str
    plan: QueryPlan
    graph: GraphResult
    cypher: CypherResult | None
    passages: list[Hit]
    sources: list[Source]
    route: list[str] = field(default_factory=list)
    tokens: dict[str, tuple[int, int, bool]] = field(default_factory=dict)
    seconds: float = 0.0


def _tokens(text: str) -> int:
    """Rough token count (characters / 4), enough to keep the context within budget."""
    return len(text) // 4 + 1


def _graph_coverage() -> int:
    """How many companies have extracted facts in the graph (the rest are text-only so far)."""
    return get_graph_store().structured_query(
        "MATCH ()-[r:FACES_RISK]->() RETURN count(DISTINCT r.ticker) AS n")[0]["n"]


def _graph_sources(plan: QueryPlan, g: GraphResult) -> list[Source]:
    """Graph facts as numbered lines, best supported first, within GRAPH_TOKENS."""
    out: list[Source] = []
    used = 0
    if g.mode == "ranked":
        for r in g.ranked:
            ex = r["examples"][0] if r["examples"] else None
            quote = f' e.g. "{ex["ev"]}" ({ex["citation"]})' if ex else ""
            line = (f"{r['name']}: stated by {r['n_companies']} companies "
                    f"({', '.join(r['companies'])}); {r['n_wordings']} wordings{quote}")
            if used + _tokens(line) > GRAPH_TOKENS:
                break
            out.append(Source(f"G{len(out) + 1}", "graph", line))
            used += _tokens(line)
        return out
    for grp in g.groups:
        parts = []
        for d, name in (("as_asked", "as asked"), ("reverse", "reverse")):
            if d in grp.years_by_dir:
                parts.append(f"{name}: {_span(grp.years_by_dir[d])}, stated by "
                             f"{', '.join(sorted(grp.stated_by_dir[d]))}")
        quotes = "; ".join(f'"{e.quote}" ({e.citation})' for e in grp.evidence)
        matched = f" | matched: {', '.join(sorted(grp.matched))}" if grp.matched else ""
        line = (f"{grp.label()} | {'/'.join(sorted(grp.relations))} | {' | '.join(parts)}"
                f"{matched} | {quotes}")
        if used + _tokens(line) > GRAPH_TOKENS:
            break
        kind = "graph_reverse" if grp.directions == {"reverse"} else "graph"
        out.append(Source(f"G{len(out) + 1}", kind, line))
        used += _tokens(line)
    # Say plainly, as a citeable fact, when the list had to be cut to fit the context: the
    # model otherwise presents the shown part as complete.
    shown_asked = sum(s.kind == "graph" for s in out)
    if g.n_as_asked_total > shown_asked:
        out.append(Source(f"G{len(out) + 1}", "graph",
                          f"{g.n_as_asked_total - shown_asked} more results in the direction asked are "
                          f"not shown here ({g.n_as_asked_total} in total)"))
    return out


def _span(years: set[int]) -> str:
    """Fiscal years as a short span: "FY2024" or "FY2019–2024 (6 filing years)"."""
    ys = sorted(years)
    return f"FY{ys[0]}" if len(ys) == 1 else f"FY{ys[0]}–{ys[-1]} ({len(ys)} filing years)"


def graph_header(plan: QueryPlan, g: GraphResult, shown: int, coverage: int) -> str:
    """Title of the graph block: the pattern, how many results are shown of how many, and coverage.

    Telling the model "showing 27 of 63" keeps it from presenting a cut list as complete.
    """
    pattern = "; ".join(f"{s.subject} {'|'.join(s.relations)} {s.object}" for s in plan.steps)
    total = len(g.ranked) if g.mode == "ranked" else g.n_groups_total
    return (f"Graph facts for the pattern: {pattern} (showing {shown} of {total} results; the graph "
            f"has extracted facts for {coverage} of the 130 companies so far)")


def _year_sources(plan: QueryPlan, g: GraphResult, coverage: int) -> list[Source]:
    """One line per fiscal year: the count, the full list (up to 15 names) and what changed.

    Every year gets its own complete list, so the model never rebuilds a year's list from
    the changes. When the counted unknown is the filing company itself ("which companies
    describe AI as a risk"), the count says "of the N companies in the graph", so totals
    are never read as out of all 130 companies.
    """
    terms = [t for s in plan.steps for t in (s.subject, s.object) if t.startswith("?")]
    focus = terms[0] if terms else None
    filers = focus is not None and any(s.subject == focus for s in plan.steps) \
        and "Company" in plan.var_types.get(focus, [])
    denom = f" of the {coverage} companies in the graph" if filers else ""
    changes = {c.split(":", 1)[0]: c.split(";", 1)[1].strip() for c in g.changes if ";" in c}
    lines = []
    for y, names in g.by_year.items():
        listed = ", ".join(names[:15]) + (f" and {len(names) - 15} more" if len(names) > 15 else "")
        change = changes.get(f"FY{y}", "no change" if lines else "first year shown")
        lines.append(f"FY{y}: {len(names)}{denom}: {listed} ({change})")
    return [Source(f"Y{i}", "year", line) for i, line in enumerate(lines, 1)]


def _cypher_sources(c: CypherResult | None) -> list[Source]:
    """Rows of a model-written query as one numbered block, within CYPHER_TOKENS."""
    if not c or c.error or not c.rows:
        return []
    lines, used = [], 0
    for row in c.rows[:CYPHER_ROWS]:
        line = ", ".join(f"{k}={v}" for k, v in row.items())
        if used + _tokens(line) > CYPHER_TOKENS:
            break
        lines.append(line)
        used += _tokens(line)
    more = f"\n({len(c.rows) - len(lines)} more rows not shown)" if len(c.rows) > len(lines) else ""
    return [Source("C1", "cypher", "\n".join(lines) + more)]


def _vector_filters(plan: QueryPlan, g: GraphResult) -> tuple[list[str] | None, int | None, str]:
    """Companies to filter passages by, a per-company cap, and a note saying where they came from.

    The plan's filer companies come first ("Microsoft's competitors": MSFT's filings). Then
    the corpus companies the graph matched to the question's unknowns ("risks of PANW's
    competitors": the competitors' filings, not PANW's). Then the companies stating the best
    graph facts. Otherwise no company filter, with at most 2 passages per company.
    """
    if plan.filer_tickers:
        return plan.filer_tickers, None if len(plan.filer_tickers) == 1 else 2, "companies named in the question"

    def ordered(tickers_per_group) -> list[str]:
        out: list[str] = []
        for ts in tickers_per_group:
            out += [t for t in ts if t and t not in out]
        return out[:FILTER_COMPANIES]

    bound = ordered([n.ticker for n in grp.nodes.values()] for grp in g.groups)
    if bound:
        return bound, 2, "companies matched to the question's unknowns"
    stating = ordered(sorted(grp.stated_by) for grp in g.groups)
    if stating:
        return stating, 2, "companies stating the top graph facts"
    return None, 2, "no company filter"


def build_prompt(question: str, sources: list[Source], graph_title: str) -> str:
    """The user prompt: the sources grouped by kind, then the question."""
    blocks = []
    kinds = [("graph", graph_title),
             ("graph_reverse", "Reverse direction only (the other company said it)"),
             ("year", "Year-by-year summary"), ("cypher", "Computed rows (stated facts only)"),
             ("passage", "Filing passages")]
    for kind, title in kinds:
        items = [s for s in sources if s.kind == kind]
        if items:
            blocks.append(f"{title}:\n" + "\n".join(f"[{s.key}] {s.text}" for s in items))
    return "\n\n".join(blocks) + f"\n\nQuestion: {question}"


def answer(question: str, backend: str | None = None, query_text: str = "topic") -> HybridAnswer:
    """Answer one question with graph facts, computed rows and passages, citing every claim.

    `query_text`: what vector search embeds, the full question or the plan's topic.
    If no source is found, the answer LLM is not called.
    """
    from sec10k.extract.llm_extract import call_cached
    from sec10k.llm.providers import get_llm

    t0 = time.time()
    plan, parsed = understand(question, backend)
    tokens = {"plan": (parsed.input_tokens, parsed.output_tokens, parsed.cached)}
    route = [f"plan: {plan.qtype}, {len(plan.steps)} steps"]

    g = graph_search.search(plan)
    route.append(f"graph: {g.mode}, {g.n_groups_total or len(g.ranked)} results")

    cypher = None
    if reason := text_to_cypher.needs_cypher(plan):
        cypher = text_to_cypher.run(question, backend, plan)
        tokens["cypher"] = (cypher.input_tokens, cypher.output_tokens, cypher.cached)
        route.append(f"cypher: {reason} -> {cypher.error or f'{len(cypher.rows)} rows'}")

    tickers, cap, why = _vector_filters(plan, g)
    text = plan.topic if query_text == "topic" and plan.topic else question
    hits = vector_search.search(text, PASSAGES, tickers, plan.year_from, plan.year_to,
                                plan.sections or None, cap)
    route.append(f"vector: {len(hits)} passages ({why}"
                 + (f": {', '.join(tickers)}" if tickers else "") + ")")

    coverage = _graph_coverage()
    sources = _graph_sources(plan, g) + _year_sources(plan, g, coverage) + _cypher_sources(cypher)
    for i, h in enumerate(hits, 1):
        body = h.text if len(h.text) <= PASSAGE_CHARS else h.text[:PASSAGE_CHARS] + " …"
        sources.append(Source(f"P{i}", "passage", f"{h.company} ({h.citation()}) | {h.heading or '-'}\n{body}"))

    if not sources:
        return HybridAnswer(question, "No relevant facts or passages were found.", plan, g, cypher,
                            hits, sources, route, tokens, time.time() - t0)
    shown = sum(s.kind.startswith("graph") for s in sources)
    prompt = build_prompt(question, sources, graph_header(plan, g, shown, coverage))
    if _tokens(prompt) > CONTEXT_TOKENS + 800:
        route.append(f"context ~{_tokens(prompt):,} tokens (over the {CONTEXT_TOKENS:,} target)")
    res = call_cached(get_llm(backend), SYSTEM_PROMPT, prompt, MAX_ANSWER_TOKENS)
    r = res.response
    tokens["answer"] = (r.input_tokens, r.output_tokens, res.cached)
    return HybridAnswer(question, r.text.strip(), plan, g, cypher, hits, sources, route, tokens,
                        time.time() - t0)


def show(a: HybridAnswer, with_sources: bool = True) -> str:
    """The answer, the route taken, the sources (shortened) and the token use, for reading by hand."""
    lines = [f"Q: {a.question}", "", a.text, "", "Route:"] + [f"  {r}" for r in a.route]
    lines += [f"  plan warning: {w}" for w in a.plan.warnings]
    if with_sources:
        lines.append("Sources:")
        for s in a.sources:
            first = s.text.splitlines()[0]
            lines.append(f"  [{s.key}] {first[:160]}{'…' if len(first) > 160 else ''}")
    lines.append("Tokens: " + "  ".join(
        f"{k} in={i:,} out={o:,}{' (cached)' if c else ''}" for k, (i, o, c) in a.tokens.items())
        + f"  | {a.seconds:.1f} s")
    return "\n".join(lines)


def main() -> None:
    """Answer one question from the command line and print the answer, route and sources."""
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--backend", help="LLM backend (default: LLM_BACKEND from .env)")
    ap.add_argument("--query-text", choices=["question", "topic"], default="topic",
                    help="what vector search embeds")
    a = ap.parse_args()
    print(show(answer(a.question, a.backend, a.query_text)))


if __name__ == "__main__":
    main()
