"""Vector search over the chunks, optionally limited to some companies, years and sections.

What it does: embeds a text (usually a question) with the local bge model, finds the most
similar chunks, groups year-over-year copies of the same passage, and returns them as `Hit`
records that carry a citation (company, fiscal year, section, heading).

Why it is needed: this is the text half of retrieval. The plain-RAG baseline uses it with no
filters; graph retrieval (Phase 6) uses it with filters taken from the query plan or from a
graph result, e.g. "only Palo Alto Networks' competitors, FY2024, Risk Factors". Without
filters, a question about one company returns passages from others that merely sound alike.

Two ways to search:
  - **No filters:** ask Neo4j's approximate vector index (`chunk_embedding`) for the nearest
    chunks across the whole corpus. Fast, and fine when every chunk is allowed.
  - **With filters:** walk the structural graph to the allowed chunks
    (Company{ticker} -> Filing{fiscal_year} -> Section{section} -> Chunk) and score each one
    exactly against the question. The approximate index cannot be told "only these chunks",
    and searching first and filtering afterwards loses almost everything when the filter is
    narrow (one company is ~1% of the corpus). Exact scoring of up to tens of thousands of
    chunks takes about a second. If a filter still allows more than `EXACT_LIMIT` chunks,
    the index is used with a larger over-fetch and the filter is applied afterwards, which
    works well precisely because such a filter is loose.

Year-over-year grouping: 10-Ks repeat most of their text every year, so a plain top-k search
often returns the same paragraph from five different years and nothing else. Hits from the
same company whose vectors are nearly identical (cosine >= `DUP_THRESHOLD`) are treated as
one passage: the best-scoring one is kept, and the years of the others are listed with it as
"near-identical text also in". Hits from different companies are never grouped, because the
same wording at two companies is two separate facts.

Run from the project root:
    .venv/bin/python -m sec10k.retrieval.vector_search "question" [-k 10] [--tickers MSFT ...]
        [--from 2020] [--to 2024] [--sections item_1A ...] [--per-company 2]
"""

import argparse
from dataclasses import dataclass, field

from sec10k.embeddings import get_embed_model
from sec10k.graph.store import shared_graph_store
from sec10k.ingest.embed import INDEX_NAME
from sec10k.ingest.loader import SECTION_TITLES

# Two hits from one company with vectors at least this similar count as the same passage.
DUP_THRESHOLD = 0.95
# How many candidates to fetch per result wanted, so enough remain after grouping.
OVERFETCH = 5
# Filters allowing more chunks than this use the approximate index + filtering afterwards.
EXACT_LIMIT = 60_000
# Extra over-fetch for that case, since many index results are then filtered out.
LOOSE_FILTER_OVERFETCH = 4


@dataclass
class Hit:
    """One retrieved passage plus where it comes from.

    `score` is the cosine similarity to the question (higher = closer). `fiscal_year` is the
    year of the text shown. `also_years` lists the other fiscal years in which the same
    company had a near-identical passage; it is empty when the passage appeared only once
    among the candidates.
    """
    chunk_id: str
    score: float
    company: str
    ticker: str
    fiscal_year: int
    section: str
    heading: str | None
    text: str
    also_years: list[int] = field(default_factory=list)

    def citation(self) -> str:
        """A short source label naming the year of the text shown, e.g.
        "MSFT FY2023, Item 1 Business (near-identical text also in FY2016–2022, 2024)".

        Only the shown year is claimed as the source; the other years are marked as similar
        text, since their wording may differ in details.
        """
        label = f"{self.ticker} FY{self.fiscal_year}, {SECTION_TITLES[self.section]}"
        if self.also_years:
            label += f" (near-identical text also in FY{year_ranges(self.also_years)})"
        return label


def year_ranges(years: list[int]) -> str:
    """Write years compactly as ranges: [2016, 2017, 2018, 2020] -> "2016–2018, 2020"."""
    ys = sorted(set(years))
    runs = [[ys[0], ys[0]]]
    for y in ys[1:]:
        if y == runs[-1][1] + 1:
            runs[-1][1] = y
        else:
            runs.append([y, y])
    return ", ".join(str(a) if a == b else f"{a}–{b}" for a, b in runs)


@dataclass
class Filters:
    """Which chunks a search may return. Every field left as None means "no limit".

    `tickers`: filing companies; `year_from` / `year_to`: fiscal-year range (inclusive);
    `sections`: 10-K items, e.g. ["item_1A"].
    """
    tickers: list[str] | None = None
    year_from: int | None = None
    year_to: int | None = None
    sections: list[str] | None = None

    def any(self) -> bool:
        """True if at least one filter is set."""
        return bool(self.tickers or self.year_from or self.year_to or self.sections)

    def where(self) -> str:
        """The Cypher WHERE condition for these filters, on the path co -> f -> s -> c."""
        conds = ["co.ticker IN $tickers" if self.tickers else None,
                 "f.fiscal_year >= $year_from" if self.year_from else None,
                 "f.fiscal_year <= $year_to" if self.year_to else None,
                 "s.section IN $sections" if self.sections else None]
        return " AND ".join(c for c in conds if c) or "true"

    def params(self) -> dict:
        """The query parameters used by `where()`."""
        return {"tickers": self.tickers, "year_from": self.year_from,
                "year_to": self.year_to, "sections": self.sections}


