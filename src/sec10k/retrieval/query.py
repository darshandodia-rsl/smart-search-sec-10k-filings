"""Query understanding: turns a question into a checked query plan that retrieval can act on.

What it does: takes the structured reading of a question (entities, pattern steps, years,
sections, question type, topic) and makes it safe to use:
  - links every entity name to a real graph node (`Linker`), using the same name rules as
    entity resolution, so "Palo Alto Networks", "PANW" and "Palo Alto Networks Inc" all reach
    the node the facts hang on;
  - checks every pattern step `(subject, relation, object)` against the graph schema
    (`VALIDATION_SCHEMA`) and drops what the graph cannot hold;
  - checks years, sections and the question type.
The result is a `QueryPlan`.

Why it is needed: retrieval (filtered vector search, Cypher templates) needs exact node ids,
fiscal years and relation names. Questions use loose wording. This module is the bridge, and
it is the one place that decides which graph nodes a question is about. Nothing here lets
a model choose node ids: names are always looked up in our own tables and index.

Pattern steps: a small graph pattern, one triple per step, with "?x"-style variables for the
unknowns. "Which companies name CrowdStrike as a competitor?" is
    [("?x", COMPETES_WITH, "CrowdStrike")]
The filer is always the subject of a company fact, so the direction is part of the step.
A step may allow several relations ("partner, supplier or platform").

Run from the project root:
    .venv/bin/python -m sec10k.retrieval.query --link "Palo Alto" [--type Company]
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass, field
from functools import cached_property

import csv

from sec10k.config import GEOGRAPHY_ALIASES
from sec10k.graph.entity_embed import nearest
from sec10k.graph.facts import entity_id, geography_name, load_entity_map
from sec10k.graph.schema import ENTITY_TYPES, RELATION_TYPES, VALIDATION_SCHEMA
from sec10k.graph.store import shared_graph_store
from sec10k.resolve.keys import corpus_product_id, rule_key
from sec10k.resolve.names import alias_keys

FIRST_YEAR, LAST_YEAR = 2015, 2024            # fiscal years in the corpus
SECTIONS = ("item_1", "item_1A", "item_7", "item_7A")
QTYPES = ("relationship", "multi_hop", "cross_company", "change_over_time", "descriptive")

# Types linked to graph nodes. Risk and Theme names are topics: retrieval matches them to
# risk/theme clusters by meaning instead of linking one node.
LINKED_TYPES = ("Company", "Product", "Segment", "Geography")
TOPIC_TYPES = ("Risk", "Theme")

# Vector fallback: accept the nearest entity name only if it is close enough AND clearly
# ahead of the next candidate (plain cosine similarity). bge gives even unrelated short names
# ~0.6, so the lead over the runner-up separates right from wrong matches better than the
# score alone.
VECTOR_MIN_SCORE = 0.70
VECTOR_MIN_LEAD = 0.10
# Corpus tickers that are also ordinary words. Written alone they link to the company only
# when the question marks them as a Company: "AI" in a step is usually the topic, not C3.ai.
WORD_TICKERS = {"AI", "NOW", "S", "U", "YOU", "NET", "PATH"}


# --------------------------------------------------------------------------------------
# Plan data
# --------------------------------------------------------------------------------------
@dataclass
class LinkedEntity:
    """One name from the question and the graph node it was linked to (if any).

    `method` says how it was found: ticker, alias, entity_map, geography, vector, topic
    (a Risk/Theme kept as text) or none. `candidates` lists near misses when a vector
    lookup was too unsure to accept, so a person can see what almost matched.
    `alternatives`: for a topic, other wordings filings use for the same thing ("AI" ->
    "artificial intelligence"), so graph retrieval also finds risk names worded that way.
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
    alternatives: list[str] = field(default_factory=list)

    @property
    def linked(self) -> bool:
        """True if the name points at a graph node."""
        return self.id is not None


@dataclass
class Step:
    """One triple of the question's graph pattern.

    `subject` / `object` are a variable ("?x"), the text of an entity in the plan, or several
    entity texts joined by ANY_SEP, meaning any of them ("Ingram Micro | TD Synnex | Arrow").
    `relations`: the relation names the step allows (one or more, all valid in the schema).
    `both_ways`: for COMPETES_WITH / PARTNERS_WITH only, the plan could not tell which side
    states it (see `orient_symmetric`), so statements in both directions count as answers.
    """
    subject: str
    relations: list[str]
    object: str
    both_ways: bool = False

    def is_var(self, term: str) -> bool:
        """True if `term` is a variable such as "?x"."""
        return term.startswith("?")


