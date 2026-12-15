"""Collects the real data behind the visual guide: one chunk followed from raw HTML to answer.

What it does: takes one passage of one filing (Palo Alto Networks, FY2024, the "intense
competition" risk factor) and records what every pipeline stage made of it, using the
pipeline's own code and stored results:
  1. the raw EDGAR .htm around the passage (with the bold styling the heading finder reads)
  2. the extracted JSON file (metadata and the section text as extracted)
  3. cleaning (loader) and heading detection (headings cache)
  4. chunking: the chunk and its neighbours, with the token sizes behind each boundary
  5. embedding: the text sent to bge, its tokens, the stored vector, the nearest chunks
  6. the structural graph path Company -> Filing -> Section -> Chunk
  7. extraction tiers: tier 2 (corpus-company aliases, cue phrases), tier 3 (GLiNER), the
     route decision, change detection against FY2023, and tier 4 (the LLM answer + validation)
  8. what the graph writer stored, and how entity resolution named each entity
  9. retrieval: four real questions (SCENARIOS) through the hybrid answerer, each routed to
     a different Cypher template: one company's own facts by year, a company widened to its
     subsidiaries and products, a topic matched by meaning + clusters + keyword, and a
     ranking across companies. Each records which branches it actually used; the first
     also shows the vector ranking around our chunk
 10. graph views: four Cypher queries (structure, our chunk's facts, two-hop neighbourhood,
     the retrieval pattern) with the nodes and relationships they return, for drawing
Everything goes into learnings/visual-guide/trace.js (one JSON object), which the guide page
(learnings/visual-guide/index.html) loads. `learnings/` sits next to the project folder,
outside the git repo: the guide is study material, not part of the codebase.

Why it is needed: the guide must show real data, not mock-ups, and must be rebuildable
when the pipeline changes. This module is read-only for the corpus, the caches and Neo4j;
the only cost is the retrieval step, which makes a few cached Groq calls per scenario (the
route and the answer), so a re-run with unchanged questions and graph costs nothing.

Run from the project root (Neo4j must be running):
    .venv/bin/python -m sec10k.analysis.visual_guide
"""

from __future__ import annotations

import csv
import dataclasses
import difflib
import json
import re
import sqlite3
from pathlib import Path

import lxml.html

from sec10k.config import (CLUSTERS, CORPUS, ENTITIES_CLEAN_DIR, ENTITIES_DIR, ENTITY_MAP, JOBS_DB,
                           LLM_CACHE_DIR, RAW_10K, RESOLUTION_DIR, ROOT, load_companies, load_manifest)

# The example followed through the guide.
TICKER = "PANW"
FISCAL_YEAR = 2024
SECTION = "item_1A"
CHUNK_ID = "0001327567-24-000029:item_1A:0021"

# The questions whose retrieval the guide shows, one tab each. The first one's answer cites
# our chunk; the others are picked so that each goes to a different template and, together,
# they show name widening, topic matching and ranking. Q31 and Q7 keep their benchmark.md
# wording, so the guide's answers can be compared with the graded ones there.
SCENARIOS = [
    {"id": "competitors_over_time", "title": "Competitors over time",
     "question": ("Which companies did Palo Alto Networks name as competitors in fiscal 2024, "
                  "and which of them were new compared to 2020?"),
     "shows": "facts_of template: one company's own COMPETES_WITH facts with their fiscal years",
     "ranking_view": True},
    {"id": "company_and_its_parts", "title": "A company and its parts",
     "question": "Which companies name Amazon or Amazon Web Services as a competitor?",
     "shows": "named_by template: a named company widened to its subsidiaries and products"},
    {"id": "topic", "title": "A topic across companies",
     "question": "Which companies describe AI as a risk in fiscal 2024?",
     "shows": ("topic_companies template: a topic matched to Risk/Theme names by meaning, "
               "widened to their clusters, plus a keyword match")},
    {"id": "ranked", "title": "Ranked across companies",
     "question": "Which risks are shared by the most companies?",
     "shows": "top_shared_risks template: filing companies counted per risk cluster"},
]

# Written as a script (window.TRACE = {...}) so the page also works when opened straight from disk:
# browsers do not let a file:// page fetch a separate JSON file.
OUT = ROOT.parent / "learnings" / "visual-guide" / "trace.js"
NEIGHBOURS = 2          # chunks shown on each side of ours in the chunking view
RANK_DEPTH = 25         # raw vector candidates shown in the ranking view


