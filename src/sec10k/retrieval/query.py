"""Query routing: turns a question into a checked `Route` that retrieval can act on.

What it does:
  1. **Route** (one cached LLM call, temperature 0): the LLM picks the query template that
     fits the question (see `TEMPLATES`) and fills in its values: the names in the question,
     relation types, a topic with other wordings filings use for it, fiscal years, 10-K
     sections, and a short phrase for passage search. Two routes are not templates: "text"
     (answer from filing passages only) and "cypher" (no template fits; an LLM writes the
     graph query).
  2. **Link** every name to a real graph node (`Linker`), using the same name rules as entity
     resolution, so "Palo Alto Networks", "PANW" and "Palo Alto Networks Inc" all reach the
     node the facts hang on.
The result is a `Route`: the reading plus the linked names and warnings about anything that
could not be linked or read.

Why it is needed: the templates (`graph_search.py`) need exact node ids, relation names and
years, while questions use loose wording. This module is the bridge and the one place that
decides which graph nodes a question is about. A model never chooses node ids: names are
always looked up in our own tables and index.

Run from the project root:
    .venv/bin/python -m sec10k.retrieval.query "question" [--backend groq]
    .venv/bin/python -m sec10k.retrieval.query --link "Palo Alto" [--type Company]
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from functools import cached_property
from typing import Literal, Optional

from pydantic import BaseModel, ValidationError, field_validator

from sec10k.graph.entity_embed import nearest
from sec10k.graph.facts import entity_id, geography_name, load_entity_map
from sec10k.graph.schema import RELATION_TYPES
from sec10k.graph.store import shared_graph_store
from sec10k.resolve.keys import corpus_product_id, rule_key
from sec10k.resolve.names import alias_keys

FIRST_YEAR, LAST_YEAR = 2015, 2024            # fiscal years in the corpus
SECTIONS = ("item_1", "item_1A", "item_7", "item_7A")
LINKED_TYPES = ("Company", "Product", "Segment", "Geography")
TOPIC_TYPES = ("Risk", "Theme")
SYMMETRIC = {"COMPETES_WITH", "PARTNERS_WITH"}   # relations either company may state

# Vector fallback of the linker: accept the nearest entity name only if it is close enough
# AND clearly ahead of the next candidate (plain cosine similarity). bge gives even unrelated
# short names ~0.6, so the lead over the runner-up separates right from wrong matches.
VECTOR_MIN_SCORE = 0.70
VECTOR_MIN_LEAD = 0.10
# Corpus tickers that are also ordinary words. Written alone they link to the company only
# when the question marks them as a Company: "AI" is usually the topic, not C3.ai.
WORD_TICKERS = {"AI", "NOW", "S", "U", "YOU", "NET", "PATH"}

ROUTE_TEMPERATURE = 0.0    # routing is structured output: least randomness, one question -> one route
MAX_ROUTE_TOKENS = 1000    # answer limit; for gpt-oss this includes its thinking tokens

# Template name -> when to use it. The Cypher for each lives in `graph_search.TEMPLATES`.
TEMPLATES: dict[str, str] = {
    "facts_of": "Facts the named company states with `relations`, each with the fiscal years "
                "it stated them. With a `topic`, only risks/themes on that topic. For 'who does "
                "X compete with', 'how did X's competitors change', 'X's segments', 'what did X "
                "acquire in 2021', 'what risks does X describe about Ukraine'.",
    "named_by": "Companies that state `relations` TO the named entity (any of `entities`). With "
                "`exclude`, drops companies that state the same relations to those. For 'which "
                "companies name X as a competitor', 'which companies host on X', 'which "
                "companies integrate with X or Y', 'name X but not Y'.",
    "named_by_both": "Companies that state one of `relations` AND one of `second_relations` to "
                     "the named entity. For 'compete with X but also partner with it'.",
    "then_later": "Companies that stated `relations` to some company and in a LATER year "
                  "`second_relations` to the same one. For 'acquired a company it had earlier "
                  "named as a competitor'.",
    "topic_companies": "Companies whose risks (or themes) are about `topic`, with the wording "
                       "they use. For 'which companies depend on X', 'how do companies describe "
                       "X risks', 'which companies describe risks tied to Israel'.",
    "topic_trend": "Per fiscal year, how many companies have risks (or themes) about `topic`, "
                   "which ones, and who started or stopped. For 'when did companies start "
                   "describing X', 'how did X change after an event', 'how widespread by 2024'.",
    "neighbor_topic": "Risks about `topic` (a theme or a place) faced by companies linked to the "
                      "named company by `relations`, in either direction. For 'what China risks "
                      "do X's competitors mention'.",
    "top_shared_risks": "Risk groups ranked by how many companies face them.",
    "top_named": "Entities named by the most companies with `relations`, a company and its "
                 "subsidiaries or products counted together. For 'which companies are named as "
                 "partners by the most filers'.",
    "text": "No graph template: the answer is wording, numbers or details in the filing text "
            "(what a company says in a section, amounts, dates, descriptions).",
    "cypher": "A graph question no template above can express (counts with conditions, "
              "'in every year', other combinations).",
}

ROUTE_PROMPT = """You route questions about a knowledge graph and the text of 10-K filings of
130 US tech companies (fiscal years 2015-2024). Facts are stated by the filing company (the
subject): "we compete with Google" is (filer)-[COMPETES_WITH]->(Google).

