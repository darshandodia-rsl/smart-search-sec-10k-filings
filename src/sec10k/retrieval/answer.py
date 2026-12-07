"""The hybrid GraphRAG answerer: graph facts + filing text, one answer with citations.

What it does, as a fixed pipeline (no agent, no loops):
  1. reads the question into a checked query plan (`query.understand`, one cached LLM call);
  2. looks up graph facts for the plan's pattern (`graph_search.search`);
  3. if the plan says part of the question could not be expressed, lets an LLM write a
     read-only Cypher query for it (`text_to_cypher.run`);
  4. finds supporting filing passages with vector search, filtered by the plan's years and
     sections and by the companies the plan or the graph facts point to ("the graph
     narrows, the text explains"); for one-step "which companies ..." questions, two of the
     slots search all companies instead, since the graph covers only part of the corpus;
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
import re
import time
from dataclasses import dataclass, field

from sec10k.embeddings import get_embed_model
from sec10k.graph.store import shared_graph_store
from sec10k.retrieval import claim_check, graph_search, text_to_cypher, vector_search
from sec10k.retrieval.graph_search import GraphResult
from sec10k.retrieval.query import QueryPlan, understand
from sec10k.retrieval.text_to_cypher import CypherResult
from sec10k.retrieval.vector_search import Hit

MAX_ANSWER_TOKENS = 3000   # answer limit; for gpt-oss this includes its thinking tokens
ANSWER_REASONING_EFFORT = "medium"  # answer calls think more than plans and extraction (Groq default
                                    # 'low'): reading many fact lines correctly needs it; costs
                                    # roughly twice the output tokens
MIN_ANSWER_TOKENS = 1500   # below this, passages are dropped so the answer has room (see answer)
TPM_MARGIN = 300           # room left under a backend's tokens-per-minute limit for estimate error
CONTEXT_TOKENS = 5000      # target size of all sources together
GRAPH_TOKENS = 1800        # most of the context graph facts and year lines may take together
YEAR_TOKENS = 900          # most of that the year lines may take, so facts always keep the rest
CYPHER_TOKENS = 700        # most of the context computed rows may take
CYPHER_ROWS = 30           # most computed rows shown
PASSAGES = 5               # filing passages retrieved
OUTSIDE_PASSAGES = 2       # of those, slots for companies without a matching graph fact (see _outside)
OUTSIDE_FETCH = 12         # candidates fetched to fill those slots after dropping graph companies
PASSAGE_CHARS = 1400       # each passage is cut to about 350 tokens (its best-matching part)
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
    LLM call (plan, cypher, answer) as (input, output, from cache). `checks`: what the free
    claim check (`claim_check.py`) found in the answer against its own sources. `passages`:
    the filing passages the model was given (P1, P2, ... in order), without any dropped to
    leave the answer room.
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
    checks: list[claim_check.Finding] = field(default_factory=list)


def _tokens(text: str) -> int:
    """Rough token count (characters / 4), enough to keep the context within budget."""
    return len(text) // 4 + 1


def _graph_coverage() -> int:
    """How many companies have extracted facts in the graph (the rest are text-only so far)."""
    return shared_graph_store().structured_query(
        "MATCH ()-[r:FACES_RISK]->() RETURN count(DISTINCT r.ticker) AS n")[0]["n"]


def _graph_sources(plan: QueryPlan, g: GraphResult, budget: int = GRAPH_TOKENS) -> list[Source]:
    """Graph facts as numbered lines, best supported first, within `budget` tokens.

    `budget` is GRAPH_TOKENS minus what the year lines already take, so facts and year
    lines together stay inside the graph's share of the context.
    """
    out: list[Source] = []
    used = 0
    if g.mode == "ranked":
        for r in g.ranked:
            ex = r["examples"][0] if r["examples"] else None
            quote = f' e.g. "{ex["ev"]}" ({ex["citation"]})' if ex else ""
            if g.rank_counts:  # counted per value: the objects it names, e.g. its competitors
                line = (f"{r['name']}: {g.rank_counts} has {r['n_companies']} different values "
                        f"({', '.join(r['companies'])}){quote}")
            else:
                line = (f"{r['name']}: stated by {r['n_companies']} companies "
                        f"({', '.join(r['companies'])}); {r['n_wordings']} wordings{quote}")
            if used + _tokens(line) > budget:
                break
            out.append(Source(f"G{len(out) + 1}", "graph", line))
            used += _tokens(line)
        # As for facts below: say plainly, as a citeable line, that the ranking was cut.
        if g.n_groups_total > len(out):
            shown = f"G1–G{len(out)}" if len(out) > 1 else ("G1" if out else "none")
            unit = f"different values of {g.rank_counts}" if g.rank_counts else "companies"
            out.append(Source(f"G{len(out) + 1}", "graph_note",
                              f"Shown above: the top {len(out)} values ({shown}), ranked by number of "
                              f"{unit}. Not shown: {g.n_groups_total - len(out)} more values with "
                              f"as many or fewer ({g.n_groups_total} in total)"))
        return out
    for grp in g.groups:
        quotes = "; ".join(f'"{e.quote}" ({e.citation})' for e in grp.evidence)
        matched = f" | matched: {', '.join(sorted(grp.matched))}" if grp.matched else ""
        if len(grp.links) == 1 and not plan.steps[0].both_ways:
            link = next(iter(grp.links.values()))
            line = (f"{grp.label()} | {'/'.join(sorted(grp.relations))} | {_link_years(link, True)}"
                    f"{matched} | {quotes}")
        elif len(grp.links) == 1:  # direction left open: name who said it instead of as asked / reverse
            line = f"{_link_sentence(plan, grp, 0, grp.links[0])}{matched} | {quotes}"
        else:  # one sentence per link, naming its subject and object, with its own years
            # The sentences name every matched node, so the "?x=…" label is left out to save room.
            parts = [_link_sentence(plan, grp, i, link) for i, link in sorted(grp.links.items())]
            line = f"{' | '.join(parts)}{matched} | {quotes}"
        if used + _tokens(line) > budget:
            break
        kind = "graph_reverse" if grp.directions == {"reverse"} else "graph"
        out.append(Source(f"G{len(out) + 1}", kind, line))
        used += _tokens(line)
    # Say plainly, as a citeable fact, when the list had to be cut to fit the context: the
    # model otherwise presents the shown part as complete. The keys and counts are written
    # out, so the model never has to count the shown lines itself.
    asked = [s.key for s in out if s.kind == "graph"]
    at_least = "at least " if g.truncated else ""
    if g.n_as_asked_total > len(asked):
        shown = f"{asked[0]}–{asked[-1]}" if len(asked) > 1 else (asked[0] if asked else "none")
        out.append(Source(f"G{len(out) + 1}", "graph_note",
                          f"Shown above in the direction asked: {len(asked)} results ({shown}). "
                          f"Not shown: {at_least}{g.n_as_asked_total - len(asked)} more results that "
                          f"also match the pattern ({at_least}{g.n_as_asked_total} in total)"))
    if g.truncated:  # the totals above and the year counts come from a cut set of rows
        out.append(Source(f"G{len(out) + 1}", "graph_note",
                          f"The graph query reached its limit of {graph_search.MAX_ROWS:,} rows, so "
                          "every total and year count given here is a lower bound, not complete"))
    return out


def _link_sentence(plan: QueryPlan, grp: graph_search.Group, i: int, link: graph_search.Link) -> str:
    """One link of a multi-step fact as a short sentence with its own years and filers, e.g.
    'MICROSOFT CORP FACES_RISK "competition law scrutiny": FY2023, stated by MSFT' or
    'Fortinet COMPETES_WITH Palo Alto Networks: as asked (Fortinet names Palo Alto Networks):
    FY2015–2024, stated by FTNT | reverse (Palo Alto Networks names Fortinet): …'.

    Naming both ends of every link says who stated what, so a risk stated by one company is
    not credited to the company that named it as a competitor.
    """
    step = plan.steps[i]

    def name(term: str) -> str:
        """The node's display name for a plan term, or the term itself if no node matched it."""
        node = grp.nodes.get(term)
        return node.name if node else term

    s, o, rel = name(step.subject), name(step.object), "/".join(sorted(link.relations))
    if len(link.per_relation) > 1 and link.relations <= graph_search.SYMMETRIC:
        # Several symmetric relations in one step: one sentence each, so years stay with their relation.
        return " | ".join(_link_sentence(plan, grp, i, sub) for _, sub in sorted(link.per_relation.items()))
    if not link.relations <= graph_search.SYMMETRIC:
        o = f'"{o}"' if step.object in grp.nodes and grp.nodes[step.object].label in ("Risk", "Theme") else o
        return f"{s} {rel} {o}: {_link_years(link, False)}"
    parts = []
    for d, who in (("as_asked", f"{s} names {o}"), ("reverse", f"{o} names {s}")):
        if d in link.years_by_dir:
            # With the direction left open both count as answers, so only who said it is given.
            label = who if step.both_ways else f"{'as asked' if d == 'as_asked' else 'reverse'} ({who})"
            parts.append(f"{label}: {_span(link.years_by_dir[d])}, "
                         f"stated by {', '.join(sorted(link.stated_by_dir[d]))}")
    return f"{s} {rel} {o}: " + " | ".join(parts)