@dataclass
class QueryPlan:
    """Everything retrieval needs to know about a question, checked against the graph.

    `entities`: linked names; `steps`: the graph pattern; `var_types`: the node type each
    variable can have; `year_from` / `year_to`: fiscal-year range (None = all years);
    `compare_years`: the question asks how something changed; `sections`: 10-K items to
    search (empty = all); `qtype`: one of QTYPES, worked out from the steps (`derive_qtype`);
    `rank_by`: a variable whose values are counted by number of companies and ranked ("which
    risks are shared by the most companies"), or None; `unexpressed`: a condition of the
    question the steps cannot express ("in every year 2020-2024"), as the LLM wrote it, or None;
    `topic`: what the question is about in words, for vector search; `warnings`: everything that was dropped or left unlinked.
    """
    question: str
    entities: list[LinkedEntity]
    steps: list[Step]
    var_types: dict[str, list[str]]
    year_from: int | None
    year_to: int | None
    compare_years: bool
    sections: list[str]
    qtype: str
    topic: str
    warnings: list[str]
    rank_by: str | None = None
    unexpressed: str | None = None

    def entity(self, text: str) -> LinkedEntity | None:
        """The linked entity whose question text is `text`, or None."""
        return next((e for e in self.entities if e.text == text), None)

    @property
    def tickers(self) -> list[str]:
        """Tickers of all corpus companies named in the question, on either side of a step.

        Each company once, even when the question names it twice ("Microsoft (MSFT)"): the
        passage search gives a list of several companies a lower per-company cap.
        """
        return list(dict.fromkeys(e.ticker for e in self.entities if e.ticker and e.label == "Company"))

    @property
    def filer_tickers(self) -> list[str]:
        """Corpus companies whose own filings hold the answer: the ones to filter search by.

        A company is a filer when it is the subject of a step, since facts are written from
        the filer's point of view. In "Which companies name CrowdStrike as a competitor?"
        CrowdStrike is the object, so its filings are not where the answer is and the list
        is empty. With no steps, every named corpus company counts.
        """
        if not self.steps:
            return self.tickers
        subjects = {s.subject for s in self.steps}
        return list(dict.fromkeys(e.ticker for e in self.entities
                                  if e.ticker and e.label == "Company" and e.text in subjects))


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
        Risk and Theme names are returned as topics, never linked to one node.
        """
        e = LinkedEntity(text, type_)
        if type_ in TOPIC_TYPES:
            e.method = "topic"
            return e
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
        if key in self.aliases and self.aliases[key] in self.corpus_nodes:
            ticker = self.aliases[key]
            if type_ != "Product":
                return self._corpus(e, ticker, "alias")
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
            ticker = next((t for t, (nid, _) in self.corpus_nodes.items() if nid == best["id"]), None)
            e.ticker = ticker
        else:
            e.candidates = [f"{h['name']} ({h['score']:.3f})" for h in hits]
        return e

    @cached_property
    def _place_pattern(self) -> re.Pattern | None:
        """A regex finding place names the graph knows: Geography node names and their aliases.

        Whole words only and case as written ("China", "EU"), so "US" never matches "us".
        Longest names are tried first, so "Greater China" wins over "China".
        """
        names = {r["name"] for r in shared_graph_store().structured_query(
            "MATCH (g:Geography) RETURN g.name AS name")}
        with GEOGRAPHY_ALIASES.open() as f:
            names |= {r["name"] for r in csv.DictReader(f)}
        names = sorted((n for n in names if n and len(n) >= 2), key=len, reverse=True)
        if not names:
            return None
        return re.compile(r"(?<![\w])(" + "|".join(re.escape(n) for n in names) + r")(?![\w])")

    def places_in(self, text: str) -> list[str]:
        """Place names (as written) that occur inside `text`, e.g. "China" in "China-related risks"."""
        pat = self._place_pattern
        return list(dict.fromkeys(m.group(1) for m in pat.finditer(text))) if pat else []

    def _exists(self, node_id: str) -> bool:
        """True if a node with this id is in the graph (a name may be mapped but not loaded)."""
        return bool(shared_graph_store().structured_query(
            "MATCH (n:__Node__ {id: $id}) RETURN 1 LIMIT 1", param_map={"id": node_id}))


# --------------------------------------------------------------------------------------
# Checking the structured reading
# --------------------------------------------------------------------------------------
def _allowed(subj_types: set[str], rel: str, obj_types: set[str]) -> list[tuple[str, str, str]]:
    """Schema triples for `rel` whose subject and object types are among the given ones."""
    return [t for t in VALIDATION_SCHEMA if t[1] == rel and t[0] in subj_types and t[2] in obj_types]


def check_steps(raw_steps: list[dict], entities: list[LinkedEntity],
                warnings: list[str]) -> tuple[list[Step], dict[str, list[str]]]:
    """Keep only pattern steps the graph can hold; work out the possible type of each variable.

    A relation stays in a step only if some schema triple fits the step's ends (a linked
    entity has its node type; a variable may be any type it can still have). Variables used
    in several steps keep only the types that fit all of them. A step with no relation left
    is dropped. Every drop is recorded in `warnings`.
    """
    all_types = set(ENTITY_TYPES)
    by_text = {e.text: e for e in entities}
    var_types: dict[str, set[str]] = {}

    def types_of(term: str) -> set[str]:
        """The node types a step end can have: a variable's remaining types, a linked node's type,
        either topic type for a risk or theme (both are matched by meaning), else any type."""
        if term.startswith("?"):
            return var_types.setdefault(term, set(all_types))
        if ANY_SEP in term:
            return set().union(*(types_of(p) for p in any_of(term)))
        e = by_text.get(term)
        if e and e.label:
            return {e.label}
        if e and e.method == "topic":
            return set(TOPIC_TYPES)
        if e and e.type in all_types:
            return {e.type}
        return set(all_types)

    # A later step can narrow a variable's types after an earlier step was checked, so the
    # pass repeats until no type changes (types only shrink, so this ends). Warnings come
    # from the last pass only.
    while True:
        before = {v: set(t) for v, t in var_types.items()}
        steps, notes = [], []
        for s in raw_steps:
            subj, obj = str(s.get("subject", "")).strip(), str(s.get("object", "")).strip()
            rels = s.get("relation") or []
            rels = [rels] if isinstance(rels, str) else list(rels)
            unknown = [r for r in rels if r not in RELATION_TYPES]
            if unknown:
                notes.append(f"step {subj} -{unknown}-> {obj}: relation not in schema, dropped")
            kept, subj_fit, obj_fit = [], set(), set()
            for r in (r for r in rels if r in RELATION_TYPES):
                fits = _allowed(types_of(subj), r, types_of(obj))
                if fits:
                    kept.append(r)
                    subj_fit |= {t[0] for t in fits}
                    obj_fit |= {t[2] for t in fits}
                else:
                    notes.append(f"step {subj} -{r}-> {obj}: types do not fit the schema, dropped")
            if not kept:
                notes.append(f"step {subj} -{rels}-> {obj}: no relation fits, step dropped")
                continue
            for term, fit in ((subj, subj_fit), (obj, obj_fit)):
                if term.startswith("?"):
                    var_types[term] &= fit
            steps.append(Step(subj, kept, obj, bool(s.get("both_ways")) and set(kept) <= SYMMETRIC))
        if var_types == before:
            break
    warnings.extend(notes)
    used = {t for s in steps for t in (s.subject, s.object) if t.startswith("?")}
    return steps, {v: sorted(t) for v, t in var_types.items() if v in used}


def derive_qtype(steps: list[Step], compare_years: bool) -> str:
    """The question type, worked out from the plan's structure (rules checked in order).

    no steps -> descriptive; compare_years -> change_over_time; two or more steps ->
    multi_hop; one step with a named subject -> relationship ("Microsoft's competitors");
    one step with a variable subject -> cross_company ("which companies name CrowdStrike").
    Retrieval picks its path by this type, so it must always agree with the steps.
    """
    if not steps:
        return "descriptive"
    if compare_years:
        return "change_over_time"
    if len(steps) > 1:
        return "multi_hop"
    return "cross_company" if steps[0].is_var(steps[0].subject) else "relationship"


# Relations either company may state about the other; matched in both directions by graph
# search, and checked against the plan's "stated_by" (see `orient_symmetric`).
SYMMETRIC = {"COMPETES_WITH", "PARTNERS_WITH"}
# A step end naming several entities, any of which fits ("distributors such as Ingram Micro, TD
# Synnex or Arrow"), is kept as one term with the names joined by ANY_SEP; see `any_of`.
ANY_SEP = " | "


def any_of(term: str) -> list[str]:
    """The entity texts in a step end: several for an "any of these" end, else just the term."""
    return [p for p in term.split(ANY_SEP) if p] if ANY_SEP in term else [term]

# Words that exclude something ("outside the U.S.", "except Microsoft"). Pattern steps can
# only say what must be there, so a question with one of these gets a warning. Short forms
# ("don't", "haven't") count too. "not only"
# and "non-GAAP" exclude nothing and are not matched.
_NEGATION = re.compile(r"\b(outside|except|excluding|other than|not(?!\s+only\b)|never|without|with no)\b"
                       r"|n['’]t\b|\bnon-(?!gaap\b)", re.I)
# An "unexpressed" condition that is only a year limit: "by 2024", "since 2020", "in FY2023",
# "2019-2021". Group 1 is the word before the year, groups 2 / 3 the years.
_YEAR_ONLY = re.compile(
    r"^\s*(by|since|in|from|until|till|through|before|after|as of|during|between)?\s*(?:the\s+)?"
    r"(?:fiscal\s+(?:year\s+)?|fy\s*)?(\d{4})(?:\s*(?:-|–|to|and)\s*(?:fiscal\s+(?:year\s+)?|fy\s*)?(\d{4}))?\s*$",
    re.I)


def year_only_limit(text: str) -> tuple[int | None, int | None] | None:
    """If `text` is only a year limit, its (from, to) fiscal years; otherwise None.

    The query LLM sometimes puts such limits in "unexpressed" although the years filter
    handles them; this lets the plan move them there instead of sending the question to
    text-to-Cypher. "by 2024" -> (None, 2024), "since 2020" -> (2020, None), "in 2023" ->
    (2023, 2023), "2019-2021" and "between 2021 and 2019" -> (2019, 2021). "before" and "after"
    leave the year itself out: "before 2020" -> (None, 2019), "after 2020" -> (2021, None).
    """
    m = _YEAR_ONLY.match(text)
    if not m:
        return None
    word, a, b = (m.group(1) or "").lower(), int(m.group(2)), m.group(3)
    if b:  # "between 2024 and 2019" is the same range as "2019-2024"
        return min(a, int(b)), max(a, int(b))
    if word == "before":
        return None, a - 1
    if word == "after":
        return a + 1, None
    if word in ("by", "until", "till", "through", "as of"):
        return None, a
    if word in ("since", "from"):
        return a, None
    return a, a


def orient_symmetric(raw_steps: list[dict], warnings: list[str]) -> list[dict]:
    """Check the direction of every COMPETES_WITH / PARTNERS_WITH step; steps are never reversed.

    Facts are written from the filer's point of view, so the subject of a step is the
    company making the statement. For these two relations either side may state it, and
    "Palo Alto Networks' competitors" (the ones PANW names) differs from "companies that
    name Palo Alto Networks". Two signals say which side states it: the order the LLM wrote
    the step in (its subject) and its explicit "stated_by" (an end of the step).
    - "stated_by" is the subject: the signals agree, and the step is used as written.
    - "stated_by" is the object: they disagree and either may be wrong, so the step is kept
      as written and marked `both_ways`: statements in either direction count as answers,
      each still labelled with who named whom.
    - "stated_by" missing or unknown: the step is kept as written, with a warning.
    """
    out = []
    for s in raw_steps:
        rels = s.get("relation") or []
        rels = {rels} if isinstance(rels, str) else set(rels)
        subj, obj = str(s.get("subject", "")).strip(), str(s.get("object", "")).strip()
        by = str(s.get("stated_by") or "").strip()
        if rels and rels <= SYMMETRIC:
            if by == obj:
                s = {**s, "both_ways": True}
                warnings.append(f"step {subj} -{sorted(rels)}-> {obj}: direction unclear (written "
                                f"one way, 'stated_by' {by}): statements in both directions are used")
            elif by != subj:
                warnings.append(f"step {subj} -{sorted(rels)}-> {obj}: 'stated_by' "
                                f"{by or 'missing'}, direction kept as written")
        out.append(s)
    return out


def split_places(raw_steps: list[dict], entities: list[LinkedEntity], linker: Linker,
                 warnings: list[str]) -> list[dict]:
    """Turn a risk topic that names a place into risks linked to that place.

    "China-related risks" as one topic would only match risks whose names mention China.
    The graph says more: a risk CONCERNS a Geography. So in a FACES_RISK step, a risk topic
    whose text contains a place the graph knows becomes a variable, plus one step
    `(?variable, CONCERNS, place)` per place. The model reading the question is asked to do
    this itself, but does not do it reliably, so it is enforced here. When the model did
    write its own step about the topic ("China-related risks" CONCERNS China), the topic is
    renamed to the variable there too and the step, now a duplicate, is dropped; left as it
    was, it would share no variable with the rest of the pattern. A topic used in several
    steps ("which China-related risks do PANW and CRWD both mention") gets one variable and
    one set of place steps, so all those steps stay tied to the same risk.
    """
    by_text = {e.text: e for e in entities}
    renamed: dict[str, str] = {}
    out = []
    for i, s in enumerate(raw_steps):
        s = dict(s)
        rels = s.get("relation") or []
        rels = [rels] if isinstance(rels, str) else list(rels)
        term = str(s.get("object", "")).strip()
        e = by_text.get(term)
        places = linker.places_in(term) if (e and e.method == "topic" and "FACES_RISK" in rels) else []
        out.append(s)
        if not places:
            continue
        if term in renamed:  # the same topic in another step ("both mention"): same variable
            s["object"] = renamed[term]
            continue
        var = f"?risk_place{i}"
        s["object"] = var
        renamed[term] = var
        for place in places:
            if place not in by_text:
                by_text[place] = linker.link(place, "Geography")
                entities.append(by_text[place])
            out.append({"subject": var, "relation": "CONCERNS", "object": place})
        warnings.append(f"topic '{term}' names {', '.join(places)}: matched as risks that CONCERN "
                        f"{', '.join(places)}")
    deduped, seen = [], set()
    for s in out:
        s = {**s, "subject": renamed.get(str(s.get("subject", "")).strip(), s.get("subject")),
             "object": renamed.get(str(s.get("object", "")).strip(), s.get("object"))}
        rels = s.get("relation") or []
        key = (s["subject"], tuple(sorted([rels] if isinstance(rels, str) else rels)), s["object"])
        if key not in seen:
            seen.add(key)
            deduped.append(s)
    return deduped


def _year(value) -> int | None:
    """A fiscal year from the model's output as an int, or None if it is not a year."""
    try:
        y = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return y if 1990 <= y <= 2100 else None