def _jsonable(x):
    """Turn dataclasses, sets and other non-JSON values into plain JSON values, recursively."""
    if dataclasses.is_dataclass(x):
        return {f.name: _jsonable(getattr(x, f.name)) for f in dataclasses.fields(x)}
    if isinstance(x, dict):
        return {str(k): _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        items = sorted(x) if isinstance(x, set) else x
        if len(items) > 64 and all(isinstance(v, float) for v in items):
            return f"<vector of {len(items)} floats>"   # query vectors in Cypher params
        return [_jsonable(v) for v in items]
    if isinstance(x, (str, int, float, bool)) or x is None:
        return x
    return str(x)


def _q(cypher: str, **params) -> list[dict]:
    """Run one read-only Cypher query on the shared Neo4j connection and return its rows."""
    from sec10k.graph.store import shared_graph_store
    return shared_graph_store().structured_query(cypher, param_map=params)


# --------------------------------------------------------------------------------------
# 1-2. Raw HTML and extracted JSON
# --------------------------------------------------------------------------------------
def raw_html(row, heading: str) -> dict:
    """The raw .htm blocks from the passage's heading to the end of its bullet list.

    Finds the innermost block whose text starts with the heading, then takes it and the
    following sibling blocks until the last sentence of our chunk. The HTML is kept as it is
    in the filing (inline styles included), since those styles are what `headings.py` reads.
    """
    from sec10k.ingest.headings import norm
    path = RAW_10K / f"{Path(row.json_path).stem}.htm"
    raw = path.read_text(errors="replace")
    doc = lxml.html.fromstring(raw.encode())
    target = norm(heading)[:60]
    start = None
    for el in doc.iter("div", "p", "span"):
        if norm(el.text_content()).startswith(target):
            start = el                              # keep going: the innermost match wins
    if start is None:
        return {"file": str(path.relative_to(ROOT)), "found": False}
    block = start
    while block.tag == "span" and block.getparent() is not None:
        block = block.getparent()                   # climb to the enclosing block
    blocks = [block]
    for sib in block.itersiblings():
        blocks.append(sib)
        if "hybrid cloud" in sib.text_content() or len(blocks) > 10:
            break
    html = [lxml.html.tostring(b, encoding="unicode") for b in blocks]
    offset = raw.find(target[:40]) if target[:40] in raw else None
    return {"file": str(path.relative_to(ROOT)), "found": True, "file_bytes": len(raw.encode()),
            "blocks": [{"tag": b.tag, "html": h[:2500], "text": b.text_content().strip()}
                       for b, h in zip(blocks, html)],
            "offset_hint": offset}


def extracted_json(row, heading: str, body_line: str) -> dict:
    """Metadata of the extracted filing JSON and the raw section text around our passage.

    The heading also appears earlier in the "Summary of Risk Factors" list, so the passage is
    found by its first body line, and the excerpt starts at the heading just before it.
    """
    data = json.loads((CORPUS / row.json_path).read_text())
    meta = {k: v for k, v in data.items() if not k.startswith("item_")}
    sections = {k: len(v or "") for k, v in data.items() if k.startswith("item_")}
    text = data[SECTION]
    b = text.find(body_line[:80])
    i = text.rfind(heading[:60], 0, b) if b >= 0 else -1
    return {"file": str((CORPUS / row.json_path).relative_to(ROOT)), "metadata": meta,
            "section_chars": sections,
            "excerpt": text[max(0, i - 600): i + 1400] if i >= 0 else None,
            "excerpt_start": max(0, i - 600) if i >= 0 else None}


# --------------------------------------------------------------------------------------
# 3-4. Cleaning, headings, chunking
# --------------------------------------------------------------------------------------
def cleaning_and_chunking(row) -> tuple[dict, dict, object]:
    """Clean the section with the loader, look up headings, chunk it, and describe our chunk's place.

    Returns (cleaning info, chunking info, our Chunk object).
    """
    from sec10k.ingest.chunker import MAX_TOKENS, chunk_section, count_tokens
    from sec10k.ingest.headings import load_headings, lookup
    from sec10k.ingest.loader import Section, clean_section

    data = json.loads((CORPUS / row.json_path).read_text())
    cleaned, stats = clean_section(SECTION, data[SECTION], row["name"])
    sec = Section(cik=row.cik, ticker=row.ticker, company=row["name"], fiscal_year=int(row.fiscal_year),
                  period_of_report=row.period_of_report, filing_date=row.filing_date,
                  accession=row.accession_number, section=SECTION, text=cleaned)
    headings = load_headings(row.json_path)
    chunks = chunk_section(sec, headings)
    ours = next(c for c in chunks if c.chunk_id == CHUNK_ID)
    lo, hi = max(0, ours.seq - NEIGHBOURS), min(len(chunks), ours.seq + NEIGHBOURS + 1)

    def lines_of(c) -> list[dict]:
        """Each paragraph line of a chunk with its token size and heading kind."""
        lines = c.text.split("\n")
        return [{"text": ln, "tokens": n, "kind": b and b["kind"], "styles": b and b["styles"]}
                for ln, n, b in zip(lines, count_tokens(lines), [lookup(headings, ln) for ln in lines])]

    sizes = [c.n_tokens for c in chunks]
    chunking = {
        "max_tokens": MAX_TOKENS, "n_chunks_in_section": len(chunks),
        "section_tokens": {"min": min(sizes), "max": max(sizes), "mean": round(sum(sizes) / len(sizes))},
        "neighbours": [{"chunk_id": c.chunk_id, "seq": c.seq, "heading": c.heading, "n_tokens": c.n_tokens,
                        "content_hash": c.content_hash, "is_ours": c.chunk_id == CHUNK_ID,
                        "lines": lines_of(c)} for c in chunks[lo:hi]],
        "heading_blocks_in_filing": len(headings),
    }
    clean_lines = cleaned.split("\n")
    first = ours.text.split("\n")[0]
    j = clean_lines.index(first) if first in clean_lines else None
    cleaning = {"stats": stats, "n_lines_after": len(clean_lines),
                "our_first_line_index": j}
    return cleaning, chunking, ours


# --------------------------------------------------------------------------------------
# 5-6. Embedding and the structural graph
# --------------------------------------------------------------------------------------
def embedding(chunk) -> dict:
    """The embedding input, its tokens, the stored vector and the chunk's nearest neighbours."""
    from sec10k.config import EMBED_DIM, EMBED_MODEL
    from sec10k.embeddings import get_embed_model
    from sec10k.ingest.chunker import _tok
    from sec10k.ingest.embed import INDEX_NAME

    text = chunk.embed_text()
    ids = _tok(text, add_special_tokens=True)["input_ids"]
    vec = get_embed_model().get_text_embedding(text)
    row = _q("""MATCH (c:Chunk {id: $id})
                RETURN c.embedding[0..12] AS head, size(c.embedding) AS dim, c.embedding_model AS model,
                       vector.similarity.cosine(c.embedding, $vec) AS same""", id=CHUNK_ID, vec=vec)[0]
    near = _q(f"""MATCH (c:Chunk {{id: $id}})
                  CALL db.index.vector.queryNodes('{INDEX_NAME}', 12, c.embedding) YIELD node, score
                  RETURN node.id AS id, node.ticker AS ticker, node.fiscal_year AS fy,
                         node.section AS section, node.heading AS heading, 2 * score - 1 AS cosine""",
              id=CHUNK_ID)
    return {"model": EMBED_MODEL, "dim": EMBED_DIM, "embed_text": text, "n_tokens": len(ids),
            "tokens": _tok.convert_ids_to_tokens(ids),
            "vector_head_recomputed": [round(v, 5) for v in vec[:12]],
            "vector_head_stored": [round(v, 5) for v in row["head"]],
            "stored_dim": row["dim"], "stored_model": row["model"],
            "cosine_recomputed_vs_stored": round(2 * row["same"] - 1, 6),
            "nearest": near}


def structure() -> dict:
    """The structural path from the company to our chunk, with each node's stored properties."""
    row = _q("""MATCH (co:Company)-[:FILED]->(f:Filing)-[:HAS_SECTION]->(s:Section)-[:HAS_CHUNK]->(c:Chunk {id: $id})
                RETURN properties(co) AS company, properties(f) AS filing, properties(s) AS section,
                       properties(c) AS chunk""", id=CHUNK_ID)[0]
    for k in ("company", "chunk"):
        if "embedding" in row[k]:
            row[k]["embedding"] = f"<vector of {len(row[k]['embedding'])} floats>"
    counts = _q("""MATCH (co:Company {ticker: $t})-[:FILED]->(f:Filing)
                   OPTIONAL MATCH (f)-[:HAS_SECTION]->(s)-[:HAS_CHUNK]->(c)
                   RETURN count(DISTINCT f) AS filings, count(DISTINCT s) AS sections, count(c) AS chunks""",
                t=TICKER)[0]
    return {**row, "company_totals": counts}


# --------------------------------------------------------------------------------------
# 7. Extraction tiers
# --------------------------------------------------------------------------------------
def tiers(chunk, row) -> dict:
    """What tier 2 and tier 3 found, why the chunk went to the LLM, and what the LLM answered."""
    from sec10k.extract.companies import CompanyMatcher
    from sec10k.extract.entity_cleaning import load_entities
    from sec10k.extract.llm_extract import SYSTEM_B, filer_name, is_route_b, prompt_b
    from sec10k.extract.patterns import find_cues

    matcher = CompanyMatcher()
    mentions = matcher.find(chunk.text, TICKER)
    cues = find_cues(chunk.text)
    raw_t3 = json.loads((ENTITIES_DIR / f"{row.accession_number}.json").read_text())
    raw_ents = next(c for c in raw_t3["chunks"] if c["chunk_id"] == CHUNK_ID)["entities"]
    clean_t3 = json.loads((ENTITIES_CLEAN_DIR / f"{row.accession_number}.json").read_text())
    clean = next(c for c in clean_t3["chunks"] if c["chunk_id"] == CHUNK_ID)
    ents = load_entities(row.accession_number).get(CHUNK_ID, [])

    db = sqlite3.connect(JOBS_DB)
    db.row_factory = sqlite3.Row
    items = [dict(r) for r in db.execute("""
        SELECT i.item_id, i.kind, i.route, i.title, i.source, i.tokens, i.status, i.backend,
               r.backend AS result_backend, r.model, r.prompt_version, r.payload, r.created_at,
               s.fiscal_year AS source_year, s.chunk_id AS source_chunk
        FROM items i
        LEFT JOIN results r ON r.item_id = coalesce(i.source, i.item_id)
        LEFT JOIN items s ON s.item_id = i.source
        WHERE i.chunk_id = ?""", (CHUNK_ID,))]
    for it in items:
        it["payload"] = json.loads(it["payload"]) if it["payload"] else None
    facts = next((it["payload"]["facts"] for it in items if it["route"] == "B" and it["payload"]), [])

    # Find the cached batch answer holding our passage: the one whose facts carry exactly our evidence quotes.
    want = {f["evidence"] for f in facts}
    batch = None
    for p in sorted(LLM_CACHE_DIR.glob("*.json")):
        t = p.read_text()
        if "such as Wiz" not in t:
            continue
        resp = json.loads(t)["response"]
        try:
            ans = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", resp["text"].strip()))
        except json.JSONDecodeError:
            continue
        for k, v in ans.items():
            if isinstance(v, list) and {f[3] for f in v if isinstance(f, list) and len(f) == 4} == want:
                batch = {"cache_file": p.name, "passage_number": k, "n_passages": len(ans),
                         "input_tokens": resp["input_tokens"], "output_tokens": resp["output_tokens"],
                         "backend": resp["backend"], "model": resp["model"], "raw_facts": v}

    # Change detection: the same risk factor one year earlier.
    prev = _q("""MATCH (c:Chunk {ticker: $t, fiscal_year: $fy, section: $s})
                 WHERE c.heading = $h RETURN c.id AS id, c.text AS text, c.content_hash AS hash
                 ORDER BY c.seq LIMIT 1""", t=TICKER, fy=FISCAL_YEAR - 1, s=SECTION, h=chunk.heading)
    diff = None
    if prev:
        a, b = prev[0]["text"].split(), chunk.text.split()
        diff = [{"op": op, "old": " ".join(a[i1:i2]), "new": " ".join(b[j1:j2])}
                for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b).get_opcodes()]
    return {
        "tier2_companies": [dataclasses.asdict(m) for m in mentions],
        "tier2_cues": [dataclasses.asdict(c) for c in cues],
        "tier3_raw": raw_ents, "tier3_settings": raw_t3["settings"],
        "tier3_clean": clean,
        "route_b": {"selected": is_route_b(chunk, ents, matcher, TICKER),
                    "by_tier3": bool(clean.get("names_other_company")),
                    "by_cue": any(c.named for c in cues),
                    "by_corpus_name": any(not m.is_self for m in mentions)},
        "change_detection": {"prev_chunk": prev[0]["id"] if prev else None,
                             "prev_hash": prev[0]["hash"] if prev else None,
                             "this_hash": chunk.content_hash, "word_diff": diff},
        "jobs": items,
        "llm": {"system_prompt": SYSTEM_B,
                "prompt_for_this_passage_alone": prompt_b(filer_name(TICKER), TICKER, [chunk]),
                "batch": batch, "validated_facts": facts},
    }


