"""Graph retrieval: turns a checked query plan into facts from the knowledge graph, with evidence.

What it does: compiles the plan's pattern steps into one Cypher query and runs it. Each step
becomes a fixed Cypher fragment; node ids, years and relation names go in only as values
taken from the checked plan, never as text written by a model. The rows that come back are
grouped by the unknowns of the question (the "?x" variables) and returned with the fiscal
years, the filer that stated each fact, and evidence quotes with citations
(company, fiscal year, section).

Why it is needed: questions such as "which companies name CrowdStrike as a competitor" or
"what China-related risks do Palo Alto Networks' competitors mention" need facts from many
filings joined together. Vector search finds passages that sound similar; the graph lists
the exact facts. The answer step (6.6) combines both.

How the pieces of a pattern are matched:
  - **Named entities** match their node, plus any node linked to it as a subsidiary or
    product (asking about Amazon also finds facts about Amazon Web Services).
  - **Topics** (a named risk or theme, e.g. "AI") match a set of Risk/Theme nodes: the
    nearest names in the entity vector index above `TOPIC_MIN_SCORE`, widened to every member
    of their clusters, plus the names that contain every word of the topic (full-text index,
    not widened: a name merely containing "AI" may sit in a cluster of unrelated risks). The
    keyword half matters for short topics: the vector of "AI" sits far from long risk
    phrases that mention AI.
  - **Names that could not be linked** match any node, with a warning.
  - **COMPETES_WITH and PARTNERS_WITH** are matched in both directions. Each fact is tagged
    `as_asked` (the direction in the plan) or `reverse` (the other company said it), so the
    answer can say who named whom. Whether "X's competitors" means the companies X names
    or the ones naming X is ambiguous, and the graph holds both.
  - Only facts that passed the extraction check (`verified`) are used; the number dropped
    is reported.

Result shapes (chosen from the plan):
  - `facts`: groups of the variables' values, best supported first (most filers, most years).
  - `by_year`: the same, plus per fiscal year which values appear and what changed from one
    year to the next (change-over-time questions; this mode wins over ranking). The year
    summary uses only facts in the direction the question asked.
  - `ranked`: values of `plan.rank_by` counted by number of distinct filing companies, risks
    and themes counted per cluster (questions such as "which risks are shared by the most
    companies").

Run from the project root:  .venv/bin/python -m sec10k.retrieval.graph_search "question" [--backend groq]
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass, field

from sec10k.graph.entity_embed import keyword_hits, nearest
from sec10k.graph.schema import VALIDATION_SCHEMA
from sec10k.graph.store import shared_graph_store
from sec10k.ingest.loader import SECTION_TITLES
from sec10k.retrieval.query import ANY_SEP, SYMMETRIC, TOPIC_TYPES, QueryPlan, any_of, understand

MAX_ROWS = 5000          # safety limit on raw rows from one query
MAX_GROUPS = 40          # groups handed on; keeps the answer prompt within Groq's per-minute limit
QUOTES_PER_GROUP = 2     # evidence quotes kept per group
TOP_RANKED = 15          # values returned by a ranked query
TOPIC_MIN_SCORE = 0.76   # cosine similarity a Risk/Theme name needs to belong to a topic
TOPIC_K = 200            # most Risk/Theme names taken per topic before widening to clusters
TOPIC_MARGIN = 0.10      # names must also be within this of the best match (relative cutoff)
ALT_MAX_RATIO = 3        # an alternative wording matching more than this many times the topic's
ALT_MIN_BASE = 10        #   own names (at least ALT_MIN_BASE) is broader than the topic: dropped
NAMES_PER_YEAR_CHANGE = 10  # names listed per year in the change summary


@dataclass
class Node:
    """A graph node in a result: id, display name, type and ticker (corpus companies only)."""
    id: str
    name: str
    label: str | None
    ticker: str | None = None


@dataclass
class Evidence:
    """One supporting quote and where it comes from, e.g. "PANW FY2024, Item 1 Business".

    `step` is the pattern step (link) the quote supports, so every link of a multi-step
    fact can keep a quote of its own.
    """
    citation: str
    quote: str
    chunk_id: str
    fiscal_year: int
    step: int = 0


@dataclass
class Link:
    """The support for one step of the pattern within a group: which relations matched, and
    per direction the fiscal years of the filings that state it and who stated them.

    Each step keeps its own years because the steps of a chain are separate statements:
    in "FTNT competes with PANW -> FTNT faces risk X -> X concerns China", the competitor
    link may be stated in every year and the risk in one. Directions are split because
    "PANW names X" and "X names PANW" are different statements with their own years and
    filers (only COMPETES_WITH / PARTNERS_WITH have a "reverse"). `per_relation` holds the
    same per relation, for a step that allows several ("names Accenture as a partner or as a
    competitor"), so the answer can tell which relation each year belongs to.
    """
    relations: set[str] = field(default_factory=set)
    years_by_dir: dict[str, set[int]] = field(default_factory=dict)
    stated_by_dir: dict[str, set[str]] = field(default_factory=dict)
    per_relation: dict[str, "Link"] = field(default_factory=dict)


@dataclass
class Group:
    """One answer candidate: the nodes the question's variables matched, and its support.

    `nodes`: variable -> node. `matched`: names of the named/topic nodes the facts actually
    touched (e.g. "Amazon Web Services" when the question said Amazon). `links`: step index
    -> that step's support (years and filers per direction). `directions`: "as_asked" when
    at least one matching chain has every link in the direction asked, "reverse" when at
    least one has a link stated the other way. `years` / `stated_by`: all filing years and
    filers over all links, used only to rank groups by how well supported they are.
    """
    nodes: dict[str, Node]
    relations: set[str] = field(default_factory=set)
    years: set[int] = field(default_factory=set)
    stated_by: set[str] = field(default_factory=set)
    directions: set[str] = field(default_factory=set)
    links: dict[int, Link] = field(default_factory=dict)
    matched: set[str] = field(default_factory=set)
    evidence: list[Evidence] = field(default_factory=list)

    def label(self) -> str:
        """The group's values as one short string, e.g. "?x=Fortinet, Inc."."""
        return ", ".join(f"{v}={n.name}" for v, n in self.nodes.items()) or "(the named entities)"


@dataclass
class GraphResult:
    """What graph retrieval found for one plan.

    `mode`: facts, by_year, ranked or none (no steps: nothing to look up in the graph).
    `groups`: answer candidates, best supported first. `by_year`: fiscal year -> names of the
    focus variable's values (by_year mode). `changes`: one line per year saying what was added
    and dropped. `ranked`: rows of a ranked query; `rank_counts` says what its counts count:
    "" for filing companies, else the step counted per value (e.g. "COMPETES_WITH ?y"). `cypher` / `params`: the query that ran,
    for checking by hand. `n_groups_total`: groups before the MAX_GROUPS cut (ranked mode:
    ranked values before the TOP_RANKED cut);
    `n_as_asked_total`: those with at least one fact in the direction asked. `truncated`: the
    facts query hit MAX_ROWS, so the totals and year counts are lower bounds.
    """
    plan: QueryPlan
    mode: str
    groups: list[Group] = field(default_factory=list)
    by_year: dict[int, list[str]] = field(default_factory=dict)
    changes: list[str] = field(default_factory=list)
    ranked: list[dict] = field(default_factory=list)
    rank_counts: str = ""
    cypher: str = ""
    params: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    n_rows: int = 0
    dropped_unverified: int = 0
    n_groups_total: int = 0
    n_as_asked_total: int = 0
    truncated: bool = False


# --------------------------------------------------------------------------------------
# Matching named entities and topics
# --------------------------------------------------------------------------------------
def anchor_ids(store, node_id: str, label: str | None) -> list[str]:
    """The node itself plus, for a company, the nodes linked to it as subsidiary or product."""
    ids = [node_id]
    if label == "Company":
        rows = store.structured_query(
            "MATCH (n)-[:SUBSIDIARY_OF|PRODUCT_OF]->(:__Node__ {id: $id}) RETURN n.id AS id",
            param_map={"id": node_id})
        ids += [r["id"] for r in rows]
    return ids


def topic_ids(store, text: str, labels: set[str],
              alternatives: list[str] | tuple = ()) -> tuple[list[str], str]:
    """Risk/Theme nodes that belong to a topic, and a one-line note of how many were found.

    Takes the nearest names of the given types with similarity >= TOPIC_MIN_SCORE and adds
    every member of their clusters (clusters group differently worded versions of one risk),
    plus the names containing every word of the topic. Keyword hits are not widened: a name
    that merely contains "AI" ("AI regulation and privacy laws") can sit in a cluster of
    risks that have nothing to do with AI. The meaning cutoff is relative as well as fixed:
    a name must score at least TOPIC_MIN_SCORE and within TOPIC_MARGIN of the best match.
    When the topic matches a name almost exactly ("generative AI" 0.999), broader names that
    still clear the fixed cutoff ("AI" 0.765, "generative design" 0.835) are left out; when
    the best match is only moderate (a long risk phrase), the fixed cutoff decides as before.
    `alternatives` are other wordings of the same
    topic from the query plan ("artificial intelligence" for "AI"). They are searched by
    keyword only: a name must contain every word of one, which keeps them precise, whereas
    matching each by meaning and widening to clusters would add loosely related risks
    ("concentration of chip suppliers" is close in meaning to revenue concentration).

    An alternative that matches far more names than the topic itself (more than ALT_MAX_RATIO
    times) is a broader term, not another wording, and is dropped: "AI" for "generative AI"
    matches 227 names against 30, and would count every AI theme as generative AI. The
    query prompt forbids broader alternatives, but the model does not always follow it.
    """
    hits = [h for lab in sorted(labels) for h in nearest(text, TOPIC_K, lab)]
    best = max((h["score"] for h in hits), default=0.0)
    cutoff = max(TOPIC_MIN_SCORE, best - TOPIC_MARGIN)
    by_vector = {h["id"] for h in hits if h["score"] >= cutoff}
    by_keyword = {h["id"] for lab in sorted(labels) for h in keyword_hits(text, lab)}
    base = max(len(by_vector | by_keyword), ALT_MIN_BASE)
    kept, dropped = [], []
    for alt in alternatives:
        hits = {h["id"] for lab in sorted(labels) for h in keyword_hits(alt, lab)}
        if len(hits) > ALT_MAX_RATIO * base:
            dropped.append(f"{alt!r} ({len(hits)} names)")
        else:
            kept.append(alt)
            by_keyword |= hits
    alternatives = kept
    if not (by_vector or by_keyword):
        return [], f"topic '{text}': no {'/'.join(sorted(labels))} name is close enough"
    widened = set(by_vector)
    if by_vector:
        # One row per id: LlamaIndex's query helper drops long lists from results.
        rows = store.structured_query("""
            MATCH (n:__Node__) WHERE n.id IN $ids
            OPTIONAL MATCH (n)-[:IN_CLUSTER]->(:__Node__)<-[:IN_CLUSTER]-(m)
            WITH collect(DISTINCT n.id) + collect(DISTINCT m.id) AS all
            UNWIND all AS id RETURN DISTINCT id""", param_map={"ids": sorted(by_vector)})
        widened |= {r["id"] for r in rows}
    ids = sorted(widened | by_keyword)
    also = f" (also by keyword as {', '.join(repr(a) for a in alternatives)})" if alternatives else ""
    if dropped:
        also += (f"; broader alternatives dropped: {', '.join(dropped)}, more than "
                 f"{ALT_MAX_RATIO}x the topic's own {base}")
    return ids, (f"topic '{text}'{also}: {len(by_vector)} {'/'.join(sorted(labels))} names by meaning "
                 f"(>= {cutoff:.2f}, {len(widened)} with their clusters), "
                 f"{len(by_keyword)} by keyword, {len(ids)} together")


def _position_types(rels: list[str], side: int) -> set[str]:
    """Node types the schema allows on one side (0 = subject, 2 = object) of these relations."""
    return {t[side] for t in VALIDATION_SCHEMA if t[1] in rels}


# --------------------------------------------------------------------------------------
# Compiling the plan into Cypher
# --------------------------------------------------------------------------------------
@dataclass
class _Compiled:
    """A compiled pattern: MATCH lines, WHERE conditions, parameters and the Cypher variables.

    `vars`: Cypher variable -> plan term, for the unknowns and unlinked names (the grouping
    key). `anchors`: Cypher variable -> plan term, for named entities and topics.
    `rels`: Cypher relationship variable -> (step index, direction expression).
    """
    matches: list[str]
    where: list[str]
    params: dict
    vars: dict[str, str]
    anchors: dict[str, str]
    rels: dict[str, str]
    var_of_term: dict[str, str]


def compile_plan(plan: QueryPlan, store, warnings: list[str]) -> _Compiled:
    """Turn the plan's steps into Cypher pieces; every value goes in as a parameter.

    Each step becomes one MATCH with its own relationship variable. Variables shared between
    steps join them (that is what makes a pattern multi-hop). Years and the verified check
    are applied later by the caller, per relationship.
    """
    c = _Compiled([], [], {}, {}, {}, {}, {})
    labelled: set[str] = set()

    def term_var(term: str, types: set[str]) -> str:
        """The Cypher variable for a plan term, created on first use so shared terms join steps."""
        if term in c.var_of_term:
            return c.var_of_term[term]
        if term.startswith("?"):
            v = "v_" + re.sub(r"\W", "_", term[1:])
            c.vars[v] = term
        elif ANY_SEP in term and any(plan.entity(p) and plan.entity(p).linked for p in any_of(term)):
            # "Any of these named things": one anchor matching all their nodes.
            parts = [plan.entity(p) for p in any_of(term)]
            v = f"a{len(c.anchors)}"
            c.params[v] = sorted({i for e in parts if e and e.linked for i in anchor_ids(store, e.id, e.label)})
            c.where.append(f"{v}.id IN ${v}")
            c.anchors[v] = term
            unlinked = [p for p, e in zip(any_of(term), parts) if not (e and e.linked)]
            if unlinked:
                warnings.append(f"{', '.join(repr(p) for p in unlinked)} not linked to a graph node; "
                                f"matched only the others in '{term}'")
        else:
            e = plan.entity(term)
            if e and e.linked:
                v = f"a{len(c.anchors)}"
                c.params[v] = anchor_ids(store, e.id, e.label)
                c.where.append(f"{v}.id IN ${v}")
                c.anchors[v] = term
            elif e and e.method == "topic":
                v = f"a{len(c.anchors)}"
                ids, note = topic_ids(store, term, (types & set(TOPIC_TYPES)) or set(TOPIC_TYPES),
                                      e.alternatives)
                warnings.append(note)
                c.params[v] = ids
                c.where.append(f"{v}.id IN ${v}")
                c.anchors[v] = term
            else:
                v = f"u{len(c.vars)}"
                c.vars[v] = term
                warnings.append(f"'{term}' is not linked to a graph node; it matches any node here")
        c.var_of_term[term] = v
        return v

    def node(v: str) -> str:
        """`(v:Label)` the first time a variable with one known type appears, else `(v)`."""
        types = plan.var_types.get(c.vars.get(v, ""), [])
        if v not in labelled and len(types) == 1:
            labelled.add(v)
            return f"({v}:{types[0]})"
        labelled.add(v)
        return f"({v})"

    touching: dict[str, list[tuple[str, str]]] = {}   # variable -> (relationship variable, "s" / "o")
    for i, step in enumerate(plan.steps):
        s = term_var(step.subject, _position_types(step.relations, 0))
        o = term_var(step.object, _position_types(step.relations, 2))
        r = f"r{i}"
        for v, role in ((s, "s"), (o, "o")):
            touching.setdefault(v, []).append((r, role))
        rel = "|".join(step.relations)
        if set(step.relations) <= SYMMETRIC:
            c.matches.append(f"MATCH {node(s)}-[{r}:{rel}]-{node(o)}")
            c.rels[r] = f"CASE WHEN startNode({r}) = {s} THEN 'as_asked' ELSE 'reverse' END"
        else:
            c.matches.append(f"MATCH {node(s)}-[{r}:{rel}]->{node(o)}")
            c.rels[r] = "'as_asked'"

    # Steps joined through a non-company node (a risk, product, segment, ...; an unknown, a topic
    # or a linked node) that say something
    # *about* the node must come from the filing that names it. Such nodes are shared: "compliance
    # with privacy laws" is one Risk node for every filer using that wording, so without this,
    # "GEN faces risk X" (GEN's 10-K) could join "risk X concerns China" (another company's 10-K).
    # - Steps where the node is the subject ("X concerns China", "X concerns Taiwan") share one filing.
    # - Each of them must share a filing with at least one step that points at the node.
    # - Steps that only point at the node ("PANW faces X", "CRWD faces X") stay free: they are
    #   statements of different filers, and "which risks do PANW and CRWD both name" needs that.
    # Company joins stay free too: "X competes with Microsoft" and "X partners with Microsoft"
    # may be stated by different filers.
    def same(a: str, b: str) -> str:
        """Cypher condition: relationships `a` and `b` come from the same filing (ticker + year)."""
        return f"{a}.ticker = {b}.ticker AND {a}.fiscal_year = {b}.fiscal_year"

    def node_types(v: str) -> list[str]:
        """Possible types of a pattern node: a variable's from the plan, a linked node's label,
        Risk / Theme for a topic. Unlinked names have none (they match any node)."""
        if v in c.vars:
            return plan.var_types.get(c.vars[v], [])
        e = plan.entity(c.anchors[v])
        if e and e.linked and e.label:
            return [e.label]
        return list(TOPIC_TYPES) if e and e.method == "topic" else []

    for v, uses in touching.items():
        types = node_types(v)
        if len(uses) < 2 or not types or "Company" in types:
            continue
        subj = [r for r, role in uses if role == "s"]
        obj = [r for r, role in uses if role == "o"]
        for a, b in zip(subj, subj[1:]):
            c.where.append(same(a, b))
        if subj and obj:
            c.where.append("(" + " OR ".join(f"({same(subj[0], o)})" for o in obj) + ")")
    return c


def _year_conditions(plan: QueryPlan, rels: list[str]) -> list[str]:
    """WHERE conditions limiting every fact to the plan's fiscal-year range."""
    out = []
    for r in rels:
        if plan.year_from:
            out.append(f"{r}.fiscal_year >= $year_from")
        if plan.year_to:
            out.append(f"{r}.fiscal_year <= $year_to")
    return out


def _node_map(v: str) -> str:
    """Cypher map of a node's id, name, type and ticker."""
    return (f"{{id: {v}.id, name: {v}.name, ticker: {v}.ticker, "
            f"label: [l IN labels({v}) WHERE NOT l STARTS WITH '__'][0]}}")


def citation(ticker: str, year: int, chunk_id: str) -> str:
    """Source label of a quote, e.g. "PANW FY2024, Item 1 Business" (section read from the chunk id)."""
    section = chunk_id.split(":")[1] if chunk_id.count(":") >= 2 else ""
    return f"{ticker} FY{year}, {SECTION_TITLES.get(section, section)}"


# --------------------------------------------------------------------------------------
# Running the three result shapes
# --------------------------------------------------------------------------------------
def _facts(plan: QueryPlan, store, c: _Compiled, res: GraphResult) -> list[dict]:
    """Run the pattern and return raw rows: node maps and one fact map per step."""
    rels = list(c.rels)
    where = c.where + _year_conditions(plan, rels)
    nodes = ", ".join(f"{v}: {_node_map(v)}" for v in [*c.vars, *c.anchors])
    facts = ", ".join(
        f"{{step: {i}, rel: type({r}), by: {r}.ticker, year: {r}.fiscal_year, ev: {r}.evidence, "
        f"chunks: {r}.chunk_ids, verified: {r}.verified, dir: {d}, "
        f"both: {'true' if plan.steps[i].both_ways else 'false'}}}"
        for i, (r, d) in enumerate(c.rels.items()))
    res.cypher = "\n".join(c.matches) + (f"\nWHERE {' AND '.join(where)}" if where else "") + \
        f"\nRETURN {{{nodes}}} AS nodes, [{facts}] AS facts\nLIMIT $max_rows"
    res.params = {**c.params, "year_from": plan.year_from, "year_to": plan.year_to, "max_rows": MAX_ROWS}
    rows = store.structured_query(res.cypher, param_map=res.params)
    if len(rows) >= MAX_ROWS:
        res.truncated = True
        res.warnings.append(f"more than {MAX_ROWS} matching rows; only the first {MAX_ROWS} were used")
    return rows


def _answers(fact: dict) -> bool:
    """True if a fact counts as an answer: stated in the direction asked, or on a step whose
    direction the plan left open (`Step.both_ways`)."""
    return fact["dir"] == "as_asked" or fact["both"]


def _group(rows: list[dict], c: _Compiled, res: GraphResult) -> list[Group]:
    """Group raw rows by the variables' nodes; drop rows with an unverified fact."""
    groups: dict[tuple, Group] = {}
    for row in rows:
        if not all(f["verified"] for f in row["facts"]):
            res.dropped_unverified += 1
            continue
        nodes = {c.vars[v]: Node(**row["nodes"][v]) for v in c.vars}
        key = tuple(n.id for n in nodes.values())
        g = groups.setdefault(key, Group(nodes))
        for v in c.anchors:
            g.matched.add(row["nodes"][v]["name"])
        # A chain is in the direction asked only if every one of its links is; a link whose
        # direction the plan could not settle (`both`) counts as asked either way.
        g.directions.add("as_asked" if all(_answers(f) for f in row["facts"]) else "reverse")
        for f in row["facts"]:
            g.relations.add(f["rel"])
            g.years.add(f["year"])
            g.stated_by.add(f["by"])
            link = g.links.setdefault(f["step"], Link())
            link.relations.add(f["rel"])
            link.years_by_dir.setdefault(f["dir"], set()).add(f["year"])
            link.stated_by_dir.setdefault(f["dir"], set()).add(f["by"])
            sub = link.per_relation.setdefault(f["rel"], Link({f["rel"]}))
            sub.years_by_dir.setdefault(f["dir"], set()).add(f["year"])
            sub.stated_by_dir.setdefault(f["dir"], set()).add(f["by"])
            for quote, chunk in zip(f["ev"] or [], f["chunks"] or []):
                g.evidence.append(Evidence(citation(f["by"], f["year"], chunk), quote, chunk, f["year"],
                                           f["step"]))
    # Facts in the direction asked come first, then the best supported (most filers, years).
    out = sorted(groups.values(), key=lambda g: ("as_asked" not in g.directions,
                                                 -len(g.stated_by), -len(g.years), g.label()))
    for g in out:
        g.evidence = _pick_quotes(g)
    return out


def _pick_quotes(g: Group) -> list[Evidence]:
    """The quotes a group keeps: the newest one for each link first, then the newest others.

    Picking only the newest quotes of the whole group can leave a link with none: in "PANW
    competes with FTNT -> FTNT faces a China risk", both could be PANW's competitor sentences
    and FTNT's risk sentence would be lost. One sentence often supports several links (the
    risk and its country), so a quote counts for every link it was found on. The total is
    QUOTES_PER_GROUP, or more when the group has more links than that.
    """
    steps_of: dict[str, set[int]] = {}
    newest: list[Evidence] = []
    for e in sorted(g.evidence, key=lambda e: -e.fiscal_year):
        if e.quote not in steps_of:
            newest.append(e)
        steps_of.setdefault(e.quote, set()).add(e.step)
    kept, covered = [], set()
    for step in sorted(g.links):
        if step in covered:
            continue
        e = next((e for e in newest if step in steps_of[e.quote]), None)
        if e:
            kept.append(e)
            covered |= steps_of[e.quote]
    for e in newest:
        if len(kept) >= QUOTES_PER_GROUP:
            break
        if e not in kept:
            kept.append(e)
    return sorted(kept, key=lambda e: -e.fiscal_year)


def _year_summary(plan: QueryPlan, rows: list[dict], c: _Compiled, res: GraphResult) -> None:
    """Fill `by_year` and `changes` for the focus variable.

    The focus is the first unknown ("?x") in the steps, the same one the answer's year lines
    describe; names that could not be linked are never the focus. A question with no unknowns ("How did
    Okta's focus on AI change?") uses the first step's object instead, so the summary shows
    which matched topic nodes appeared in which year.
    Only facts in the direction the question asked count here: for "how did PANW's named
    competitors change", a company that names PANW is not one PANW named.
    A row counts in fiscal year Y only when every one of its links is from Y, so each year is
    a true snapshot: "in FY2023 PANW named FTNT and FTNT reported a China risk". Rows whose
    links never share a year still appear in the fact lines, just not in this summary.
    """
    focus = next((v for v, term in c.vars.items() if term.startswith("?")), None) \
        or c.var_of_term[plan.steps[0].object]
    per_year: dict[int, set[str]] = {}
    for row in rows:
        if not all(f["verified"] and _answers(f) for f in row["facts"]):
            continue
        years = {f["year"] for f in row["facts"]}
        if len(years) == 1:
            per_year.setdefault(years.pop(), set()).add(row["nodes"][focus]["name"])
    res.by_year = {y: sorted(n) for y, n in sorted(per_year.items())}
    years = sorted(per_year)
    for prev, cur in zip(years, years[1:]):
        added, dropped = per_year[cur] - per_year[prev], per_year[prev] - per_year[cur]

        def names(s: set[str]) -> str:
            """Up to NAMES_PER_YEAR_CHANGE names, then 'and N more'."""
            listed = sorted(s)[:NAMES_PER_YEAR_CHANGE]
            return ", ".join(listed) + (f" and {len(s) - len(listed)} more" if len(s) > len(listed) else "")
        res.changes.append(f"FY{cur}: {len(per_year[cur])} (vs {len(per_year[prev])} in FY{prev})"
                           + (f"; added: {names(added)}" if added else "")
                           + (f"; dropped: {names(dropped)}" if dropped else ""))


def _ranked(plan: QueryPlan, store, c: _Compiled, res: GraphResult) -> None:
    """Count distinct filing companies per value of `plan.rank_by` (per cluster for risks/themes).

    When the ranked unknown is a company in the subject of its step ("which company names the
    most competitors": ?x COMPETES_WITH ?y, ranked by ?x), the filer is that company itself, so
    every count would be 1. Then the distinct objects are counted instead (competitors named
    per company), and `rank_counts` says so.
    Only the TOP_RANKED values come back, so a second, small query counts all of them
    (`n_groups_total`): the answer can then say the list was cut instead of looking complete.
    """
    item = c.var_of_term[plan.rank_by]
    # The filer counted is the one stating the fact that binds the ranked variable.
    step_i = next(i for i, s in enumerate(plan.steps) if plan.rank_by in (s.subject, s.object))
    rk = f"r{step_i}"
    step = plan.steps[step_i]
    by_objects = step.subject == plan.rank_by and "Company" in plan.var_types.get(plan.rank_by, [])
    other = c.var_of_term[step.object]
    res.rank_counts = f"{'|'.join(step.relations)} {step.object}" if by_objects else ""
    counted = "collect(DISTINCT other.name)" if by_objects else "collect(DISTINCT rk.ticker)"
    rels = list(c.rels)
    # Only facts stated in the direction asked count (as `_answers` does for the other shapes);
    # without this a symmetric link is also counted from its far end, where the filer is the item.
    directed = [f"{d} = 'as_asked'" for i, (r, d) in enumerate(c.rels.items())
                if not plan.steps[i].both_ways and d != "'as_asked'"]
    where = c.where + _year_conditions(plan, rels) + [f"{r}.verified" for r in rels] + directed
    body = "\n".join(c.matches) + (f"\nWHERE {' AND '.join(where)}" if where else "") + f"""
WITH {item} AS item, {rk} AS rk, {other} AS other
OPTIONAL MATCH (item)-[:IN_CLUSTER]->(cl)
WITH coalesce(cl, item) AS grp, item, rk, other"""
    res.cypher = body + """
WITH grp, """ + counted + """ AS vals, collect(DISTINCT item.name) AS wordings,
     collect(DISTINCT {by: rk.ticker, year: rk.fiscal_year, ev: rk.evidence[0], chunk: rk.chunk_ids[0]}) AS ex
RETURN grp.name AS name, grp.id AS id, size(vals) AS n_companies, vals[..15] AS companies,
       size(wordings) AS n_wordings, wordings[..3] AS wordings, ex[..2] AS examples
ORDER BY n_companies DESC, name LIMIT $top"""
    res.params = {**c.params, "year_from": plan.year_from, "year_to": plan.year_to, "top": TOP_RANKED}
    res.ranked = store.structured_query(res.cypher, param_map=res.params)
    res.n_groups_total = store.structured_query(body + "\nRETURN count(DISTINCT grp) AS n",
                                                param_map=res.params)[0]["n"]
    for r in res.ranked:
        r["examples"] = [{**e, "citation": citation(e["by"], e["year"], e["chunk"] or "")}
                         for e in r["examples"]]


def search(plan: QueryPlan) -> GraphResult:
    """Look up the facts that answer a plan and return them grouped, by year, or ranked.

    A plan without steps (a "how is X described" question) has nothing to look up in the
    graph: the result is empty with mode "none", and vector search alone serves it.
    """
    res = GraphResult(plan, "none")
    if not plan.steps:
        return res
    store = shared_graph_store()
    c = compile_plan(plan, store, res.warnings)
    if plan.rank_by and not plan.compare_years:  # a change question is answered year by year
        res.mode = "ranked"
        _ranked(plan, store, c, res)
        return res
    res.mode = "by_year" if plan.compare_years else "facts"
    rows = _facts(plan, store, c, res)
    res.n_rows = len(rows)
    groups = _group(rows, c, res)
    res.n_groups_total = len(groups)
    res.n_as_asked_total = sum("as_asked" in g.directions for g in groups)
    res.groups = groups[:MAX_GROUPS]
    if len(groups) > MAX_GROUPS:
        res.warnings.append(f"{len(groups)} groups found; the {MAX_GROUPS} best supported are kept")
    if res.mode == "by_year":
        _year_summary(plan, rows, c, res)
    return res


def show(res: GraphResult, max_groups: int = 10) -> str:
    """A readable summary of a graph result, for the command line and for checking by hand."""
    lines = [f"  graph: mode={res.mode}  rows={res.n_rows}  groups={res.n_groups_total}"
             f"  dropped_unverified={res.dropped_unverified}"]
    for g in res.groups[:max_groups]:
        dirs = "" if g.directions == {"as_asked"} else f"  dir={'/'.join(sorted(g.directions))}"
        links = "; ".join(
            f"{'/'.join(sorted(link.relations))} {d} FY{min(ys)}–{max(ys)} ({len(ys)} yrs) "
            f"by {','.join(sorted(link.stated_by_dir[d]))}"
            for _, link in sorted(g.links.items()) for d, ys in sorted(link.years_by_dir.items()))
        lines.append(f"    {g.label()}  | {links}{dirs}")
        for e in g.evidence[:1]:
            lines.append(f"        \"{e.quote[:90]}\"  [{e.citation}]")
    if len(res.groups) > max_groups:
        lines.append(f"    … {len(res.groups) - max_groups} more groups")
    lines += [f"    {c}" for c in res.changes]
    for r in res.ranked[:max_groups]:
        lines.append(f"    {r['n_companies']:>3} companies  {r['name']}  ({r['n_wordings']} wordings)")
    lines += [f"  NOTE: {w}" for w in res.warnings]
    return "\n".join(lines)


def main() -> None:
    """Read a question (LLM, cached), run graph retrieval and print the plan and the facts found."""
    from sec10k.retrieval.query import show as show_plan
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--backend", help="LLM backend for reading the question (default from .env)")
    ap.add_argument("--cypher", action="store_true", help="also print the Cypher query that ran")
    a = ap.parse_args()
    plan, _ = understand(a.question, a.backend)
    print(show_plan(plan))
    res = search(plan)
    print(show(res))
    if a.cypher:
        print(res.cypher)


if __name__ == "__main__":
    main()