Templates:
{templates}

Relations:
{relations}

Answer with one JSON object with these keys (leave out or null what the template does not use):
  "template": one template name from the list above
  "entities": names from the question the template is about, as written; several = any of them
  "entity_type": "Company", "Product", "Segment" or "Geography"
  "exclude": names whose facts must be ABSENT (only for "but not" questions)
  "relations": relation names asked about; "second_relations": the second set (named_by_both, then_later)
  "topic": a short topic or place for topic templates or a topic filter ("AI", "China", "cybersecurity breach")
  "alternatives": up to 4 other wordings filings use for the SAME topic, never broader ("artificial intelligence" for "AI")
  "topic_kind": "risk", "theme" or "any"
  "year_from", "year_to": fiscal years, only if the question limits them
  "sections": 10-K items if the question names them: "item_1" Business, "item_1A" Risk Factors, "item_7" MD&A, "item_7A" Market Risk
  "search": a short phrase describing what to look for in the filing text

Examples:
"Which companies name CrowdStrike as a competitor?" ->
{{"template": "named_by", "entities": ["CrowdStrike"], "entity_type": "Company", "relations": ["COMPETES_WITH"], "search": "CrowdStrike competitor"}}
"What China-related risks do Palo Alto Networks' competitors mention?" ->
{{"template": "neighbor_topic", "entities": ["Palo Alto Networks"], "entity_type": "Company", "relations": ["COMPETES_WITH"], "topic": "China", "topic_kind": "risk", "search": "China risks"}}
"How did EPAM describe the risks of its operations in Ukraine from 2015 to 2024?" ->
{{"template": "facts_of", "entities": ["EPAM"], "entity_type": "Company", "relations": ["FACES_RISK"], "topic": "Ukraine", "topic_kind": "risk", "year_from": 2015, "year_to": 2024, "search": "operations in Ukraine risks"}}
"What does Veeva say about interest-rate risk in Item 7A of its FY2024 10-K?" ->
{{"template": "text", "entities": ["Veeva"], "entity_type": "Company", "year_from": 2024, "year_to": 2024, "sections": ["item_7A"], "search": "interest rate risk"}}"""


# --------------------------------------------------------------------------------------
# Route data
# --------------------------------------------------------------------------------------
class Reading(BaseModel):
    """The LLM's reading of a question, checked field by field (unknown values are refused)."""
    template: Literal[tuple(TEMPLATES)]
    entities: list[str] = []
    entity_type: Optional[Literal[LINKED_TYPES]] = None
    exclude: list[str] = []
    relations: list[Literal[tuple(RELATION_TYPES)]] = []
    second_relations: list[Literal[tuple(RELATION_TYPES)]] = []
    topic: Optional[str] = None
    alternatives: list[str] = []
    topic_kind: Literal["risk", "theme", "any"] = "any"
    year_from: Optional[int] = None
    year_to: Optional[int] = None
    sections: list[Literal[SECTIONS]] = []
    search: Optional[str] = None

    @field_validator("entities", "exclude", "relations", "second_relations", "alternatives",
                     "sections", mode="before")
    @classmethod
    def _as_list(cls, value):
        """The model sometimes writes null for an empty list or a bare string for a list of one."""
        if value is None:
            return []
        return [value] if isinstance(value, str) else value

    @field_validator("topic_kind", mode="before")
    @classmethod
    def _kind(cls, value):
        """A missing topic kind means any kind."""
        return value or "any"