def _alternatives(raw_alt, text: str) -> list[str]:
    """The LLM's other wordings for a topic, cleaned: strings only, no repeats of the topic or
    of each other, at most MAX_ALTERNATIVES. Anything else in the field is ignored."""
    out: list[str] = []
    seen = {text.strip().lower()}
    for a in raw_alt if isinstance(raw_alt, list) else []:
        a = str(a).strip() if isinstance(a, str) else ""
        if a and a.lower() not in seen:
            seen.add(a.lower())
            out.append(a)
    return out[:MAX_ALTERNATIVES]


def _step_type(relations: list[str], side: int) -> str | None:
    """The node type a step's relations imply for one end (0 = subject, 2 = object), or None.

    Used for names the LLM wrote in a step without listing them as entities. When every
    relation allows only risks / themes there ("?x FACES_RISK cybersecurity attacks"), the
    name is a topic; when they allow one type only (CONCERNS -> Geography), it is that type.
    Otherwise the type stays open.
    """
    types = {t[side] for t in VALIDATION_SCHEMA if t[1] in relations}
    if len(types) == 1:
        return next(iter(types))
    if types and types <= set(TOPIC_TYPES):
        return "Risk" if "Risk" in types else next(iter(types))
    return None


def _clean_shapes(raw: dict) -> dict:
    """A copy of the LLM's reading with every key in the shape `build_plan` expects.

    Valid JSON can still have the wrong shape ("years": 2023, "sections": "item_7", a step
    that is a string). Entities and steps that are not objects are left out, `years` that is
    not an object counts as not stated, a single section string becomes a one-item list and a
    `rank_by` that is not a string is ignored, so a malformed reading gives a weaker plan
    instead of a crash. An entity "type" and a step "relation" keep only text values, and
    "compare_years" is true only for true or the word "true" ("false" in quotes is false).
    A step subject or object given as a list of names becomes one ANY_SEP-joined term.
    """
    def objects(v) -> list[dict]:
        """The dict items of a list; anything else gives an empty list."""
        return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []

    def texts(v) -> list[str]:
        """A string as a one-item list, or the string items of a list; anything else gives []."""
        return [v] if isinstance(v, str) else [x for x in v if isinstance(x, str)] if isinstance(v, list) else []

    out = dict(raw)
    out["entities"] = [{**e, "type": e.get("type") if isinstance(e.get("type"), str) else None}
                       for e in objects(raw.get("entities"))]
    def end(v):
        """A step end: a list of names (any of them fits) becomes one ANY_SEP-joined term."""
        names = [x.strip() for x in v if isinstance(x, str) and x.strip()] if isinstance(v, list) else None
        return ANY_SEP.join(dict.fromkeys(names)) if names else v
    out["steps"] = [{**s, "relation": texts(s.get("relation")),
                     "subject": end(s.get("subject")), "object": end(s.get("object"))}
                    for s in objects(raw.get("steps"))]
    cy = raw.get("compare_years")
    out["compare_years"] = cy is True or (isinstance(cy, str) and cy.strip().lower() == "true")
    out["years"] = raw.get("years") if isinstance(raw.get("years"), dict) else {}
    sections = raw.get("sections")
    out["sections"] = texts(sections)
    out["rank_by"] = raw.get("rank_by") if isinstance(raw.get("rank_by"), str) else None
    return out