def _link_years(link: graph_search.Link, name_directions: bool) -> str:
    """One link's filing years and filers per direction, e.g.
    "as asked: FY2015–2024 (10 filing years), stated by FTNT | reverse: FY2016, stated by PANW".

    `name_directions` adds the "as asked" / "reverse" labels; links whose relation has no
    reverse (a company facing a risk) are written without them in multi-step patterns.
    A step that matched several relations gets one part per relation
    ("PARTNERS_WITH: as asked: FY2015, … | COMPETES_WITH: as asked: FY2015–2016, …").
    """
    if len(link.per_relation) > 1:
        return " | ".join(f"{rel}: {_link_years(sub, name_directions)}"
                          for rel, sub in sorted(link.per_relation.items()))
    parts = []
    for d, name in (("as_asked", "as asked"), ("reverse", "reverse")):
        if d in link.years_by_dir:
            parts.append(f"{name + ': ' if name_directions else ''}{_span(link.years_by_dir[d])}, "
                         f"stated by {', '.join(sorted(link.stated_by_dir[d]))}")
    return " | ".join(parts)


def _span(years: set[int]) -> str:
    """Fiscal years as a short span: "FY2024" or "FY2019–2024 (6 filing years)"."""
    ys = sorted(years)
    return f"FY{ys[0]}" if len(ys) == 1 else f"FY{ys[0]}–{ys[-1]} ({len(ys)} filing years)"