@dataclass
class LinkedEntity:
    """One name from the question and the graph node it was linked to (if any).

    `method` says how it was found: ticker, alias, entity_map, geography, vector or none.
    `candidates` lists near misses when a vector lookup was too unsure to accept, so a person
    can see what almost matched.
    """
    text: str
    type: str | None
    id: str | None = None
    name: str | None = None
    label: str | None = None
    ticker: str | None = None
    method: str = "none"
    score: float | None = None
    candidates: list[str] = field(default_factory=list)

    @property
    def linked(self) -> bool:
        """True if the name points at a graph node."""
        return self.id is not None


@dataclass
class Route:
    """Everything retrieval needs to know about a question: the reading plus linked names.

    `entities` / `exclude`: the linked names of the reading's lists. `warnings`: names that
    could not be linked, readings that could not be used. `tokens`: (input, output, from
    cache) of the routing call. The `qtype` is the template name, shown by the API.
    """
    question: str
    reading: Reading
    entities: list[LinkedEntity]
    exclude: list[LinkedEntity]
    warnings: list[str]
    tokens: tuple[int, int, bool] = (0, 0, False)

    @property
    def qtype(self) -> str:
        """The template the question was routed to."""
        return self.reading.template

    @property
    def tickers(self) -> list[str]:
        """Tickers of the corpus companies among the question's entities, each once."""
        return list(dict.fromkeys(e.ticker for e in self.entities if e.ticker and e.label == "Company"))

    @property
    def search_text(self) -> str:
        """What passage search embeds: the reading's search phrase, else the topic, else the question."""
        return self.reading.search or self.reading.topic or self.question


# --------------------------------------------------------------------------------------
# Linking names to graph nodes
# --------------------------------------------------------------------------------------
class Linker:
    """Finds the graph node for a name, trying exact tables first and the vector index last.

    Order for companies and products: ticker in capitals ("PANW") -> corpus-company alias
    table -> entity map (the output of entity resolution) -> nearest entity name in the
    `entity` vector index. Places go through the geography aliases first. Each table is
    loaded once per Linker.
    """

    @cached_property
    def corpus_nodes(self) -> dict[str, tuple[str, str]]:
        """Ticker -> (node id, name) of every corpus company's structural node in Neo4j."""
        rows = shared_graph_store().structured_query(
            "MATCH (c:Company) WHERE c.ticker IS NOT NULL RETURN c.ticker AS t, c.id AS id, c.name AS name")
        return {r["t"]: (r["id"], r["name"]) for r in rows}

    @cached_property
    def aliases(self) -> dict[str, str]:
        """Rule key of each corpus-company alias -> ticker ("palo alto networks" -> "PANW")."""
        return alias_keys()

    @cached_property
    def entity_map(self) -> dict[str, tuple[str, str, str, str, str]]:
        """Spelling key -> (entity id, canonical name, type, ticker, map key), from entity resolution."""
        return load_entity_map()

    def _corpus(self, e: LinkedEntity, ticker: str, method: str) -> LinkedEntity:
        """Fill `e` with the structural node of the corpus company `ticker`."""
        e.id, e.name = self.corpus_nodes[ticker]
        e.label, e.ticker, e.method = "Company", ticker, method
        return e

    def link(self, text: str, type_: str | None = None) -> LinkedEntity:
        """Link one name from a question to a graph node; return it unlinked if nothing fits.

        `type_` is the entity type the question suggests (Company, Product, Geography, ...).
        """
        e = LinkedEntity(text, type_)
        key = rule_key(text)
        if type_ == "Geography":
            gid = entity_id("Geography", geography_name(text), "")
            if self._exists(gid):
                e.id, e.name, e.label, e.method = gid, geography_name(text), "Geography", "geography"
                return e
            return self._vector(e)
        t = text.strip()
        if t in self.corpus_nodes and (type_ == "Company" or t not in WORD_TICKERS):  # a ticker in capitals
            return self._corpus(e, t, "ticker")
        if key in self.aliases and self.aliases[key] in self.corpus_nodes and type_ != "Product":
            return self._corpus(e, self.aliases[key], "alias")
        hit = self.entity_map.get(key)
        if hit:
            eid, name, label, ticker, map_key = hit
            if ticker and type_ == "Product":                      # e.g. the app "Facebook" of Meta
                eid, label, ticker = corpus_product_id(map_key), "Product", None
            elif ticker and ticker in self.corpus_nodes:
                return self._corpus(e, ticker, "entity_map")
            if self._exists(eid):
                e.id, e.name, e.label, e.ticker, e.method = eid, name, label, ticker or None, "entity_map"
                return e
        return self._vector(e)

    def _vector(self, e: LinkedEntity) -> LinkedEntity:
        """Fallback: the nearest entity name by meaning, accepted only if clearly the best.

        Accepted when the best score is at least VECTOR_MIN_SCORE and leads the runner-up by
        VECTOR_MIN_LEAD; otherwise the top names are kept in `candidates` and `e` stays unlinked.
        """
        label = e.type if e.type in LINKED_TYPES else None
        hits = nearest(e.text, k=3, label=label)
        if not hits:
            return e
        best = hits[0]
        lead = best["score"] - (hits[1]["score"] if len(hits) > 1 else 0.0)
        if best["score"] >= VECTOR_MIN_SCORE and lead >= VECTOR_MIN_LEAD:
            e.id, e.name, e.label, e.method, e.score = best["id"], best["name"], best["label"], "vector", best["score"]
            e.ticker = next((t for t, (nid, _) in self.corpus_nodes.items() if nid == best["id"]), None)
        else:
            e.candidates = [f"{h['name']} ({h['score']:.3f})" for h in hits]
        return e

    def _exists(self, node_id: str) -> bool:
        """True if a node with this id is in the graph (a name may be mapped but not loaded)."""
        return bool(shared_graph_store().structured_query(
            "MATCH (n:__Node__ {id: $id}) RETURN 1 LIMIT 1", param_map={"id": node_id}))