def build_plan(question: str, raw: dict, linker: Linker | None = None) -> QueryPlan:
    """Turn the structured reading of a question (`raw`, a dict) into a checked QueryPlan.

    `raw` has the keys entities, steps, years {from, to}, compare_years, sections, rank_by and topic
    (the JSON the query-understanding LLM returns). Missing keys mean "not stated". The
    question type is worked out here from the checked steps, not taken from the LLM.
    """
    linker = linker or Linker()
    warnings: list[str] = []
    raw = _clean_shapes(raw)

    entities = []
    for item in raw["entities"]:
        text = str(item.get("text", "")).strip()
        if not text:
            continue
        type_ = item.get("type") if item.get("type") in ENTITY_TYPES else None
        e = linker.link(text, type_)
        if e.method == "topic":
            e.alternatives = _alternatives(item.get("alt"), text)
        if not e.linked and e.method != "topic":
            note = f"; closest: {', '.join(e.candidates)}" if e.candidates else ""
            warnings.append(f"'{text}' not linked to a graph node{note}")
        entities.append(e)
    # Names used in steps but not listed as entities are linked too, with the type their place
    # in the step implies, so a risk named only in a step is still searched as a topic.
    for s in raw["steps"]:
        for side, whole in ((0, s.get("subject")), (2, s.get("object"))):
            for term in any_of(str(whole or "").strip()):
                if term and not term.startswith("?") and term not in {e.text for e in entities}:
                    e = linker.link(term, _step_type(s["relation"], side))
                    if not e.linked and e.method != "topic":
                        note = f"; closest: {', '.join(e.candidates)}" if e.candidates else ""
                        warnings.append(f"'{term}' (named only in a step) not linked to a graph node{note}")
                    entities.append(e)

    raw_steps = orient_symmetric(raw["steps"], warnings)
    raw_steps = split_places(raw_steps, entities, linker, warnings)
    steps, var_types = check_steps(raw_steps, entities, warnings)

    years = raw["years"]
    y_from, y_to = _year(years.get("from")), _year(years.get("to"))
    if y_from and y_to and y_from > y_to:
        y_from, y_to = y_to, y_from
    for name, y in (("from", y_from), ("to", y_to)):
        if y and not FIRST_YEAR <= y <= LAST_YEAR:
            warnings.append(f"year {name} {y} is outside {FIRST_YEAR}-{LAST_YEAR}, clipped")
    if y_from:
        y_from = min(max(y_from, FIRST_YEAR), LAST_YEAR)
    if y_to:
        y_to = min(max(y_to, FIRST_YEAR), LAST_YEAR)

    sections = [s for s in raw["sections"] if s in SECTIONS]
    if len(sections) < len(raw["sections"]):
        warnings.append(f"unknown sections dropped: {[s for s in raw['sections'] if s not in SECTIONS]}")

    compare = bool(raw.get("compare_years"))
    qtype = derive_qtype(steps, compare)
    neg = _NEGATION.search(question)
    if neg:
        warnings.append(f"the question excludes something ('{neg.group(0)}'); the plan cannot "
                        "express exclusions, so results ignore that part")

    rank_by = raw["rank_by"] or None
    if rank_by and rank_by not in var_types:
        warnings.append(f"rank_by {rank_by!r} is not a variable of the steps, ignored")
        rank_by = None

    unexpressed = str(raw.get("unexpressed") or "").strip() or None
    limit = year_only_limit(unexpressed) if unexpressed else None
    if limit:
        # A year limit is the years filter's job, not text-to-Cypher's. Used only when the
        # plan has no years yet; otherwise the plan's own years stand.
        if not (y_from or y_to):
            outside = [y for y in limit if y and not FIRST_YEAR <= y <= LAST_YEAR]
            if outside:
                warnings.append(f"year limit '{unexpressed}' reaches outside {FIRST_YEAR}-{LAST_YEAR}; "
                                f"clipped to the years the corpus has")
            y_from, y_to = (min(max(y, FIRST_YEAR), LAST_YEAR) if y else None for y in limit)
        warnings.append(f"'{unexpressed}' is a year limit: handled by the years filter "
                        f"(years {y_from or '…'}–{y_to or '…'})")
        unexpressed = None
    if unexpressed:
        warnings.append(f"the plan cannot express: {unexpressed}")

    return QueryPlan(question, entities, steps, var_types, y_from, y_to,
                     compare, sections, qtype,
                     str(raw.get("topic") or "").strip(), warnings, rank_by, unexpressed)