# --------------------------------------------------------------------------------------
# 8. Graph writer and entity resolution
# --------------------------------------------------------------------------------------
def stored_facts_and_resolution(facts: list[dict]) -> dict:
    """The fact edges and MENTIONS edges stored for our chunk, and how each name was resolved."""
    from sec10k.resolve.keys import rule_key

    edges = _q("""MATCH (a)-[r]->(b) WHERE $id IN r.chunk_ids
                  RETURN a.id AS source_id, a.name AS source, type(r) AS rel, b.id AS target_id,
                         b.name AS target, labels(b) AS labels, b.ticker AS ticker, r.verified AS verified,
                         r.evidence AS evidence, r.fiscal_year AS fy, size(r.chunk_ids) AS n_chunks,
                         r.chunk_ids AS chunk_ids""", id=CHUNK_ID)
    mentions = _q("""MATCH (c:Chunk {id: $id})-[:MENTIONS]->(m)
                     RETURN m.id AS id, m.name AS name, labels(m) AS labels, m.ticker AS ticker""", id=CHUNK_ID)
    names = sorted({f["target"] for f in facts} | {f["source"] for f in facts})
    keys = {n: rule_key(n) for n in names}
    emap = list(csv.DictReader(ENTITY_MAP.open()))
    by_key = {r["spelling_key"]: r for r in emap}
    resolved = {}
    for n, k in keys.items():
        r = by_key.get(k)
        spellings = [x["spelling_key"] for x in emap if r and x["entity_id"] == r["entity_id"]]
        resolved[n] = {"key": k, "entry": r, "all_spellings_of_entity": spellings[:25],
                       "n_spellings": len(spellings)}
    decisions = [r for r in csv.DictReader((RESOLUTION_DIR / "decisions.csv").open())
                 if r["b"] in keys.values() or r["a"] in keys.values()]
    risk = _q("""MATCH (c:Company {ticker: $t})-[r:FACES_RISK]->(k:Risk) WHERE $id IN r.chunk_ids
                 OPTIONAL MATCH (k)-[:IN_CLUSTER]->(cl)
                 RETURN k.id AS risk_id, k.name AS risk, cl.id AS cluster_id, cl.name AS cluster""",
              t=TICKER, id=CHUNK_ID)
    cluster_rows = []
    if risk and risk[0]["cluster_id"]:
        cluster_rows = [r for r in csv.DictReader(CLUSTERS.open()) if r["cluster_id"] == risk[0]["cluster_id"]]
    return {"edges": edges, "mentions": mentions, "resolved": resolved,
            "judge_decisions": [{k: r[k] for k in ("a", "b", "decision", "reason", "a_name", "b_name",
                                                   "backend", "model")} for r in decisions],
            "risk": risk, "risk_cluster": cluster_rows}


