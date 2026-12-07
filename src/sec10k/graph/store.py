"""The connection to the Neo4j graph database.

What it does: opens Neo4j through LlamaIndex's `Neo4jPropertyGraphStore`, using the
settings from `config.py`. `get_graph_store()` opens a new store; `shared_graph_store()`
returns one store kept open for the whole process.

Why it is needed: every part of the project that touches the graph (writing the structure,
embedding chunks, retrieval, the API) opens it through these functions, so they all use
the same connection settings. Retrieval runs many small queries per question and the API
answers many questions in one process, so they share one open store instead of opening
new connections each time.
"""

import threading

from llama_index.graph_stores.neo4j import Neo4jPropertyGraphStore

from sec10k.config import NEO4J_PASSWORD, NEO4J_URI, NEO4J_USER


def get_graph_store(refresh_schema: bool = False, timeout: float | None = None) -> Neo4jPropertyGraphStore:
    """Connect to Neo4j and return the graph store.

    `timeout` (seconds) stops any single query that runs longer. Retrieval sets it for
    queries written by a model, so a badly written query cannot keep the database busy.

    On first use it creates a uniqueness rule on `__Node__.id`. That rule is what lets us
    write nodes with MERGE-by-id: re-running a writer updates nodes instead of duplicating
    them, and the lookups stay fast.

    `refresh_schema` controls whether LlamaIndex reads the whole graph's structure when it
    connects. Writers don't need that, and it gets slow on a big graph, so it is off by
    default. Text-to-Cypher (Phase 6) needs the schema and should turn it on.
    """
    return Neo4jPropertyGraphStore(
        username=NEO4J_USER, password=NEO4J_PASSWORD, url=NEO4J_URI,
        refresh_schema=refresh_schema, timeout=timeout,
    )


_shared: Neo4jPropertyGraphStore | None = None
_shared_lock = threading.Lock()


def shared_graph_store() -> Neo4jPropertyGraphStore:
    """Return the one store this process shares, opening it on first use.

    Each store holds its own connection pools, so opening one per query would leave many
    open connections behind in a long-running server. The Neo4j driver is safe to use from
    several threads at once, so one shared store serves all requests. If opening fails (say,
    Neo4j is down), nothing is kept and the next call tries again.
    """
    global _shared
    with _shared_lock:
        if _shared is None:
            _shared = get_graph_store()
        return _shared


def close_shared_graph_store() -> None:
    """Close the shared store's connections, if it is open. The API calls this at shutdown.

    The store also has an async driver; it is never used here, and Neo4j drivers only
    connect on first use, so it holds no connections to close.
    """
    global _shared
    with _shared_lock:
        if _shared is not None:
            _shared.close()
            _shared = None