def graph_header(plan: QueryPlan, g: GraphResult, shown: int, coverage: int) -> str:
    """Title of the graph block: the pattern, how many results are shown of how many, and coverage.

    Telling the model "showing 27 of 63" keeps it from presenting a cut list as complete.
    """
    pattern = "; ".join(f"{s.subject} {'|'.join(s.relations)} {s.object}" for s in plan.steps)
    total = f"at least {g.n_groups_total}" if g.truncated else g.n_groups_total
    links = ("; each link of the pattern has its own filing years and filers, and the years of "
             "one link never apply to another") if len(plan.steps) > 1 else ""
    if any(s.both_ways for s in plan.steps):
        links += ("; the question does not say which side names the other, so statements in both "
                  "directions are answers")
    return (f"Graph facts for the pattern: {pattern} (showing {shown} of {total} results; the graph "
            f"has extracted facts for {coverage} of the 130 companies so far{links})")


def _year_sources(plan: QueryPlan, g: GraphResult, coverage: int) -> list[Source]:
    """One line per fiscal year: the count, the list (up to 15 names) and what changed.

    Every year gets its own list, so the model never rebuilds a year's list from the changes.
    When the counted unknown is the filing company itself ("which companies describe AI as a
    risk"), the count says "of the N companies in the graph", so totals are never read as
    out of all 130 companies. The lines stay within YEAR_TOKENS, so graph facts always keep
    room: with many years or names, each year lists fewer names (15, 10, 6, 3, none) and at
    last the changes give counts only. The per-year counts are always exact.
    """
    terms = [t for s in plan.steps for t in (s.subject, s.object) if t.startswith("?")]
    focus = terms[0] if terms else None
    filers = focus is not None and any(s.subject == focus for s in plan.steps) \
        and "Company" in plan.var_types.get(focus, [])
    denom = f" of the {coverage} companies in the graph" if filers else ""
    changes = {c.split(":", 1)[0]: c.split(";", 1)[1].strip() for c in g.changes if ";" in c}

    def build(k: int, named_changes: bool) -> list[str]:
        """One line per year, listing up to `k` names and what changed since the year before."""
        lines, prev = [], None
        for y, names in g.by_year.items():
            listed = (", ".join(names[:k]) + (f" and {len(names) - k} more" if len(names) > k else "")
                      if k else "names not listed for lack of room")
            if named_changes:
                change = changes.get(f"FY{y}", "no change" if lines else "first year shown")
            elif prev is None:
                change = "first year shown"
            else:
                change = f"{len(set(names) - prev)} added, {len(prev - set(names))} dropped"
            lines.append(f"FY{y}: {len(names)}{denom}: {listed} ({change})")
            prev = set(names)
        return lines

    for k, named in ((15, True), (10, True), (6, True), (3, True), (0, True), (0, False)):
        lines = build(k, named)
        if sum(_tokens(line) for line in lines) <= YEAR_TOKENS:
            break
    return [Source(f"Y{i}", "year", line) for i, line in enumerate(lines, 1)]