# --------------------------------------------------------------------------------------
# 9. Retrieval
# --------------------------------------------------------------------------------------
def candidate_fates(raw: list[dict], per_company: int | None, n_passages: int) -> list[dict]:
    """What vector search's grouping did with each raw candidate, using the same rule as `vector_search.search`.

    Walking the candidates best first, a candidate is folded into the first kept passage of
    the same company whose vector is at least DUP_THRESHOLD similar; otherwise it is kept
    (unless the per-company cap is full). Kept candidates beyond the passages actually used
    are marked as such. Also records each candidate's similarity to our chunk.
    """
    from sec10k.retrieval.vector_search import DUP_THRESHOLD

    ids = [r["id"] for r in raw]
    sims = {(p["a"], p["b"]): p["sim"] for p in _q("""
        UNWIND $ids AS a MATCH (x:Chunk {id: a})
        UNWIND $ids AS b MATCH (y:Chunk {id: b})
        WHERE a <> b AND x.ticker = y.ticker
        RETURN a, b, 2 * vector.similarity.cosine(x.embedding, y.embedding) - 1 AS sim""", ids=ids)}
    to_ours = {r["id"]: r["sim"] for r in _q("""
        MATCH (o:Chunk {id: $id}) UNWIND $ids AS b MATCH (y:Chunk {id: b})
        RETURN b AS id, 2 * vector.similarity.cosine(o.embedding, y.embedding) - 1 AS sim""",
        id=CHUNK_ID, ids=ids)}
    kept: list[str] = []
    per: dict[str, int] = {}
    out = []
    for r in raw:
        dup = next((k for k in kept if sims.get((k, r["id"]), -1) >= DUP_THRESHOLD), None)
        if dup:
            n = kept.index(dup) + 1
            out.append({"fate": "folded", "into": f"P{n}" if n <= n_passages else None,
                        "into_id": dup, "sim_to_kept": round(sims[(dup, r["id"])], 4)})
        elif per_company and per.get(r["ticker"], 0) >= per_company:
            out.append({"fate": "capped"})
        else:
            per[r["ticker"]] = per.get(r["ticker"], 0) + 1
            kept.append(r["id"])
            n = len(kept)
            out.append({"fate": "kept" if n <= n_passages else "kept_not_used", "as": f"P{n}"})
        out[-1]["sim_to_our_chunk"] = round(to_ours[r["id"]], 4)
    return out