# --------------------------------------------------------------------------------------
# Reading the question with an LLM
# --------------------------------------------------------------------------------------
QUERY_PROMPT_VERSION = 9   # change when the prompt changes, so the record shows which one ran
MAX_ALTERNATIVES = 4       # other wordings kept per topic
PLAN_TEMPERATURE = 0.0     # plans are structured output: least randomness, so one question gives one plan
TIMING_SYSTEM = ("You classify one condition from a question about companies' 10-K filings. Answer "
                 "\"yes\" if the condition is only about time: when something started, first appeared "
                 "or ended, or how something changed over the years or before / after a date or event. "
                 "Answer \"no\" for anything else (exclusions, amounts, shares, counts, comparisons "
                 "between companies). Reply with one word: yes or no.")
REASK_SAME_ENDS = 3        # this many steps joining the same two ends trigger one follow-up question
MAX_PARSE_TOKENS = 1000    # answer limit; for gpt-oss this includes its thinking tokens

EXAMPLES = """Example 1
Question: Which companies rely on Google Cloud to host their platforms?
{"entities": [{"text": "Google Cloud", "type": "Company"}],
 "steps": [{"subject": "?x", "relation": "HAS_SUPPLIER", "object": "Google Cloud"}],
 "years": {"from": null, "to": null}, "compare_years": false, "sections": [],
 "rank_by": null, "unexpressed": null, "topic": "hosting on Google Cloud"}

Example 2
Question: How did Okta's focus on artificial intelligence change between 2019 and 2024?
{"entities": [{"text": "Okta", "type": "Company"},
              {"text": "artificial intelligence", "type": "Theme", "alt": ["AI", "machine learning", "generative AI"]}],
 "steps": [{"subject": "Okta", "relation": "FOCUSES_ON", "object": "artificial intelligence"}],
 "years": {"from": 2019, "to": 2024}, "compare_years": true, "sections": [],
 "rank_by": null, "unexpressed": null, "topic": "focus on artificial intelligence"}

Example 3
Question: What does Datadog say about its liquidity in the MD&A of its 2023 10-K?
{"entities": [{"text": "Datadog", "type": "Company"}],
 "steps": [],
 "years": {"from": 2023, "to": 2023}, "compare_years": false, "sections": ["item_7"],
 "rank_by": null, "unexpressed": null, "topic": "liquidity"}

Example 4
Question: Who are Zscaler's competitors?
{"entities": [{"text": "Zscaler", "type": "Company"}],
 "steps": [{"subject": "Zscaler", "relation": "COMPETES_WITH", "object": "?x", "stated_by": "Zscaler"}],
 "years": {"from": null, "to": null}, "compare_years": false, "sections": [],
 "rank_by": null, "unexpressed": null, "topic": "competitors"}

Example 5
Question: Which companies say they partner with Snowflake?
{"entities": [{"text": "Snowflake", "type": "Company"}],
 "steps": [{"subject": "?x", "relation": "PARTNERS_WITH", "object": "Snowflake", "stated_by": "?x"}],
 "years": {"from": null, "to": null}, "compare_years": false, "sections": [],
 "rank_by": null, "unexpressed": null, "topic": "partners"}

Example 6
Question: Which companies sell mainly through distributors such as Arrow or Ingram Micro?
{"entities": [{"text": "Arrow", "type": "Company"}, {"text": "Ingram Micro", "type": "Company"}],
 "steps": [{"subject": "?x", "relation": "HAS_CUSTOMER", "object": ["Arrow", "Ingram Micro"]}],
 "years": {"from": null, "to": null}, "compare_years": false, "sections": [],
 "rank_by": null, "unexpressed": "sell mainly through them", "topic": "sales through distributors"}

Example 7
Question: Which companies compete with Okta but also partner with it or integrate with its products?
{"entities": [{"text": "Okta", "type": "Company"}],
 "steps": [{"subject": "?x", "relation": "COMPETES_WITH", "object": "Okta", "stated_by": "?x"},
           {"subject": "?x", "relation": ["PARTNERS_WITH", "INTEGRATES_WITH"], "object": "Okta"}],
 "years": {"from": null, "to": null}, "compare_years": false, "sections": [],
 "rank_by": null, "unexpressed": null, "topic": "competitors that also partner"}

Example 8
Question: Which companies name Datadog as a partner, and which name it as a competitor?
{"entities": [{"text": "Datadog", "type": "Company"}],
 "steps": [{"subject": "?x", "relation": ["PARTNERS_WITH", "COMPETES_WITH"], "object": "Datadog", "stated_by": "?x"}],
 "years": {"from": null, "to": null}, "compare_years": false, "sections": [],
 "rank_by": null, "unexpressed": null, "topic": "partners and competitors"}"""