def _cypher_sources(c: CypherResult | None, plan: QueryPlan) -> list[Source]:
    """Rows of a model-written query as one numbered block, within CYPHER_TOKENS.

    The block opens with the condition the query was written for (the plan's "unexpressed"
    text, or why text-to-Cypher was triggered) and says the rows already apply it. Bare rows
    next to a long list of graph facts get ignored by the answer model, which then answers
    from the facts and drops the condition ("…but not Palo Alto Networks"). A row that is
    only the name (and / or ticker) of a company named in the question (Palo Alto Networks
    itself, in "name CrowdStrike but not Palo Alto Networks") is left out, with a note.
    """
    if not c or c.error or not c.rows:
        return []
    cond = plan.unexpressed or text_to_cypher.needs_cypher(plan) or "a condition of the question"
    named = {n.lower() for e in plan.entities if e.linked for n in (e.text, e.name, e.ticker) if n}
    rows = [r for r in c.rows
            if not (r and all(isinstance(v, str) and v.lower() in named for v in r.values()))]
    left_out = len(c.rows) - len(rows)
    lines, used = [], 0
    for row in rows[:CYPHER_ROWS]:
        line = ", ".join(f"{k}={v}" for k, v in row.items())
        if used + _tokens(line) > CYPHER_TOKENS:
            break
        lines.append(line)
        used += _tokens(line)
    more = f"\n({len(rows) - len(lines)} more rows not shown)" if len(rows) > len(lines) else ""
    note = (f"\n({left_out} row{'s' if left_out > 1 else ''} naming a company from the question itself "
            "left out)") if left_out else ""
    head = (f'Rows computed by a database query for the part of the question the graph pattern cannot '
            f'express: "{cond}". These rows already apply that condition; use them, not the graph '
            f'facts above, as the answer to it.\n')
    return [Source("C1", "cypher", head + "\n".join(lines) + more + note)] if lines else []


def _vector_filters(plan: QueryPlan, g: GraphResult) -> tuple[list[str] | None, int | None, str]:
    """Companies to filter passages by, a per-company cap, and a note saying where they came from.

    The plan's filer companies come first ("Microsoft's competitors": MSFT's filings), unless
    a step has an unknown company as its subject: then the question is about what those
    companies state themselves ("China risks of PANW's competitors": the competitors'
    filings, not PANW's), and the corpus companies the graph matched to the unknowns come
    first. Then the companies stating the best graph facts. Otherwise no company filter,
    with at most 2 passages per company.
    """
    about_unknowns = any(s.subject.startswith("?") and "Company" in plan.var_types.get(s.subject, [])
                         for s in plan.steps)
    if plan.filer_tickers and not about_unknowns:
        return plan.filer_tickers, None if len(plan.filer_tickers) == 1 else 2, "companies named in the question"

    def ordered(tickers_per_group) -> list[str]:
        """Tickers in order of first appearance, without repeats, capped at FILTER_COMPANIES."""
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


def _best_window(text: str, qvec: list[float]) -> str:
    """The part of a passage (at most PASSAGE_CHARS) that best matches the search text.

    About 40% of chunks are longer than PASSAGE_CHARS, and the sentence that answers the
    question is often not at the start (a risk factor opens with its general title and
    names the specifics later). So every run of whole consecutive sentences that fits is
    embedded with the same local model as the search, and the run closest to the search
    vector `qvec` is kept. "…" marks text left out at either end. A sentence longer than
    the limit on its own is cut at the limit.
    """
    if len(text) <= PASSAGE_CHARS:
        return text
    sents = [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]
    windows: list[tuple[int, int, str]] = []
    for i in range(len(sents)):
        body, j = sents[i][:PASSAGE_CHARS], i + 1
        while j < len(sents) and len(body) + 1 + len(sents[j]) <= PASSAGE_CHARS:
            body, j = body + " " + sents[j], j + 1
        windows.append((i, j, body))
        if j == len(sents):  # later starts only give shorter runs ending at the same place
            break
    vecs = get_embed_model().get_text_embedding_batch([w[2] for w in windows])
    scores = [sum(a * b for a, b in zip(v, qvec)) for v in vecs]
    i, j, body = windows[max(range(len(windows)), key=lambda k: scores[k])]
    return ("… " if i > 0 else "") + body + (" …" if j < len(sents) else "")