def anchors_used(route) -> list[dict]:
    """Which graph nodes each name in the question was pinned to, and why each node is there.

    A linked company is widened to the nodes linked to it as subsidiary or product
    (`graph_search.anchor_ids`), so asking about Amazon also finds facts about Amazon Web
    Services. The query only shows `$ids`, so the guide needs this list to show the widening.
    Names to exclude ("not Microsoft") are widened the same way. Unlinked names are kept,
    with their near misses, so the guide can show why a name was dropped.
    """
    from sec10k.graph.store import shared_graph_store
    from sec10k.retrieval.graph_search import anchor_ids

    out = []
    for role, entities in (("entity", route.entities), ("exclude", route.exclude)):
        for e in entities:
            item = {"role": role, "text": e.text, "linked": e.linked, "node": e.name,
                    "method": e.method, "score": e.score, "candidates": e.candidates, "nodes": []}
            if e.linked:
                ids = anchor_ids(shared_graph_store(), e.id, e.label)
                item["nodes"] = _q("""MATCH (n:__Node__) WHERE n.id IN $ids
                    OPTIONAL MATCH (n)-[r:SUBSIDIARY_OF|PRODUCT_OF]->(:__Node__ {id: $id})
                    RETURN n.name AS name, [l IN labels(n) WHERE NOT l STARTS WITH '__'][0] AS label,
                           type(r) AS added_as
                    ORDER BY added_as IS NOT NULL, name""", ids=ids, id=e.id)
            out.append(item)
    return out