def system_prompt() -> str:
    """The instructions for the query-understanding LLM, built from the graph schema.

    Entity types and relation descriptions come straight from `graph/schema.py`, so the
    prompt always offers exactly the relations the graph holds.
    """
    types = "\n".join(f"- {t}: {d}" for t, d in ENTITY_TYPES.items())
    rels = "\n".join(f"- {r}: {d}" for r, d in RELATION_TYPES.items())
    return f"""You turn a question about US tech companies' SEC 10-K filings (fiscal years \
{FIRST_YEAR}-{LAST_YEAR}) into JSON that a search system uses to query a knowledge graph.
Do not answer the question. Only describe what it asks.

Entity types:
{types}

Relations (the subject is always the filing company's side: a 10-K is written from the filer's
point of view, e.g. "we compete with Google" is Filer COMPETES_WITH Google):
{rels}

Return a JSON object with these keys:
- "entities": every company, product, segment, place, risk or theme the question names, as
  {{"text": <name exactly as written in the question>, "type": <entity type>}}. Only names in the
  question; never add names from your own knowledge. For a risk or theme, also give "alt": up
  to 4 other short wordings that 10-K filings commonly use for the same thing (the full form of
  an abbreviation or the reverse, close synonyms), e.g. "AI": ["artificial intelligence",
  "machine learning", "generative AI"]; "generative AI": ["GenAI", "generative artificial
  intelligence", "large language models"]. Never a broader or merely related term: "AI" or
  "machine learning" is not another wording of "generative AI". Leave "alt" out for other
  entity types.
- "steps": the graph pattern the answer follows, as triples {{"subject", "relation", "object"}}.
  Subject and object are an entity "text" from "entities" or a variable such as "?x" for the
  unknown things the question asks about. Use the same variable for the same unknown across
  steps. "relation" is one relation name, or a list of names when the question allows several.
  Steps that share a variable must all hold for the same thing (see examples 7 and 8 for when
  to use one step with a list of relations instead). Subject or object may also be a list of entity texts
  when any of several named things fits ("distributors such as A, B or C": ["A", "B", "C"]);
  names given as examples belong in the steps, not only in "entities". A distributor or
  reseller that sells the filer's products is the filer's customer: HAS_CUSTOMER.
  For a COMPETES_WITH or PARTNERS_WITH step, also give "stated_by": the end of the step (an
  entity text or a variable) whose own 10-K states the relationship. "X's competitors", "who
  does X compete with", "X's partners": X. "Which companies compete with X", "companies that
  name X as a competitor", "who partners with X": the variable. When the question names a risk or theme, use its text
  as that step's object instead of a variable ("companies that see AI as a risk" is
  ?x FACES_RISK AI). A country or region named in the question is always its own Geography
  entity, even inside a phrase like "China-related risks": link a risk to it with CONCERNS and
  a company with OPERATES_IN or LOCATED_IN. Use [] when no relation fits (a question about how something is described
  or explained).
- "years": {{"from": <fiscal year or null>, "to": <fiscal year or null>}}. One year: from = to.
  "since 2020": from 2020, to null. No year mentioned: both null.
- "compare_years": true if the question asks how something changed, a trend, or when something
  started; otherwise false. A year range alone ("since 2020", "from 2018 to 2020") is not a
  comparison.
- "sections": only if the question itself names a part of the 10-K: "item_1" (Business),
  "item_1A" (Risk Factors), "item_7" (MD&A), "item_7A" (market risk). Never infer a section
  from the topic: a question about risks does not name Risk Factors. Otherwise [].
- "rank_by": if the question asks what is most common, shared by the most companies, the top
  items, or how many companies have something, the variable whose values should be counted and
  ranked by number of companies (e.g. "?risk" for "which risks are shared by the most
  companies"). Otherwise null.
- "unexpressed": any condition of the question that the steps, years and rank_by above cannot
  express, in a few words, e.g. "in every year from 2020 to 2024", "more than 5 acquisitions",
  "not named back", "outside the U.S.". Year limits ("by 2024", "since 2020", "in 2023") always
  go in "years" and are never unexpressed. Otherwise null.
- "topic": a short phrase of what the question is about, in plain words.

Answer with the JSON object only, no other text.

{EXAMPLES}"""


