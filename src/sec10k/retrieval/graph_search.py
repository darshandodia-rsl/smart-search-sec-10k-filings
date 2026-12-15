"""Graph retrieval: runs the Cypher template a question was routed to and returns its rows.

What it does: each template in `TEMPLATES` is one fixed, read-only Cypher query. The values
from the `Route` (node ids, relation names, years, topic nodes) go in only as query
parameters, never as text written by a model. Before a query runs:
  - **Named entities** become their node plus any node linked to it as a subsidiary or
    product (asking about Amazon also finds facts about Amazon Web Services).
  - **Topics** (e.g. "AI") become a set of Risk/Theme nodes: the nearest names in the entity
    vector index, widened to their clusters, plus names containing every word of the topic
    or of one of its other wordings (`topic_ids`). A topic that is a place ("China") also
    matches risks that CONCERN that place, but only when the same filing states both facts.
Rows come back with fiscal years and evidence quotes; counts are computed here, not left to
the answer model.

Why it is needed: questions such as "which companies name CrowdStrike as a competitor" or
"what China-related risks do Palo Alto Networks' competitors mention" need complete lists
joined across many filings. Vector search finds passages that sound similar; the templates
list the exact facts. The answer step (`answer.py`) combines both.

Run from the project root:  .venv/bin/python -m sec10k.retrieval.graph_search "question" [--backend groq]
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass, field

from sec10k.graph.entity_embed import keyword_hits, nearest
from sec10k.graph.store import shared_graph_store
from sec10k.retrieval.query import Linker, Route, understand

MAX_ROWS = 2000          # safety limit on rows from one query
TOP_RANKED = 15          # values returned by a ranking template
TOPIC_MIN_SCORE = 0.76   # cosine similarity a Risk/Theme name needs to belong to a topic
TOPIC_K = 200            # most Risk/Theme names taken per topic before widening to clusters
TOPIC_MARGIN = 0.10      # names must also be within this of the best match (relative cutoff)
ALT_MAX_RATIO = 3        # an alternative wording matching more than this many times the topic's
ALT_MIN_BASE = 10        #   own names (at least ALT_MIN_BASE) is broader than the topic: dropped
TOPIC_RELATIONS = {"risk": ["FACES_RISK"], "theme": ["FOCUSES_ON"], "any": ["FACES_RISK", "FOCUSES_ON"]}
TOPIC_LABELS = {"risk": {"Risk"}, "theme": {"Theme"}, "any": {"Risk", "Theme"}}

# Reusable WHERE pieces. `r` is a fact edge, `o` the node it points to.
_YEARS = "($yf IS NULL OR {r}.fiscal_year >= $yf) AND ($yt IS NULL OR {r}.fiscal_year <= $yt)"
_TOPIC = ("($topic_ids IS NULL OR {o}.id IN $topic_ids OR EXISTS {{ MATCH ({o})-[k:CONCERNS]->(g) "
          "WHERE g.id IN $place_ids AND k.ticker = {r}.ticker AND k.fiscal_year = {r}.fiscal_year }})")
_RELS = "(size($relations) = 0 OR type({r}) IN $relations)"


def _w(piece: str, **names: str) -> str:
    """Fill one WHERE piece with the variable names used in a template."""
    return piece.format(**names)


TEMPLATES: dict[str, str] = {
    "facts_of": f"""
        MATCH (c:Company)-[r]->(o)
        WHERE c.id IN $ids AND r.verified AND {_w(_RELS, r='r')} AND {_w(_YEARS, r='r')}
          AND {_w(_TOPIC, o='o', r='r')}
        WITH c, type(r) AS rel, o, r ORDER BY r.fiscal_year
        RETURN c.ticker AS filer, rel, o.name AS name, collect(DISTINCT r.fiscal_year) AS years,
               collect(r.evidence[0])[..2] AS quotes
        ORDER BY size(years) DESC, name""",
    "named_by": f"""
        MATCH (x:Company)-[r]->(t)
        WHERE t.id IN $ids AND x.ticker IS NOT NULL AND NOT x.id IN $ids + $exclude_ids AND r.verified
          AND {_w(_RELS, r='r')} AND {_w(_YEARS, r='r')}
          AND NOT EXISTS {{ MATCH (x)-[r2]->(e) WHERE e.id IN $exclude_ids AND r2.verified
                            AND {_w(_RELS, r='r2')} AND {_w(_YEARS, r='r2')} }}
        WITH x, type(r) AS rel, t, r ORDER BY r.fiscal_year
        RETURN x.ticker AS company, x.name AS company_name, rel, t.name AS target,
               collect(DISTINCT r.fiscal_year) AS years, collect(r.evidence[0])[0] AS quote
        ORDER BY size(years) DESC, company""",
    "named_by_both": f"""
        MATCH (x:Company)-[r1]->(t1), (x)-[r2]->(t2)
        WHERE t1.id IN $ids AND t2.id IN $ids AND x.ticker IS NOT NULL AND NOT x.id IN $ids
          AND type(r1) IN $relations AND type(r2) IN $second AND r1.verified AND r2.verified
          AND {_w(_YEARS, r='r1')} AND {_w(_YEARS, r='r2')}
        RETURN x.ticker AS company, x.name AS company_name,
               collect(DISTINCT type(r1) + ' ' + t1.name) AS first, collect(DISTINCT r1.fiscal_year) AS first_years,
               collect(DISTINCT type(r2) + ' ' + t2.name) AS second, collect(DISTINCT r2.fiscal_year) AS second_years
        ORDER BY company""",
    "then_later": """
        MATCH (x:Company)-[r1]->(t)<-[r2]-(x)
        WHERE x.ticker IS NOT NULL AND x <> t AND (size($ids) = 0 OR t.id IN $ids)
          AND type(r1) IN $relations AND type(r2) IN $second AND r1.verified AND r2.verified
        WITH x, t, collect(DISTINCT r1.fiscal_year) AS first_years, collect(DISTINCT r2.fiscal_year) AS later_years,
             collect(r2.evidence[0])[0] AS quote
        WHERE reduce(m = 9999, y IN first_years | CASE WHEN y < m THEN y ELSE m END)
            < reduce(m = 9999, y IN later_years | CASE WHEN y < m THEN y ELSE m END)
        RETURN x.ticker AS company, t.name AS target, first_years, later_years, quote
        ORDER BY company""",
    "topic_companies": f"""
        MATCH (c:Company)-[r]->(o)
        WHERE c.ticker IS NOT NULL AND type(r) IN $topic_rels AND r.verified
          AND {_w(_YEARS, r='r')} AND {_w(_TOPIC, o='o', r='r')}
        WITH c, o, r ORDER BY r.fiscal_year
        RETURN c.ticker AS company, collect(DISTINCT o.name)[..3] AS names,
               collect(DISTINCT r.fiscal_year) AS years, collect(r.evidence[0])[0] AS quote
        ORDER BY size(years) DESC, company""",
    "topic_trend": f"""
        MATCH (c:Company)-[r]->(o)
        WHERE c.ticker IS NOT NULL AND type(r) IN $topic_rels AND r.verified
          AND {_w(_YEARS, r='r')} AND {_w(_TOPIC, o='o', r='r')}
        WITH r.fiscal_year AS year, c.ticker AS ticker ORDER BY ticker
        RETURN year, collect(DISTINCT ticker) AS companies ORDER BY year""",
    "neighbor_topic": f"""
        MATCH (c:Company)-[r0]-(x:Company)
        WHERE c.id IN $ids AND x.ticker IS NOT NULL AND NOT x.id IN $ids AND r0.verified AND {_w(_RELS, r='r0')}
        WITH x, CASE WHEN startNode(r0) = x THEN 'names ' + $name ELSE 'named by ' + $name END AS link
        WITH x, collect(DISTINCT link) AS links
        MATCH (x)-[r:FACES_RISK]->(o)
        WHERE r.verified AND {_w(_YEARS, r='r')} AND {_w(_TOPIC, o='o', r='r')}
        WITH x, links, o, r ORDER BY r.fiscal_year
        RETURN x.ticker AS company, links, o.name AS risk, collect(DISTINCT r.fiscal_year) AS years,
               collect(r.evidence[0])[0] AS quote
        ORDER BY company, risk""",
    "top_shared_risks": f"""
        MATCH (c:Company)-[r:FACES_RISK]->(:Risk)-[:IN_CLUSTER]->(k:RiskCluster)
        WHERE c.ticker IS NOT NULL AND r.verified AND {_w(_YEARS, r='r')}
        WITH k, count(DISTINCT c) AS companies
        RETURN k.name AS risk_group, companies ORDER BY companies DESC LIMIT {TOP_RANKED}""",
    "top_named": f"""
        MATCH (x:Company)-[r]->(t)
        WHERE x.ticker IS NOT NULL AND r.verified AND type(r) IN $relations AND {_w(_YEARS, r='r')}
        OPTIONAL MATCH (t)-[:SUBSIDIARY_OF|PRODUCT_OF]->(p)
        WITH x, t, coalesce(p, t) AS family WHERE x <> family
        WITH family, count(DISTINCT x) AS companies, collect(DISTINCT t.name)[..5] AS counted_names
        RETURN family.name AS name, companies, counted_names ORDER BY companies DESC LIMIT {TOP_RANKED}""",
}


@dataclass
class GraphResult:
    """The rows of one template query and what to say about them.

    `rows`: result rows (at most MAX_ROWS). `companies`: tickers of the corpus companies the
    rows are about, in row order, used to filter passage search. `notes`: how names and
    topics were matched, and anything left out.
    """
    template: str
    rows: list[dict] = field(default_factory=list)
    companies: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def summary(self) -> str:
        """One line with the row and company counts, so the answer model never counts itself."""
        line = f"{len(self.rows)} rows"
        if self.companies:
            line += f", {len(self.companies)} distinct companies"
        return line + (" (row limit reached)" if len(self.rows) >= MAX_ROWS else "")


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
        ids += [row["id"] for row in rows]
    return ids


def topic_ids(store, text: str, labels: set[str],
              alternatives: list[str] | tuple = ()) -> tuple[list[str], str]:
    """Risk/Theme nodes that belong to a topic, and a one-line note of how many were found.

    Three sources of names are combined:
      1. **By meaning:** the nearest names of the given types. A name must score at least
         TOPIC_MIN_SCORE *and* be within TOPIC_MARGIN of the best match. The relative cutoff
         matters when the topic matches a name almost exactly ("generative AI" 0.999): then
         broader names that still clear the fixed cutoff ("AI" 0.765, "generative design"
         0.835) are left out. When the best match is only moderate (a long risk phrase), the
         fixed cutoff decides. These names are widened to every member of their clusters
         (clusters group differently worded versions of one risk).
      2. **By keyword:** names containing every word of the topic. Not widened: a name that
         merely contains "AI" ("AI regulation and privacy laws") can sit in a cluster of
         risks that have nothing to do with AI.
      3. **Alternatives:** other wordings of the same topic from the route ("artificial
         intelligence" for "AI"), searched by keyword only. Matching them by meaning and
         widening to clusters would add loosely related risks.

    An alternative that matches far more names than the topic itself (more than ALT_MAX_RATIO
    times) is a broader term, not another wording, and is dropped: "AI" for "generative AI"
    would count every AI theme as generative AI.
    """
    type_names = "/".join(sorted(labels))

    # 1. By meaning, with a fixed and a relative cutoff.
    hits = [hit for lab in sorted(labels) for hit in nearest(text, TOPIC_K, lab)]
    best = max((hit["score"] for hit in hits), default=0.0)
    cutoff = max(TOPIC_MIN_SCORE, best - TOPIC_MARGIN)
    by_vector = {hit["id"] for hit in hits if hit["score"] >= cutoff}

    # 2. By keyword.
    by_keyword = {hit["id"] for lab in sorted(labels) for hit in keyword_hits(text, lab)}

    # 3. Alternatives by keyword, dropping the ones that are broader than the topic.
    base = max(len(by_vector | by_keyword), ALT_MIN_BASE)
    kept, dropped = [], []
    for alt in alternatives:
        alt_hits = {hit["id"] for lab in sorted(labels) for hit in keyword_hits(alt, lab)}
        if len(alt_hits) > ALT_MAX_RATIO * base:
            dropped.append(f"{alt!r} ({len(alt_hits)} names)")
        else:
            kept.append(alt)
            by_keyword |= alt_hits

    if not (by_vector or by_keyword):
        return [], f"topic '{text}': no {type_names} name is close enough"

    # Widen the by-meaning names to their whole clusters.
    widened = set(by_vector)
    if by_vector:
        # One row per id: LlamaIndex's query helper drops long lists from results.
        rows = store.structured_query("""
            MATCH (n:__Node__) WHERE n.id IN $ids
            OPTIONAL MATCH (n)-[:IN_CLUSTER]->(:__Node__)<-[:IN_CLUSTER]-(m)
            WITH collect(DISTINCT n.id) + collect(DISTINCT m.id) AS all
            UNWIND all AS id RETURN DISTINCT id""", param_map={"ids": sorted(by_vector)})
        widened |= {row["id"] for row in rows}

    ids = sorted(widened | by_keyword)
    also = f" (also by keyword as {', '.join(repr(a) for a in kept)})" if kept else ""
    if dropped:
        also += (f"; broader alternatives dropped: {', '.join(dropped)}, more than "
                 f"{ALT_MAX_RATIO}x the topic's own {base}")
    note = (f"topic '{text}'{also}: {len(by_vector)} {type_names} names by meaning "
            f"(>= {cutoff:.2f}, {len(widened)} with their clusters), "
            f"{len(by_keyword)} by keyword, {len(ids)} together")
    return ids, note


def _params(route: Route, store, notes: list[str]) -> dict:
    """The query parameters of a route: expanded node ids, relations, years and topic nodes."""
    r = route.reading
    ids = sorted({i for e in route.entities if e.linked for i in anchor_ids(store, e.id, e.label)})
    exclude_ids = sorted({i for e in route.exclude if e.linked for i in anchor_ids(store, e.id, e.label)})
    params = {"ids": ids, "exclude_ids": exclude_ids, "relations": r.relations, "second": r.second_relations,
              "yf": r.year_from, "yt": r.year_to, "topic_ids": None, "place_ids": [],
              "topic_rels": TOPIC_RELATIONS[r.topic_kind],
              "name": next((e.name for e in route.entities if e.linked), "")}
    if r.topic:
        params["topic_ids"], linker = [], Linker()
        for part in topic_parts(r.topic):
            nodes, note = topic_ids(store, part, TOPIC_LABELS[r.topic_kind], r.alternatives)
            params["topic_ids"] = sorted(set(params["topic_ids"]) | set(nodes))
            notes.append(note)
            place = linker.link(part, "Geography")
            if place.linked and place.label == "Geography":
                params["place_ids"].append(place.id)
                notes.append(f"topic '{part}' is a place: risks concerning it in the same filing also count")
    return params


def topic_parts(topic: str) -> list[str]:
    """Split a topic listing several things ("Ukraine, Belarus and Russia") into its parts.

    Each part is matched on its own: a keyword match needs every word of its text, so the
    whole list would match nothing, and each place links to its own Geography node.
    """
    parts = re.split(r",|;|\band\b|\bor\b", topic)
    return [p.strip() for p in parts if p.strip()] or [topic]


# --------------------------------------------------------------------------------------
# Running a template
# --------------------------------------------------------------------------------------
def _trend_rows(rows: list[dict]) -> list[dict]:
    """Turn (year, companies) rows into per-year counts with the companies that started and stopped."""
    out, before = [], set()
    for row in rows:
        now = set(row["companies"])
        out.append({"year": row["year"], "companies": len(now),
                    "new": sorted(now - before), "dropped": sorted(before - now),
                    "all": row["companies"]})
        before = now
    return out


def search(route: Route) -> GraphResult:
    """Run the route's template and return its rows; "text" and "cypher" routes return none.

    A template that needs a named entity but has none linked returns no rows and a note, so
    the answer step falls back to text-to-Cypher and passages.
    """
    result = GraphResult(route.qtype)
    if route.qtype not in TEMPLATES:
        return result
    store = shared_graph_store()
    params = _params(route, store, result.notes)
    needs_ids = route.qtype in ("facts_of", "named_by", "named_by_both", "neighbor_topic")
    if needs_ids and not params["ids"]:
        result.notes.append("no name in the question was linked to a graph node; template skipped")
        return result
    query = TEMPLATES[route.qtype]
    query += "" if "LIMIT" in query else f"\nLIMIT {MAX_ROWS}"
    rows = store.structured_query(query, param_map=params)
    result.rows = _trend_rows(rows) if route.qtype == "topic_trend" else rows
    result.companies = list(dict.fromkeys(
        t for row in rows for t in [row.get("company") or row.get("filer")] if t))
    return result


def main() -> None:
    """Route a question, run its template and print the rows."""
    from sec10k.retrieval.query import show

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("question")
    ap.add_argument("--backend")
    a = ap.parse_args()
    route = understand(a.question, a.backend)
    result = search(route)
    print(show(route))
    print(f"\n{result.summary}")
    for note in result.notes:
        print(f"  note: {note}")
    for row in result.rows[:40]:
        print(f"  {row}"[:240])


if __name__ == "__main__":
    main()