PATH = "(co:Company)-[:FILED]->(f:Filing)-[:HAS_SECTION]->(s:Section)-[:HAS_CHUNK]->(c:Chunk)"
RETURN_HIT = """RETURN c.id AS id, score, co.name AS company, c.ticker AS ticker,
       c.fiscal_year AS fy, c.section AS section, c.heading AS heading, c.text AS text"""


def _candidates(store, vec: list[float], n: int, flt: Filters) -> list[dict]:
    """The `n` best chunks for the question vector that pass the filters, best first.

    Neo4j reports cosine rescaled to 0..1 as (1 + cos) / 2; `2 * x - 1` turns it back into
    plain cosine, so scores and DUP_THRESHOLD use the usual -1..1 scale.
    """
    p = {**flt.params(), "vec": vec}
    if flt.any():
        allowed = store.structured_query(f"""
            MATCH (co:Company)-[:FILED]->(f:Filing)-[:HAS_SECTION]->(s:Section)
            WHERE {flt.where()} RETURN sum(s.n_chunks) AS n""", param_map=p)[0]["n"] or 0
        if allowed == 0:
            return []
        if allowed <= EXACT_LIMIT:
            return store.structured_query(f"""
                MATCH {PATH} WHERE {flt.where()}
                WITH c, co, 2 * vector.similarity.cosine(c.embedding, $vec) - 1 AS score
                ORDER BY score DESC LIMIT $n
                {RETURN_HIT}""", param_map={**p, "n": n})
        n_index = n * LOOSE_FILTER_OVERFETCH
    else:
        n_index = n
    return store.structured_query(f"""
        CALL db.index.vector.queryNodes('{INDEX_NAME}', $n_index, $vec) YIELD node AS c, score AS raw
        MATCH {PATH} WHERE {flt.where()}
        WITH c, co, 2 * raw - 1 AS score
        ORDER BY score DESC LIMIT $n
        {RETURN_HIT}""", param_map={**p, "n_index": n_index, "n": n})


def search(text: str, k: int = 10, tickers: list[str] | None = None,
           year_from: int | None = None, year_to: int | None = None,
           sections: list[str] | None = None, per_company: int | None = None) -> list[Hit]:
    """Return up to `k` distinct passages most similar to `text`, best first.

    Filters (all optional): `tickers` (filing companies), `year_from` / `year_to` (fiscal
    years, inclusive), `sections` (10-K items). `per_company` caps how many passages one
    company may contribute, so a cross-company question shows several companies instead of
    one wordy filer. Year-over-year copies are grouped (see the module doc).
    """
    store = shared_graph_store()
    vec = get_embed_model().get_query_embedding(text)
    flt = Filters(tickers, year_from, year_to, sections)
    # A per-company cap discards many candidates (often near-copies from one or two filers),
    # so fetch more of them; exact scoring costs the same either way.
    n = k * OVERFETCH * (4 if per_company else 1)
    rows = _candidates(store, vec, n, flt)
    if not rows:
        return []

    # Similarity of every pair of candidates from the same company, computed inside Neo4j.
    # (The vectors themselves are not fetched: LlamaIndex's query helper drops long lists
    # from results, and comparing them in the database avoids moving them at all.)
    pairs = store.structured_query("""
        UNWIND $ids AS a
        MATCH (x:__Node__ {id: a})
        UNWIND $ids AS b
        MATCH (y:__Node__ {id: b})
        WHERE a < b AND x.ticker = y.ticker
        RETURN a, b, 2 * vector.similarity.cosine(x.embedding, y.embedding) - 1 AS sim
    """, param_map={"ids": [r["id"] for r in rows]})
    similar = {(p["a"], p["b"]) for p in pairs if p["sim"] >= DUP_THRESHOLD}
    similar |= {(b, a) for a, b in similar}

    kept: list[Hit] = []
    per: dict[str, int] = {}
    for r in rows:  # best score first, so the first of each group is the one kept
        dup = next((h for h in kept if (h.chunk_id, r["id"]) in similar), None)
        if dup:
            if r["fy"] != dup.fiscal_year and r["fy"] not in dup.also_years:
                dup.also_years.append(r["fy"])
            continue
        if per_company and per.get(r["ticker"], 0) >= per_company:
            continue
        per[r["ticker"]] = per.get(r["ticker"], 0) + 1
        kept.append(Hit(r["id"], r["score"], r["company"], r["ticker"], r["fy"],
                        r["section"], r["heading"], r["text"]))
    return kept[:k]


def main() -> None:
    """Print the hits for one question from the command line, to inspect retrieval by eye."""
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("-k", type=int, default=10, help="number of distinct passages")
    ap.add_argument("--tickers", nargs="+", help="only these filing companies")
    ap.add_argument("--from", dest="year_from", type=int, help="first fiscal year")
    ap.add_argument("--to", dest="year_to", type=int, help="last fiscal year")
    ap.add_argument("--sections", nargs="+", help="only these items, e.g. item_1A")
    ap.add_argument("--per-company", type=int, help="at most this many passages per company")
    a = ap.parse_args()
    hits = search(a.question, a.k, a.tickers, a.year_from, a.year_to, a.sections, a.per_company)
    for i, h in enumerate(hits, 1):
        print(f"\n[{i}] {h.score:.3f}  {h.citation()}  | {h.heading or '-'}")
        print("    " + h.text[:300].replace("\n", " ") + ("..." if len(h.text) > 300 else ""))


if __name__ == "__main__":
    main()