@dataclass
class Parsed:
    """The LLM's reading of a question plus the call details (tokens, cache hit)."""
    raw: dict | None
    input_tokens: int
    output_tokens: int
    cached: bool
    backend: str
    model: str
    reask: str | None = None


def same_end_steps(raw: dict) -> list[int]:
    """Indices of the first group of REASK_SAME_ENDS or more steps that join the same two ends.

    Several steps on one pair mean "all of these relations hold for that pair". A question
    like "compete with Microsoft but also partner with it, use it as a supplier, or build on
    its platform" needs competition AND any one of the other three, i.e. two steps, the
    second with a relation list; the planner sometimes writes one step per relation instead
    (all four required). Three or more steps on one pair is that shape, and a true three-way
    "and" is rare, so it is worth one follow-up question.
    """
    groups: dict[tuple[str, str], list[int]] = {}
    for i, s in enumerate(raw.get("steps") or []):
        if isinstance(s, dict):
            ends = tuple(" | ".join(v) if isinstance(v, list) else str(v) for v in (s.get("subject"), s.get("object")))
            groups.setdefault(ends, []).append(i)
    return next((ix for ix in groups.values() if len(ix) >= REASK_SAME_ENDS), [])


def _reask_prompt(question: str, raw: dict, idx: list[int]) -> str:
    """The follow-up for a reading with many steps on one pair: the question, the first reading,
    and what to check. The planner either merges the "any of" relations or keeps its reading."""
    step = raw["steps"][idx[0]]
    nums = ", ".join(str(i + 1) for i in idx)
    return (f"Question: {question.strip()}\n\nYour reading:\n{json.dumps(raw)}\n\n"
            f"Check: steps {nums} all connect {step.get('subject')} and {step.get('object')}, so as "
            f"written ALL of their relations must hold for the same pair. If the question allows ANY "
            f"of some of these relations (\"partners with it or integrates with its products\"), "
            f"merge those into one step with a list of relations, keeping separate only "
            f"the relations that must all hold. If all of them really must hold, return the reading "
            f"unchanged. Answer with the JSON object only.")


def parse(question: str, backend: str | None = None) -> Parsed:
    """Ask the LLM to read `question` and return its JSON reading (cached per question).

    The same question on the same backend, model and prompt is answered from the disk cache
    at no token cost. An answer that is not a JSON object (invalid JSON, or valid JSON such as
    a list) is not kept in the cache, so the next call asks again; `raw` is None in that case.
    A reading with several steps on one pair (`same_end_steps`) gets one follow-up question,
    also cached; `reask` then says what changed.
    """
    from sec10k.extract.llm_extract import call_cached, drop_cached
    from sec10k.llm.providers import get_llm

    llm = get_llm(backend)
    system, prompt = system_prompt(), f"Question: {question.strip()}"
    res = call_cached(llm, system, prompt, MAX_PARSE_TOKENS, temperature=PLAN_TEMPERATURE)
    data = res.data if isinstance(res.data, dict) else None
    if data is None:
        drop_cached(llm, system, prompt, temperature=PLAN_TEMPERATURE)
    r = res.response
    parsed = Parsed(data, r.input_tokens, r.output_tokens, res.cached, r.backend, r.model)
    idx = same_end_steps(data) if data else []
    if idx:
        again = _reask_prompt(question, data, idx)
        res2 = call_cached(llm, system, again, MAX_PARSE_TOKENS, temperature=PLAN_TEMPERATURE)
        r2 = res2.response
        parsed.input_tokens += r2.input_tokens
        parsed.output_tokens += r2.output_tokens
        parsed.cached = parsed.cached and res2.cached
        before = len(data.get("steps") or [])
        if isinstance(res2.data, dict):
            parsed.raw = res2.data
            after = len(res2.data.get("steps") or [])
            parsed.reask = (f"plan re-asked: {len(idx)} steps joined the same two ends; "
                            f"{before} steps became {after}" if after != before else
                            f"plan re-asked: {len(idx)} steps joined the same two ends; kept as all-required")
        else:
            drop_cached(llm, system, again, temperature=PLAN_TEMPERATURE)
            parsed.reask = "plan re-asked: the follow-up was not valid JSON; first reading kept"
    return parsed


