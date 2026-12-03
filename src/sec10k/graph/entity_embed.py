"""Gives every extracted entity node (Company, Product, Risk, Theme, ...) a vector of its name.

What it does: finds entity nodes whose name has no up-to-date vector, embeds the names with
the local bge model, and stores each vector on the node as `embedding`. Neo4j's vector index
`entity` (on `__Entity__.embedding`) then makes "find the entities whose names are closest
to this text" fast.

Why it is needed: retrieval starts by linking the names in a question to graph nodes
(Phase 6 query understanding). Most names are found exactly through the entity map, but a
question may word a name differently ("Amazon cloud", "Palo Alto"). The nearest entity name
by meaning is the fallback for those. The same vectors also let retrieval match a topic such
as "AI" to the closest Risk and Theme nodes.

When to run: after every `graph.facts` load, since a load can add entities or rename them
(entity resolution may pick a new canonical name). Only nodes that need a vector are
embedded, so a re-run is quick. A node needs a vector if
  - it has none yet, or
  - its name changed since it was embedded (`embedded_name` differs from `name`), or
  - it was embedded with a different model than the current `EMBED_MODEL`.

The text embedded is the plain name, with no question prefix: names play the part of the
documents being searched.

Keyword index: it also creates the full-text index `topic_names` on Risk and Theme names
(English analyzer, so "suppliers" also matches "supplier"). Vectors of very short topics
such as "AI" sit far from long risk phrases that mention AI, so retrieval combines the
nearest names by meaning with the names that contain the topic's words (`keyword_hits`).
This mix of keyword and vector search is called hybrid search.

Run from the project root:  .venv/bin/python -m sec10k.graph.entity_embed
"""

import re
import time

from sec10k.config import EMBED_MODEL
from sec10k.embeddings import get_embed_model
from sec10k.graph.store import get_graph_store

BATCH = 1024           # entity names fetched, embedded and saved per round (names are short)
INDEX_NAME = "entity"  # Neo4j vector index on __Entity__.embedding
FULLTEXT_INDEX = "topic_names"  # Neo4j full-text index on Risk/Theme names

# Cypher condition (used inside a WHERE) that picks the entities still needing a vector.
NEEDS_VECTOR = """
    e.name IS NOT NULL
    AND (e.embedding IS NULL OR e.embedded_name IS NULL OR e.embedded_name <> e.name
         OR e.embedding_model IS NULL OR e.embedding_model <> $model)
"""


def run() -> int:
    """Embed the names of all entity nodes that need a vector; return how many were embedded.

    Works in rounds of `BATCH`: fetch names, embed them, save the vectors in one query. If
    the run stops part-way, running it again continues where it left off.
    """
    store = get_graph_store()
    params = {"model": EMBED_MODEL}
    todo = store.structured_query(
        f"MATCH (e:__Entity__) WHERE {NEEDS_VECTOR} RETURN count(e) AS n", param_map=params)[0]["n"]
    print(f"Entities needing a vector: {todo:,}")
    if not todo:
        return 0
    model = get_embed_model()
    done, t0 = 0, time.time()
    while done < todo:
        rows = store.structured_query(f"""
            MATCH (e:__Entity__) WHERE {NEEDS_VECTOR}
            RETURN e.id AS id, e.name AS name LIMIT $n
        """, param_map={**params, "n": BATCH})
        if not rows:
            break
        vectors = model.get_text_embedding_batch([r["name"] for r in rows])
        store.structured_query("""
            UNWIND $rows AS row
            MATCH (e:__Entity__ {id: row.id})
            CALL db.create.setNodeVectorProperty(e, 'embedding', row.vector)
            SET e.embedded_name = row.name, e.embedding_model = $model
        """, param_map={"rows": [{"id": r["id"], "name": r["name"], "vector": v}
                                 for r, v in zip(rows, vectors)], "model": EMBED_MODEL})
        done += len(rows)
        print(f"  {done:,}/{todo:,}  ({time.time() - t0:.0f} s)", flush=True)
    print(f"Done: {done:,} entity names in {time.time() - t0:.0f} s")
    return done