def _wants_outside(plan: QueryPlan, tickers: list[str] | None) -> bool:
    """True if some passage slots should go to companies the graph facts did not name.

    Only for one-step "which companies ..." questions (no company named as the filer) whose
    passages are otherwise limited to the graph's companies. The graph covers only part of
    the corpus, and its facts may fit the question only loosely, so a company that states
    the fact in its filing can be missing from the graph. In such a question one passage can
    state the whole fact ("we depend on a few semiconductor suppliers"). In a multi-hop
    question it cannot: a passage about some company's China risks does not show that the
    company is a competitor of the one asked about, so those keep the graph filter.
    """
    return bool(tickers) and plan.qtype == "cross_company" and not plan.filer_tickers


def _outside(text: str, plan: QueryPlan, g: GraphResult, tickers: list[str]) -> list[Hit]:
    """Up to OUTSIDE_PASSAGES passages, one per company, from companies with no graph fact shown.

    Searches all companies with the plan's years and sections, then drops every company
    that the graph facts already name or that the passage filter used, so these slots only
    add companies the graph did not find. If the question names an entity ("which companies
    name CrowdStrike"), a passage must mention it (as written in the question or by its
    graph name): a competition section that sounds alike but never names CrowdStrike would
    only add noise. Fewer than OUTSIDE_PASSAGES may come back; the caller fills the rest.
    """
    known = set(tickers)
    for grp in g.groups:
        known |= grp.stated_by | {n.ticker for n in grp.nodes.values() if n.ticker}
    names = _name_patterns(plan)
    hits = vector_search.search(text, OUTSIDE_FETCH, None, plan.year_from, plan.year_to,
                                plan.sections or None, per_company=1)
    keep = [h for h in hits if h.ticker not in known
            and (not names or any(p.search(h.text) for p in names))]
    return keep[:OUTSIDE_PASSAGES]


def _name_patterns(plan: QueryPlan) -> list[re.Pattern]:
    """Patterns finding the question's linked entities in passage text, as whole words.

    A corpus company is found by its short name as filings write it ("CrowdStrike", in title
    case or capitals, so "Box" the company is not "box" the word) or as the question wrote it
    ("CRWD"); any other entity by its question text or graph name, in any case.
    """
    out: list[re.Pattern] = []
    for e in plan.entities:
        if not e.linked:
            continue
        if e.label == "Company" and e.ticker and (pat := claim_check.company_pattern(e.ticker)):
            out += [pat, re.compile(rf"(?<!\w){re.escape(e.text)}(?!\w)")]
        else:
            out += [re.compile(rf"(?<!\w){re.escape(n)}(?!\w)", re.I) for n in {e.text, e.name} if n]
    return out


def build_prompt(question: str, sources: list[Source], graph_title: str) -> str:
    """The user prompt: the sources grouped by kind, then the question."""
    blocks = []
    kinds = [("graph", graph_title),
             ("graph_reverse", "Reverse direction only (the other company said it)"),
             ("year", "Year-by-year summary"), ("cypher", "Computed rows (stated facts only)"),
             ("passage", "Filing passages"),
             ("passage_outside", "Filing passages from companies without a matching graph fact "
                                 "(the graph may not cover them yet)")]
    for kind, title in kinds:
        # The note on results not shown belongs to the graph block it describes.
        items = [s for s in sources if s.kind == kind or (kind == "graph" and s.kind == "graph_note")]
        if items:
            blocks.append(f"{title}:\n" + "\n".join(f"[{s.key}] {s.text}" for s in items))
    return "\n\n".join(blocks) + f"\n\nQuestion: {question}"


def _answer_limit(llm, prompt: str) -> int:
    """The answer's token limit: MAX_ANSWER_TOKENS, lowered so that the prompt plus the answer
    still fit in one minute of the backend's tokens-per-minute limit (Groq: 8K). A single call
    larger than that window would be refused outright, so a long context gets a shorter answer.
    """
    tpm = getattr(llm, "tpm", None)
    if tpm is None:
        return MAX_ANSWER_TOKENS
    return min(MAX_ANSWER_TOKENS, tpm.limit - _tokens(SYSTEM_PROMPT + prompt) - TPM_MARGIN)


