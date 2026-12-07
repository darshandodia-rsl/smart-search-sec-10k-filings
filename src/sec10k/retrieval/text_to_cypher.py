"""Text-to-Cypher: the fallback where an LLM writes the graph query itself, under strict checks.

What it does: for a question the query plan cannot fully express, asks an LLM to write a
Cypher query from the question and the graph's schema, checks that the query only reads,
and runs it. It uses LlamaIndex's `TextToCypherRetriever` with its default prompt and the
schema LlamaIndex reads from the live graph; our parts are the LLM (`ProviderLLM`, so
budgets and the cache apply), the safety check (`make_validator`), and one line added to
the question naming the exact graph nodes of the names in it (`name_hints`): the model
cannot know that Microsoft is stored as "MICROSOFT CORP", but the query plan's linker does;
and a fixed note (`GRAPH_NOTE`) that a missing fact means "not stated", not "false".

Why it is needed: the step plan covers the common question shapes, but not everything:
exclusions ("headquartered outside the U.S."), "in every year" conditions, number
conditions ("more than 5 acquisitions"). Writing Cypher freely can express these. It is
also where models make the most mistakes, so it only runs when the plan says something
was lost (`needs_cypher`) or when asked explicitly, and a failure never blocks an answer:
the question then falls back to the plan and vector search.

Safety: model-written text is executed against our database, so every query must pass
  - a keyword check (no CREATE, MERGE, DELETE, SET, REMOVE, DROP, LOAD CSV, FOREACH, no
    procedure calls that change data, a single statement), and
  - Neo4j's own planner: `EXPLAIN` reports the query type, and only read-only ("r") passes.
It then runs with a row limit (`MAX_ROWS`) and a time limit (`TIMEOUT_S`). LlamaIndex
itself runs whatever the model writes; this check is what makes it safe.

Run from the project root:
    .venv/bin/python -m sec10k.retrieval.text_to_cypher "question" [--backend groq] [--force]
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass, field
from functools import cache

from llama_index.core.indices.property_graph import TextToCypherRetriever

from sec10k.graph.store import get_graph_store
from sec10k.llm.llamaindex_adapter import ProviderLLM
from sec10k.retrieval.query import QueryPlan

MAX_ROWS = 50        # most rows a model-written query may return
TIMEOUT_S = 10.0     # seconds before a model-written query is stopped
MAX_TOKENS = 1500    # answer limit for the Cypher-writing call (includes gpt-oss thinking)

# Added to every question sent to the model. The graph only holds what 10-Ks stated, and only
# companies with a ticker have 10-Ks in it, so "not" / "outside" conditions must not treat a
# missing fact as a false one (a company with no location fact is not "outside the U.S.").
GRAPH_NOTE = ("Note: only companies with a `ticker` property have 10-K filings in this graph; "
              "facts exist only where a filing stated them, so a missing fact means 'not stated', "
              "not 'false'. For conditions with NOT, require the facts that are stated and only "
              "compare companies that have a ticker (write `c.ticker IS NOT NULL`; this is "
              "Neo4j 5, where `exists(c.ticker)` is not valid). Return DISTINCT rows.")

# Clauses that change data, and procedure namespaces that can. Checked as whole words,
# case-insensitive. The planner check below is the real gate; this catches the obvious early.
_WRITE_WORDS = re.compile(r"\b(CREATE|MERGE|DELETE|DETACH|SET|REMOVE|DROP|FOREACH|LOAD\s+CSV)\b", re.I)
_WRITE_CALLS = re.compile(r"\bCALL\s+(dbms|apoc|gds|db\.create|db\.index\.fulltext\.create)", re.I)
_FENCE = re.compile(r"^```(?:cypher)?\s*|\s*```$", re.I)
_END_LIMIT = re.compile(r"\bLIMIT\s+(\d+)\s*$", re.I)
_STRING = re.compile(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"")   # a quoted text value
_UNION = re.compile(r"\bUNION\b", re.I)


class UnsafeQuery(ValueError):
    """Raised when a model-written query is refused by the safety check."""


@dataclass
class CypherResult:
    """What one text-to-Cypher attempt produced.

    `query`: the checked query that ran (or the refused one, when `error` is set).
    `rows`: its result rows. `error`: why it failed or was refused (None = success).
    `input_tokens` / `output_tokens` / `cached`: the cost of the Cypher-writing call.
    """
    question: str
    query: str = ""
    rows: list[dict] = field(default_factory=list)
    error: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    cached: bool = False


def needs_cypher(plan: QueryPlan) -> str | None:
    """Why this plan should be helped by text-to-Cypher, or None if the plan is enough.

    The triggers are signs that part of the question was lost: the reading LLM named a
    condition its steps cannot express (`plan.unexpressed`), the question excludes
    something, or a step was dropped as invalid.
    """
    if plan.unexpressed:
        return f"the plan cannot express: {plan.unexpressed}"
    for w in plan.warnings:
        if "excludes something" in w:
            return "the question excludes something the plan cannot express"
        if w.startswith("step ") and w.endswith("step dropped"):  # a whole step, not one of its relations
            return "a step of the question was dropped as invalid"
    return None


def make_validator(store):
    """Build the safety check LlamaIndex runs on every generated query; returns the query to run.

    Removes code fences, refuses anything that is not a single read-only statement (keyword
    check, then Neo4j's EXPLAIN must report query type "r"), and makes sure the query ends
    with a LIMIT of at most MAX_ROWS. Raises `UnsafeQuery` to refuse.
    The keyword check skips quoted text values, so CONTAINS 'skill set' is not taken for SET;
    EXPLAIN still decides. A UNION query is wrapped in CALL { ... } so its LIMIT covers every
    part, not only the last one.
    """
    def validate(query: str) -> str:
        """Return the cleaned, limited query, or raise `UnsafeQuery` if it is not a single read."""
        q = _FENCE.sub("", query.strip()).strip()
        q = re.sub(r"^cypher\s*\n", "", q, flags=re.I).strip().rstrip(";").strip()
        if not q:
            raise UnsafeQuery("the model returned no query")
        code = _STRING.sub("''", q)  # the query without its text values
        if ";" in code:
            raise UnsafeQuery("more than one statement")
        if m := (_WRITE_WORDS.search(code) or _WRITE_CALLS.search(code)):
            raise UnsafeQuery(f"query contains '{m.group(0)}', which can change data")
        # Neo4j's planner decides what the query does; only plain reads pass.
        _, summary, _ = store._driver.execute_query(f"EXPLAIN {q}", database_=store._database)
        if summary.query_type != "r":
            raise UnsafeQuery(f"Neo4j classifies the query as '{summary.query_type}', not read-only")
        if _UNION.search(code):
            return f"CALL {{\n{q}\n}}\nRETURN *\nLIMIT {MAX_ROWS}"
        m = _END_LIMIT.search(q)
        if not m:
            q = f"{q}\nLIMIT {MAX_ROWS}"
        elif int(m.group(1)) > MAX_ROWS:
            q = _END_LIMIT.sub(f"LIMIT {MAX_ROWS}", q)
        return q
    return validate


def name_hints(plan: QueryPlan | None) -> str:
    """One line telling the model how to match each name the plan linked to a graph node.

    Corpus companies are matched by ticker (stable and short), other nodes by id, e.g.
    'Graph nodes for names in the question: "Okta" = (:Company {ticker: 'OKTA'}); ...'.
    Empty when the plan linked nothing.
    """
    if plan is None:
        return ""
    parts = []
    for e in plan.entities:
        if not e.linked:
            continue
        if e.ticker and e.label == "Company":
            parts.append(f'"{e.text}" = (:Company {{ticker: \'{e.ticker}\'}})')
        else:
            parts.append(f'"{e.text}" = (:{e.label} {{id: \'{e.id}\'}})')
    if not parts:
        return ""
    return "Graph nodes for names in the question (match on these exact properties): " + "; ".join(parts)


@cache
def _store():
    """The graph store for model-written queries: schema loaded (for the prompt), time limit set."""
    return get_graph_store(refresh_schema=True, timeout=TIMEOUT_S)


def run(question: str, backend: str | None = None, plan: QueryPlan | None = None) -> CypherResult:
    """Ask the LLM for a Cypher query answering `question`, check it, run it, return the rows.

    With `plan`, the exact graph nodes of the names it linked are added to the question
    (`name_hints`). Never raises for a bad or refused query: the reason is put in `error`, so
    the caller can fall back to the plan and vector search. Such a reply is dropped from the
    LLM cache, so asking again gets a fresh one.
    """
    store = _store()
    llm = ProviderLLM(backend=backend, max_tokens=MAX_TOKENS)
    retriever = TextToCypherRetriever(store, llm=llm, cypher_validator=make_validator(store),
                                      include_raw_response_as_metadata=True)
    res = CypherResult(question)
    try:
        extra = "\n".join(x for x in (name_hints(plan), GRAPH_NOTE) if x)
        nodes = retriever.retrieve(f"{question}\n{extra}")
        meta = nodes[0].node.metadata if nodes else {}
        res.query, res.rows = meta.get("query", ""), meta.get("response") or []
    except UnsafeQuery as e:
        res.error = f"refused: {e}"
    except Exception as e:  # a query Neo4j rejects or stops (syntax error, time limit, ...)
        res.error = f"{type(e).__name__}: {str(e)[:300]}"
    if llm.last:
        r, cached = llm.last
        res.input_tokens, res.output_tokens, res.cached = r.input_tokens, r.output_tokens, cached
        if not res.query:
            res.query = r.text.strip()
        # An unusable reply (refused, failing, or cut off at the token limit) is not kept in the
        # cache; a valid query that finds no rows is kept.
        if res.error or r.finish_reason == "length":
            llm.drop_last()
    return res


def main() -> None:
    """Command line: read the question's plan, say whether text-to-Cypher is needed, and run it."""
    from sec10k.retrieval.query import understand
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--backend", help="LLM backend (default: LLM_BACKEND from .env)")
    ap.add_argument("--force", action="store_true", help="run even if the plan does not need it")
    a = ap.parse_args()
    plan, _ = understand(a.question, a.backend)
    reason = needs_cypher(plan)
    print(f"Trigger: {reason or 'none (the plan covers this question)'}")
    if not (reason or a.force):
        return
    res = run(a.question, a.backend, plan)
    print(f"Query:\n{res.query}\n")
    if res.error:
        print(f"ERROR: {res.error}")
    for row in res.rows[:15]:
        print(f"  {row}")
    if len(res.rows) > 15:
        print(f"  … {len(res.rows) - 15} more rows")
    print(f"Tokens: in={res.input_tokens:,} out={res.output_tokens:,}{' (cached)' if res.cached else ''}")


if __name__ == "__main__":
    main()