def topic_nodes(params: dict) -> list[dict]:
    """How many Risk/Theme nodes the topic matched, per label, with a few example names.

    A topic ("AI") becomes a list of node ids (`$topic_ids`): names close in meaning, widened
    to their clusters, plus keyword matches. The guide shows a sample so a reader can judge
    whether the topic was matched too widely or too narrowly.
    """
    if not params.get("topic_ids"):
        return []
    return _q("""MATCH (n:__Node__) WHERE n.id IN $ids
        RETURN [l IN labels(n) WHERE NOT l STARTS WITH '__'][0] AS label, count(*) AS n,
               collect(n.name)[..12] AS sample ORDER BY label""", ids=params["topic_ids"])


def coverage(route, graph, cypher, params: dict, anchors: list[dict], filter_reason: str) -> list[dict]:
    """Which retrieval branches one question actually used, read from what it recorded.

    The guide prints this under each scenario, so a tab can only claim a branch that ran.
    The branches are the choices `answer.answer` and `graph_search.search` make: which
    template, whether names were widened or excluded, whether a topic or a place was
    matched, whether the text-to-Cypher fallback ran, and how passage search was filtered.
    """
    from sec10k.retrieval.graph_search import TEMPLATES

    added = [f"{n['name']} ({n['added_as']})" for a in anchors if a["role"] == "entity"
             for n in a["nodes"] if n["added_as"]]
    excluded = [a["node"] for a in anchors if a["role"] == "exclude" and a["linked"]]
    topic_notes = [n for n in graph.notes if n.startswith("topic ")]
    return [
        {"branch": "template", "ran": route.qtype in TEMPLATES, "detail": route.qtype},
        {"branch": "subsidiary/product expansion", "ran": bool(added),
         "detail": f"{len(added)} nodes added: {', '.join(added)}" if added else ""},
        {"branch": "excluded names", "ran": bool(excluded), "detail": ", ".join(excluded)},
        {"branch": "topic matching (meaning + clusters + keyword)", "ran": bool(params.get("topic_ids")),
         "detail": "; ".join(n for n in topic_notes if "is a place" not in n)},
        {"branch": "place matching (risks concerning a place, same filing)", "ran": bool(params.get("place_ids")),
         "detail": "; ".join(n for n in topic_notes if "is a place" in n)},
        {"branch": "text-to-Cypher fallback", "ran": cypher is not None,
         "detail": (cypher.error or f"{len(cypher.rows)} rows") if cypher else ""},
        {"branch": "passage filter", "ran": True, "detail": filter_reason},
    ]


def our_chunk_facts() -> set[tuple[str, str]]:
    """(relation, object name) of every fact our chunk states for the example company.

    Used to mark the graph rows that our chunk is evidence for. A row's quote may still come
    from another chunk of the same filing (the template keeps only the first quote per fact).
    """
    rows = _q("""MATCH (c:Company {ticker: $t})-[r]->(o) WHERE $id IN r.chunk_ids
                 RETURN type(r) AS rel, o.name AS name""", t=TICKER, id=CHUNK_ID)
    return {(r["rel"], r["name"]) for r in rows}


def by_year(rows: list[dict]) -> dict[int, list[str]]:
    """Per fiscal year, the names in rows that have `name` and `years` (the `facts_of` shape).

    The guide draws this as a year-by-year table (e.g. which competitors were new in 2024
    compared to 2020). Rows of other templates have no per-name year list and give {}.
    """
    out: dict[int, list[str]] = {}
    for row in rows:
        if "name" in row and "years" in row:
            for y in row["years"]:
                out.setdefault(y, []).append(row["name"])
    return {y: sorted(set(v)) for y, v in sorted(out.items())}