def nearest(text: str, k: int = 5, label: str | None = None) -> list[dict]:
    """Return the `k` entities whose names are closest in meaning to `text`, best first.

    Each result has id, name, label and score (plain cosine similarity, 1.0 = same meaning;
    Neo4j's index reports (1 + cosine) / 2, which is converted back here).
    With `label` (e.g. "Company"), only entities of that type are returned. This is the
    lookup that query understanding uses when a name in a question has no exact match.
    """
    store = get_graph_store()
    vector = get_embed_model().get_text_embedding(text)
    fetch = k * 10 if label else k  # the index searches all types; over-fetch, then filter
    rows = store.structured_query("""
        CALL db.index.vector.queryNodes($index, $fetch, $vector) YIELD node, score AS raw
        WITH node, 2 * raw - 1 AS score, [l IN labels(node) WHERE NOT l STARTS WITH '__'][0] AS label
        WHERE $label IS NULL OR label = $label
        RETURN node.id AS id, node.name AS name, label, score
        ORDER BY score DESC LIMIT $k
    """, param_map={"index": INDEX_NAME, "fetch": fetch, "vector": vector, "label": label, "k": k})
    return rows


def create_fulltext_index(store) -> None:
    """Create the full-text index on Risk and Theme names if it does not exist yet.

    Neo4j keeps it up to date by itself as nodes are added or renamed, so it is created once.
    """
    store.structured_query(f"""
        CREATE FULLTEXT INDEX {FULLTEXT_INDEX} IF NOT EXISTS
        FOR (n:Risk|Theme) ON EACH [n.name]
        OPTIONS {{indexConfig: {{`fulltext.analyzer`: 'english'}}}}""")


def keyword_hits(text: str, label: str | None = None, limit: int = 500) -> list[dict]:
    """Risk/Theme nodes whose name contains every word of `text` (after stemming), best first.

    Each word must appear, so "small number of semiconductor suppliers" only matches names
    with all of those words, while "AI" matches every name containing the word AI. Words are
    passed as plain lower-case terms (punctuation removed; Lucene's operators AND / OR / NOT
    only work in capitals), so text can never act as a query command.
    """
    words = [w.lower() for w in re.findall(r"[A-Za-z0-9]+", text)]
    if not words:
        return []
    query = " AND ".join(words)
    return get_graph_store().structured_query("""
        CALL db.index.fulltext.queryNodes($index, $query) YIELD node, score
        WITH node, score, [l IN labels(node) WHERE NOT l STARTS WITH '__'][0] AS label
        WHERE $label IS NULL OR label = $label
        RETURN node.id AS id, node.name AS name, label, score
        ORDER BY score DESC LIMIT $limit
    """, param_map={"index": FULLTEXT_INDEX, "query": query, "label": label, "limit": limit})


def report() -> None:
    """Print how many entities have a vector per type and the index state.

    Run after `run` to confirm every entity was embedded and the index is fully built.
    """
    store = get_graph_store()
    rows = store.structured_query(f"""
        MATCH (e:__Entity__)
        WITH [l IN labels(e) WHERE NOT l STARTS WITH '__'][0] AS label, e
        RETURN label, count(e) AS entities, count(e.embedding) AS with_vector,
               sum(CASE WHEN {NEEDS_VECTOR} THEN 1 ELSE 0 END) AS still_todo
        ORDER BY entities DESC
    """, param_map={"model": EMBED_MODEL})
    for r in rows:
        print(f"  {r['label']:<10} {r['entities']:>6,}  with vector {r['with_vector']:>6,}  "
              f"still to do {r['still_todo']:>4,}")
    idx = store.structured_query(
        "SHOW VECTOR INDEXES YIELD name, state, populationPercent WHERE name = $n RETURN *",
        param_map={"n": INDEX_NAME})
    print(f"Index: {idx}")


if __name__ == "__main__":
    create_fulltext_index(get_graph_store())
    run()
    report()
    print("\nCheck: nearest entities to 'Amazon Web Services'")
    for r in nearest("Amazon Web Services"):
        print(f"  {r['score']:.3f}  {r['label']:<8} {r['name']}")