def answer(question: str, backend: str | None = None, query_text: str = "topic") -> HybridAnswer:
    """Answer one question with graph facts, computed rows and passages, citing every claim.

    `query_text`: what vector search embeds, the full question or the plan's topic.
    If no source is found, the answer LLM is not called.
    """
    from sec10k.extract.llm_extract import call_cached, drop_cached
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
    split = _wants_outside(plan, tickers)
    outside = _outside(text, plan, g, tickers) if split else []
    # Slots the outside search could not fill go back to the filtered passages.
    hits = vector_search.search(text, PASSAGES - len(outside), tickers, plan.year_from,
                                plan.year_to, plan.sections or None, cap)
    route.append(f"vector: {len(hits)} passages ({why}"
                 + (f": {', '.join(tickers)}" if tickers else "") + ")")
    if split:
        route.append(f"vector: {len(outside)} passages from companies without a matching graph fact"
                     + (f": {', '.join(h.ticker for h in outside)}" if outside else ""))

    coverage = _graph_coverage()
    years = _year_sources(plan, g, coverage)
    budget = GRAPH_TOKENS - sum(_tokens(s.text) for s in years)
    sources = _graph_sources(plan, g, budget) + years + _cypher_sources(cypher, plan)
    qvec = get_embed_model().get_query_embedding(text) if hits or outside else None
    for i, (h, kind) in enumerate([(h, "passage") for h in hits]
                                  + [(h, "passage_outside") for h in outside], 1):
        body = _best_window(h.text, qvec)
        sources.append(Source(f"P{i}", kind, f"{h.company} ({h.citation()}) | {h.heading or '-'}\n{body}"))

    if not sources:
        return HybridAnswer(question, "No relevant facts or passages were found.", plan, g, cypher,
                            hits + outside, sources, route, tokens, time.time() - t0)
    shown = sum(s.kind in ("graph", "graph_reverse") for s in sources)  # facts, not the note
    header = graph_header(plan, g, shown, coverage)
    prompt = build_prompt(question, sources, header)
    if _tokens(prompt) > CONTEXT_TOKENS + 800:
        route.append(f"context ~{_tokens(prompt):,} tokens (over the {CONTEXT_TOKENS:,} target)")
    llm = get_llm(backend)
    # A long context leaves the answer too little room under the tokens-per-minute limit, so
    # it would be cut off. Passages are the least specific sources: drop them from the end.
    n_dropped = 0
    while _answer_limit(llm, prompt) < MIN_ANSWER_TOKENS and any(s.kind.startswith("passage") for s in sources):
        last = max(i for i, s in enumerate(sources) if s.kind.startswith("passage"))
        sources.pop(last)
        n_dropped += 1
        prompt = build_prompt(question, sources, header)
    if n_dropped:
        route.append(f"context: {n_dropped} passages dropped to leave the answer "
                     f"{_answer_limit(llm, prompt):,} tokens")
    res = call_cached(llm, SYSTEM_PROMPT, prompt, _answer_limit(llm, prompt), ANSWER_REASONING_EFFORT)
    r = res.response
    tokens["answer"] = (r.input_tokens, r.output_tokens, res.cached)
    if r.finish_reason == "length":
        # Not kept in the cache: the cache key ignores the limit, so a kept cut-off answer would
        # come back even after the limit is raised. Asking again costs a new call.
        drop_cached(llm, SYSTEM_PROMPT, prompt, ANSWER_REASONING_EFFORT)
        route.append(f"answer cut off: it reached the {r.output_tokens:,}-token answer limit "
                     "(not cached)")
    text = r.text.strip()
    checks = claim_check.check(text, {s.key: s.text for s in sources}, claim_check.plan_topics(plan))
    route.append(f"claim check: {claim_check.summary(checks)}")
    # Only the passages the model was given: any dropped above were the last ones.
    kept = (hits + outside)[:sum(s.kind.startswith("passage") for s in sources)]
    return HybridAnswer(question, text, plan, g, cypher, kept, sources, route,
                        tokens, time.time() - t0, checks)


def show(a: HybridAnswer, with_sources: bool = True) -> str:
    """The answer, the route taken, the sources (shortened) and the token use, for reading by hand."""
    lines = [f"Q: {a.question}", "", a.text, "", "Route:"] + [f"  {r}" for r in a.route]
    lines += [f"  plan warning: {w}" for w in a.plan.warnings]
    if with_sources:
        lines.append("Sources:")
        for s in a.sources:
            first = s.text.splitlines()[0]
            lines.append(f"  [{s.key}] {first[:160]}{'…' if len(first) > 160 else ''}")
    if a.checks:
        lines.append(claim_check.show(a.checks))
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