def retrieval(scenario: dict) -> dict:
    """Run the hybrid answerer on one scenario's question and record its route, graph rows and answer.

    Records the route (the LLM's reading plus linked names), which nodes each name and the
    topic were pinned to (`anchors_used`, `topic_nodes`), the template query with its
    parameters, the rows, the text-to-Cypher fallback if it ran, the passages, the answer and
    the branches used (`coverage`). For the scenario with `ranking_view`, it also re-runs the
    same filtered vector search with a deeper candidate list, so the guide can show where our
    chunk sits among its neighbours and which near-copies were folded into one passage, plus
    our chunk's rank with no filters (plain RAG).
    """
    from sec10k.embeddings import get_embed_model
    from sec10k.graph.store import shared_graph_store
    from sec10k.retrieval import answer as ans
    from sec10k.retrieval import graph_search as gs
    from sec10k.retrieval import vector_search as vs

    question = scenario["question"]
    a = ans.answer(question)
    route, g, reading = a.plan, a.graph, a.plan.reading
    # The same parameters `graph_search.search` built (rebuilt here: the result does not keep
    # them). Free: only the embedding model and Neo4j run.
    params = gs._params(route, shared_graph_store(), []) if route.qtype in gs.TEMPLATES else {}
    tickers, cap, why = ans._passage_filter(route, g)
    text = route.search_text
    flt = vs.Filters(tickers, reading.year_from, reading.year_to, list(reading.sections) or None)
    anchors = anchors_used(route)

    ours = our_chunk_facts()
    rows = [{**row, "our_chunk_states_it": row.get("filer") == TICKER
             and (row.get("rel"), row.get("name")) in ours} for row in g.rows]
    vector = {"search_text": text, "filters": _jsonable(flt), "per_company_cap": cap, "filter_reason": why,
              "passages": [{**_jsonable(h), "text": h.text[:400]} for h in a.passages]}
    if scenario.get("ranking_view"):
        qvec = get_embed_model().get_query_embedding(text)
        raw = vs._candidates(shared_graph_store(), qvec, RANK_DEPTH, flt)
        plain = vs._candidates(shared_graph_store(), qvec, 200, vs.Filters())
        fates = candidate_fates(raw, cap, len(a.passages))
        vector["raw_candidates"] = [{k: v for k, v in r.items() if k != "text"} | {"text": r["text"][:300]}
                                    | f for r, f in zip(raw, fates)]
        vector["plain_rag_rank_of_our_chunk"] = next((i for i, r in enumerate(plain, 1)
                                                      if r["id"] == CHUNK_ID), None)
    return {
        **{k: scenario[k] for k in ("id", "title", "question", "shows")},
        "route": {"template": route.qtype, "reading": reading.model_dump(),
                  "entities": _jsonable(route.entities), "exclude": _jsonable(route.exclude),
                  "warnings": route.warnings, "search_text": text},
        "anchors": anchors,
        "topic_nodes": topic_nodes(params),
        "coverage": coverage(route, g, a.cypher, params, anchors, why),
        "graph": {"template": g.template, "cypher": gs.TEMPLATES.get(route.qtype, ""),
                  "params": _jsonable({k: v for k, v in params.items() if k != "topic_ids"}),
                  "n_topic_ids": len(params.get("topic_ids") or []),
                  "summary": g.summary, "companies": g.companies, "notes": g.notes,
                  "rows": _jsonable(rows), "by_year": by_year(g.rows)},
        "cypher": _jsonable(a.cypher),
        "vector": vector,
        "sources": _jsonable(a.sources), "steps": a.route, "answer": a.text,
        "tokens": _jsonable(a.tokens), "seconds": round(a.seconds, 1),
        "checks": _jsonable(a.checks),
    }