# --------------------------------------------------------------------------------------
# Routing a question
# --------------------------------------------------------------------------------------
def system_prompt() -> str:
    """The routing instructions with the template and relation lists filled in."""
    templates = "\n".join(f"- {name}: {desc}" for name, desc in TEMPLATES.items())
    relations = "\n".join(f"- {name}: {desc}" for name, desc in RELATION_TYPES.items())
    return ROUTE_PROMPT.format(templates=templates, relations=relations)


def _link_all(names: list[str], type_: str | None, linker: Linker, warnings: list[str]) -> list[LinkedEntity]:
    """Link each name; add a warning for every name that reaches no graph node."""
    linked = [linker.link(n, type_) for n in names]
    for e in linked:
        if not e.linked:
            near = f" (closest: {', '.join(e.candidates)})" if e.candidates else ""
            warnings.append(f"'{e.text}' is not linked to a graph node{near}")
    return linked


def understand(question: str, backend: str | None = None, linker: Linker | None = None) -> Route:
    """Route a question with the LLM and link its names; the entry point retrieval uses.

    The routing call is cached per question, backend, model and prompt. A reply that is not
    a valid reading is dropped from the cache (so asking again gets a fresh one) and the
    question is routed to "text" (passages only), with a warning.
    """
    from sec10k.extract.llm_extract import call_cached, drop_cached
    from sec10k.llm.providers import get_llm

    llm, system, prompt = get_llm(backend), system_prompt(), f"Question: {question.strip()}"
    res = call_cached(llm, system, prompt, MAX_ROUTE_TOKENS, temperature=ROUTE_TEMPERATURE)
    warnings: list[str] = []
    try:
        reading = Reading.model_validate(res.data if isinstance(res.data, dict) else {})
    except ValidationError as exc:
        drop_cached(llm, system, prompt, temperature=ROUTE_TEMPERATURE)
        reading = Reading(template="text")
        warnings.append(f"the routing reply was not a valid reading ({exc.error_count()} errors); "
                        "answering from filing passages only")
    linker = linker or Linker()
    entities = _link_all(reading.entities, reading.entity_type, linker, warnings)
    exclude = _link_all(reading.exclude, reading.entity_type, linker, warnings)
    r = res.response
    return Route(question, reading, entities, exclude, warnings, (r.input_tokens, r.output_tokens, res.cached))


def show(route: Route) -> str:
    """A readable summary of a route, for the command line."""
    lines = [f"template: {route.qtype}", f"reading: {route.reading.model_dump_json(exclude_defaults=True)}"]
    for e in route.entities + route.exclude:
        lines.append(f"  {e.text!r} -> {e.name or '-'} [{e.label or '-'}] via {e.method}")
    lines += [f"  warning: {w}" for w in route.warnings]
    return "\n".join(lines)


def main() -> None:
    """Route a question (or link one name) from the command line and print the result."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("question", nargs="?")
    ap.add_argument("--backend")
    ap.add_argument("--link", help="only link this name")
    ap.add_argument("--type", help="entity type for --link")
    a = ap.parse_args()
    if a.link:
        print(json.dumps(Linker().link(a.link, a.type).__dict__, indent=2, default=str))
    else:
        print(show(understand(a.question, a.backend)))


if __name__ == "__main__":
    main()