def timing_only(condition: str, question: str, backend: str | None = None) -> tuple[bool, int]:
    """Ask the LLM whether an "unexpressed" condition is only about time, and the tokens used.

    "When did they start", "how did it change after the October 2023 war": the plan's year
    summary answers these from facts that already carry fiscal years, while a model-written
    Cypher query for them can quietly compute something else (first filing dates, all risks
    before and after) that the answer then trusts. One short cached call, temperature 0,
    with its own small system prompt, so the main planning prompt and its cached plans stay
    as they are. Anything but a clear "yes" counts as no.
    """
    from sec10k.extract.llm_extract import call_cached
    from sec10k.llm.providers import get_llm

    res = call_cached(get_llm(backend), TIMING_SYSTEM,
                      f"Question: {question.strip()}\nCondition: {condition.strip()}", 200,
                      temperature=PLAN_TEMPERATURE)
    r = res.response
    return r.text.strip().lower().startswith("yes"), 0 if res.cached else r.input_tokens + r.output_tokens


def understand(question: str, backend: str | None = None, linker: Linker | None = None) -> tuple[QueryPlan, Parsed]:
    """Read a question with the LLM and turn the reading into a checked QueryPlan.

    This is the entry point retrieval uses. If the LLM's answer was not valid JSON, the plan
    is a descriptive one (vector search only) with a warning. An "unexpressed" condition that
    is only about time (`timing_only`) is turned into a year-by-year question.
    """
    parsed = parse(question, backend)
    plan = build_plan(question, parsed.raw or {}, linker)
    if parsed.raw is None:
        plan.warnings.insert(0, "the LLM's reading was not valid JSON; falling back to vector search")
    if parsed.reask:
        plan.warnings.append(parsed.reask)
    if plan.unexpressed and plan.steps:
        timing, used = timing_only(plan.unexpressed, question, backend)
        parsed.input_tokens += used  # reported with the plan's tokens
        if timing:
            # Answered by the year summary, not by text-to-Cypher.
            plan.warnings = [w for w in plan.warnings if not w.startswith("the plan cannot express")]
            plan.warnings.append(f"'{plan.unexpressed}' is about time: answered year by year from the "
                                 "graph facts instead of a computed query")
            plan.unexpressed, plan.compare_years = None, True
            plan.qtype = derive_qtype(plan.steps, True)
    return plan, parsed


def show(plan: QueryPlan) -> str:
    """A readable multi-line summary of a plan, for the command line and for checking by hand."""
    rank = f"   rank_by: {plan.rank_by}" if plan.rank_by else ""
    lines = [f"Q: {plan.question}", f"  qtype: {plan.qtype}   topic: {plan.topic!r}{rank}"]
    for e in plan.entities:
        target = f"{e.name} [{e.label}{' ' + e.ticker if e.ticker else ''}]" if e.linked else "-"
        alt = f"  alt: {e.alternatives}" if e.alternatives else ""
        lines.append(f"  entity: {e.text!r} ({e.type}) -> {target}  via {e.method}{alt}")
    for s in plan.steps:
        lines.append(f"  step:   {s.subject}  -{'|'.join(s.relations)}->  {s.object}")
    years = f"{plan.year_from or '…'}–{plan.year_to or '…'}" if (plan.year_from or plan.year_to) else "all"
    lines.append(f"  years: {years}  compare: {plan.compare_years}  sections: {plan.sections or 'all'}"
                 f"  filers: {plan.filer_tickers or '-'}")
    lines += [f"  WARN: {w}" for w in plan.warnings]
    return "\n".join(lines)


def main() -> None:
    """Command line: link one name (`--link`), print the prompt (`--prompt`), or read a question."""
    ap = argparse.ArgumentParser()
    ap.add_argument("question", nargs="?", help="a question to read with the LLM (spends tokens unless cached)")
    ap.add_argument("--backend", help="LLM backend (default: LLM_BACKEND from .env)")
    ap.add_argument("--link", help="only link this name, no LLM")
    ap.add_argument("--type", help="entity type for --link: " + ", ".join(ENTITY_TYPES))
    ap.add_argument("--prompt", action="store_true", help="print the system prompt, no LLM")
    a = ap.parse_args()
    if a.prompt:
        print(system_prompt())
    elif a.link:
        print(Linker().link(a.link, a.type))
    elif a.question:
        plan, p = understand(a.question, a.backend)
        print(show(plan))
        print(f"  tokens: in={p.input_tokens:,} out={p.output_tokens:,}  "
              f"({p.backend}, {p.model}{', cached' if p.cached else ''})")
    else:
        ap.error("give a question, --link NAME or --prompt")


if __name__ == "__main__":
    main()