# --------------------------------------------------------------------------------------
# Graph views: Cypher queries whose node/relationship results the guide page draws
# --------------------------------------------------------------------------------------
GRAPH_QUERIES = {
    "structure": {
        "title": "Structural graph: Company → Filing → Section → Chunk",
        "cypher": """MATCH p = (co:Company {ticker: $ticker})-[:FILED]->(f:Filing)
OPTIONAL MATCH q = (f)-[:HAS_SECTION]->(s:Section)
  WHERE f.fiscal_year = $fy
OPTIONAL MATCH r = (s)-[:HAS_CHUNK]->(c:Chunk)
  WHERE s.section = $section AND c.seq >= $seq - 2 AND c.seq <= $seq + 2
RETURN p, q, r""",
    },
    "chunk_facts": {
        "title": "What extraction stored for our chunk",
        "cypher": """MATCH (c:Chunk {id: $chunk_id})-[m:MENTIONS]->(e)
OPTIONAL MATCH (co:Company {ticker: $ticker})-[r]->(e)
  WHERE $chunk_id IN r.chunk_ids
OPTIONAL MATCH (e)-[ic:IN_CLUSTER]->(cl)
RETURN c, m, e, co, r, ic, cl""",
    },
    "neighbourhood": {
        "title": "Two hops: PANW's FY2024 competitors and whom those corpus companies name",
        "cypher": """MATCH (p:Company {ticker: $ticker})-[r:COMPETES_WITH {fiscal_year: $fy}]->(x)
OPTIONAL MATCH (x)-[r2:COMPETES_WITH {fiscal_year: $fy}]->(y:Company)
  WHERE x.ticker IS NOT NULL AND y.ticker IS NOT NULL
RETURN p, r, x, r2, y""",
    },
    "retrieval": {
        "title": "The facts_of pattern: (PANW)-[:COMPETES_WITH]->(x), FY2020–FY2024, verified facts",
        "cypher": """MATCH (c:Company {ticker: $ticker})-[r:COMPETES_WITH]->(o)
WHERE r.verified AND r.fiscal_year >= 2020 AND r.fiscal_year <= $fy
RETURN c, r, o""",
    },
}


def graphs(store_seq: int) -> dict:
    """Run each GRAPH_QUERIES query and keep its nodes and relationships, as Neo4j Browser draws them.

    Uses the Neo4j driver's graph view of a result (every node and relationship it returned,
    each once). Embedding vectors are dropped and long texts shortened, so the page stays small.
    """
    from neo4j import GraphDatabase
    from sec10k.config import NEO4J_PASSWORD, NEO4J_URI, NEO4J_USER

    params = {"ticker": TICKER, "fy": FISCAL_YEAR, "section": SECTION, "seq": store_seq, "chunk_id": CHUNK_ID}

    def props(entity) -> dict:
        """An entity's properties without vectors, with long strings cut to 400 characters."""
        out = {}
        for k, v in dict(entity).items():
            if k == "embedding":
                continue
            out[k] = v[:400] + "…" if isinstance(v, str) and len(v) > 400 else v
        return out

    out = {}
    with GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD)) as driver, driver.session() as s:
        for name, q in GRAPH_QUERIES.items():
            g = s.run(q["cypher"], params).graph()
            out[name] = {**q, "params": params,
                         "nodes": [{"id": n.element_id, "labels": [l for l in n.labels if not l.startswith("__")],
                                    "props": props(n)} for n in g.nodes],
                         "rels": [{"id": r.element_id, "type": r.type, "start": r.start_node.element_id,
                                   "end": r.end_node.element_id, "props": props(r)} for r in g.relationships]}
    return out


def main() -> None:
    """Collect every stage for the example chunk and write learnings/visual-guide/trace.js."""
    m = load_manifest()
    row = m[(m.ticker == TICKER) & (m.fiscal_year == FISCAL_YEAR)].iloc[0]
    company = load_companies().set_index("ticker").loc[TICKER].to_dict()
    print("cleaning + chunking ...")
    cleaning, chunking, chunk = cleaning_and_chunking(row)
    trace = {"example": {"ticker": TICKER, "fiscal_year": FISCAL_YEAR, "section": SECTION,
                         "chunk_id": CHUNK_ID, "heading": chunk.heading, "text": chunk.text,
                         "company": company, "manifest_row": row.to_dict()}}
    print("raw html + json ...")
    trace["raw_html"] = raw_html(row, chunk.heading)
    trace["json"] = extracted_json(row, chunk.heading, chunk.text.split("\n")[1])
    trace["cleaning"], trace["chunking"] = cleaning, chunking
    print("embedding ...")
    trace["embedding"] = embedding(chunk)
    trace["structure"] = structure()
    print("extraction tiers ...")
    trace["tiers"] = tiers(chunk, row)
    trace["graph"] = stored_facts_and_resolution(trace["tiers"]["llm"]["validated_facts"])
    print("graph views ...")
    trace["graph_views"] = graphs(chunk.seq)
    trace["scenarios"] = []
    for sc in SCENARIOS:
        print(f"retrieval: {sc['id']} (Groq, cached after the first run) ...")
        trace["scenarios"].append(retrieval(sc))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("window.TRACE = " + json.dumps(_jsonable(trace), indent=1, ensure_ascii=False) + ";\n")
    print(f"wrote {OUT.relative_to(ROOT.parent)} ({OUT.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
