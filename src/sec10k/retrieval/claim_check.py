"""Free checks of an answer against its own sources: no LLM call, run on every answer.

What it does: splits an answer into statements (lines, bullet points, table rows), reads the
source keys each one cites ([G3], 【G1‑G11】, [Y1]–[Y7], ...), and flags statements that their
sources cannot back up:
  - `missing_key`: the statement cites a key that is not among the sources;
  - `company_not_in_sources`: it names a corpus company that no source mentions (by name or
    ticker);
  - `cited_elsewhere`: it names a company that its cited sources do not mention, though
    another source does (true, but cited wrongly);
  - `word_not_in_sources`: it uses a word of the question's topic that its sources never
    contain, a sign that the model took the question's wording instead of the sources'
    ("semiconductor suppliers" asked, only "hardware component suppliers" found). Only topic
    words are checked: topics are matched loosely by meaning, relations exactly;
  - `uncited`: it names a company or a fiscal year but cites nothing (least severe; listed last).
Uncited statements are checked against all sources, since they claim to summarise them.

Why it is needed: the hybrid answerer (`answer.py`) is told to use only its sources and to
cite every claim, but the model does not always do so. These checks catch the mechanical
kinds of error for free and show them next to the answer. They cannot judge meaning (who
stated what, whether a source really supports a sentence); that is the job of an LLM judge
such as RAGAS faithfulness, planned with the evaluation phase.

Run from the project root, on a saved output of the benchmark runner:
    .venv/bin/python -m sec10k.retrieval.claim_check path/to/Q2.txt
"""

from __future__ import annotations

import argparse
import re
from dataclasses import dataclass, field
from functools import lru_cache

from sec10k.config import load_companies
from sec10k.retrieval.query import WORD_TICKERS

# Words of a question that say nothing about its content.
STOPWORDS = {
    "a", "an", "the", "of", "on", "in", "to", "for", "and", "or", "by", "with", "as", "at",
    "its", "their", "our", "is", "are", "was", "be", "been", "has", "have", "how", "what",
    "which", "when", "who", "whom", "why", "do", "does", "did", "that", "this", "these", "it",
    "from", "but", "also", "most", "more", "many", "any", "all", "each", "other", "them",
    "they", "company", "companies", "consider", "describe", "describing", "mention", "name",
    "named", "start", "started", "change", "changed", "between", "since", "until", "use",
    "related", "risk", "risks", "theme", "themes",
}
SEVERITY = ["missing_key", "company_not_in_sources", "word_not_in_sources", "cited_elsewhere", "uncited"]
# Suffixes dropped from company names to get the form answers use ("Palo Alto Networks").
NAME_SUFFIXES = {"inc", "corp", "corporation", "co", "holdings", "holding", "ltd", "plc",
                 "nv", "n.v", "group", "the", "incorporated", "limited", "company", "sa"}
MIN_STATEMENT_CHARS = 25   # shorter lines (headings, "Summary") are not statements

# A citation: one or more keys inside [ ] or 【 】, e.g. [G1], [ G1 ], 【G1‑G11】, [G1, P2].
_CITE = re.compile(r"[\[【]\s*​?\s*([GYPC]\d+(?:\s*[-–‑,]\s*​?[GYPC]?\d+)*)\s*[\]】]")
# Two bracketed keys joined by a dash, "[G1]–[G9]": merged into one range before parsing.
_JOINED = re.compile(r"([GYPC]\d+)\s*[\]】]\s*[-–‑]\s*[\[【]\s*([GYPC]\d+)")
_YEAR = re.compile(r"\b(?:FY\s?)?(20[12]\d)\b")
# A statement saying something is absent ("the sources do not mention semiconductors") is
# not an echo of the question, so the word check skips it.
_NEGATED = re.compile(r"\b(not|no|none|never|neither|nor|without)\b|n't\b", re.I)


@dataclass
class Finding:
    """One problem found: its kind (see the module doc), the statement, and what is wrong."""
    kind: str
    statement: str
    detail: str


@dataclass
class Statement:
    """One line of the answer that makes a claim, with the source keys it cites."""
    text: str
    keys: list[str] = field(default_factory=list)


def _expand(spec: str) -> list[str]:
    """Source keys in one citation: "G1‑G3, P2" -> ["G1", "G2", "G3", "P2"].

    A range across two kinds of source ("G9–P2") has no keys in between, so it counts as its
    two ends: ["G9", "P2"].
    """
    keys: list[str] = []
    for part in re.split(r"\s*,\s*", spec.replace("​", "")):
        m = re.fullmatch(r"([GYPC])(\d+)\s*[-–‑]\s*([GYPC]?)(\d+)", part)
        if m and m.group(3) and m.group(3) != m.group(1):  # "G9–P2" spans two kinds: its two ends
            keys += [f"{m.group(1)}{m.group(2)}", f"{m.group(3)}{m.group(4)}"]
        elif m:
            keys += [f"{m.group(1)}{n}" for n in range(int(m.group(2)), int(m.group(4)) + 1)]
        elif part:
            keys.append(part)
    return keys


def statements(answer: str) -> list[Statement]:
    """The answer's claim-making lines with their cited keys.

    Lines are the unit: one bullet point, one table row, or one paragraph line. Table header
    and separator rows, headings and very short lines are skipped. A citation anywhere in a
    line counts for the whole line.
    """
    out = []
    for line in answer.splitlines():
        text = line.strip()
        if (len(text) < MIN_STATEMENT_CHARS or text.startswith("#") or re.fullmatch(r"[|\s:-]+", text)
                or re.fullmatch(r"\*\*[^*]+\*\*:?", text)):
            continue
        if text.startswith("|") and not _CITE.search(text) and not re.search(r"\d", text):
            continue  # a table header row
        merged = _JOINED.sub(r"\1–\2", text)
        keys = [k for m in _CITE.finditer(merged) for k in _expand(m.group(1))]
        out.append(Statement(text, list(dict.fromkeys(keys))))
    return out


@lru_cache(maxsize=1)
def _companies() -> list[tuple[str, str, re.Pattern]]:
    """Corpus companies as (ticker, short name, pattern finding the short name in text).

    The short name drops legal suffixes ("PALO ALTO NETWORKS INC" -> "Palo Alto Networks")
    and is matched case-sensitively in title case or capitals, so "Box" the company is found
    but "box" the word is not.
    """
    out = []
    for _, r in load_companies().iterrows():
        words = [w for w in re.split(r"[\s,]+", str(r["name"])) if w]
        while words and words[-1].lower().strip(".") in NAME_SUFFIXES:
            words.pop()
        short = " ".join(words).strip(" ,.")
        if not short:
            continue
        forms = {short, short.title(), short.upper()}
        pat = re.compile(r"\b(?:" + "|".join(re.escape(f) for f in sorted(forms)) + r")\b")
        out.append((r["ticker"], short, pat))
    return out


def company_pattern(ticker: str) -> re.Pattern | None:
    """The pattern finding a corpus company's short name in text ("CrowdStrike" for CRWD), or None.

    Shared with the answerer, which uses it to keep only passages that name a company.
    """
    return next((pat for t, _, pat in _companies() if t == ticker), None)


def _mentions_company(text: str, ticker: str, short: str) -> bool:
    """True if a source text names the company, by name (whole words, any case) or ticker.

    Tickers that are also words ("U" in "U.S.", "AI", "NOW") count only where sources write
    tickers: a citation ("U FY2024, Item 1 …") or a "stated by" list ("stated by MSFT, U",
    "stated by 3 companies (ADBE, AI, NOW)"). Matched anywhere, they would make those
    companies look mentioned in almost every source.
    """
    if re.search(rf"(?<!\w){re.escape(short)}(?!\w)", text, re.I):  # whole words: "Box" is not in "toolbox"
        return True
    t = re.escape(ticker)
    if ticker in WORD_TICKERS:
        return re.search(rf"(?<![\w.]){t} FY\d|stated by (?:\d+ companies \()?(?:[A-Z][A-Z.]*, )*{t}(?![\w.])",
                         text) is not None
    return re.search(rf"(?<![A-Za-z]){t}(?![A-Za-z])", text) is not None


def topic_words(phrases: list[str]) -> list[str]:
    """Content words of the plan's topic phrases and their alternative wordings (lower case,
    common words dropped), e.g. ["small number of semiconductor suppliers"] ->
    ["number", "semiconductor", "small", "suppliers"]."""
    words = {w.lower() for p in phrases for w in re.findall(r"[A-Za-z][A-Za-z0-9]+", p)}
    return sorted(w for w in words if w not in STOPWORDS and len(w) > 2)


def _contains_word(text: str, word: str) -> bool:
    """True if `text` has a word starting with `word` ("semiconductor" also finds
    "semiconductors"), case ignored."""
    return re.search(rf"\b{re.escape(word)}", text, re.I) is not None


def check(answer: str, sources: dict[str, str], topics: list[str]) -> list[Finding]:
    """All findings for one answer, most severe kind first.

    `sources`: source key -> the source text given to the answer model (graph fact lines,
    year lines, computed rows, passages). The block titles and the graph header are not
    included: the header repeats the question's wording ("pattern: ?x FACES_RISK small number
    of semiconductor suppliers"), so it would hide exactly the echo this module looks for.
    `topics`: the plan's topic phrases and their alternatives (see `plan_topics`).
    Underscores count as spaces, so "HAS_SUPPLIER" contains the word "supplier".
    """
    findings: list[Finding] = []
    qwords = topic_words(topics)
    sources = {k: v.replace("_", " ") for k, v in sources.items()}
    all_text = "\n".join(sources.values())
    for st in statements(answer):
        missing = [k for k in st.keys if k not in sources]
        if missing:
            findings.append(Finding("missing_key", st.text, f"cites {', '.join(missing)}, not among the sources"))
        known = [k for k in st.keys if k in sources]
        cited = "\n".join(sources[k] for k in known) if known else all_text
        named = [(t, s) for t, s, pat in _companies()
                 if pat.search(st.text) or f"({t})" in st.text]
        for ticker, short in named:
            if _mentions_company(cited, ticker, short):
                continue
            elsewhere = [k for k, v in sources.items() if k not in known and _mentions_company(v, ticker, short)]
            if elsewhere:
                findings.append(Finding("cited_elsewhere", st.text,
                                        f"names {short} ({ticker}); its cited sources do not mention it, "
                                        f"{', '.join(elsewhere[:3])} do"))
            else:
                findings.append(Finding("company_not_in_sources", st.text,
                                        f"names {short} ({ticker}), which no source mentions"))
        echoed = [] if _NEGATED.search(st.text) else \
            [w for w in qwords if _contains_word(st.text, w) and not _contains_word(cited, w)]
        if echoed:
            where = "its cited sources never use it" if known else "no source uses it"
            findings.append(Finding("word_not_in_sources", st.text,
                                    f"uses {', '.join(repr(w) for w in echoed)} from the question's topic; "
                                    f"{where}"))
        if not st.keys and (named or _YEAR.search(st.text)):
            findings.append(Finding("uncited", st.text, "names a company or a year but cites no source"))
    return sorted(findings, key=lambda f: SEVERITY.index(f.kind))


def plan_topics(plan) -> list[str]:
    """The topic phrases of a query plan (risk/theme names kept as text) and their
    alternative wordings, the input `check` needs."""
    return [w for e in plan.entities if e.method == "topic" for w in (e.text, *e.alternatives)]


def summary(findings: list[Finding]) -> str:
    """One line counting the findings per kind, e.g. "word_not_in_sources 2, uncited 3"."""
    counts = {k: sum(f.kind == k for f in findings) for k in SEVERITY}
    return ", ".join(f"{k} {n}" for k, n in counts.items() if n) or "no problems found"


def show(findings: list[Finding], uncited_examples: int = 2) -> str:
    """The findings as short lines, for printing under an answer. Uncited statements, the
    least severe and often many (an uncited table), are shown as a count plus a few examples."""
    if not findings:
        return "Claim check: no problems found"
    lines = [f"Claim check: {summary(findings)}"]
    uncited = [f for f in findings if f.kind == "uncited"]
    for f in [f for f in findings if f.kind != "uncited"] + uncited[:uncited_examples]:
        lines.append(f"  [{f.kind}] {f.detail}\n      \"{f.statement[:140]}{'…' if len(f.statement) > 140 else ''}\"")
    if len(uncited) > uncited_examples:
        lines.append(f"  … {len(uncited) - uncited_examples} more uncited statements")
    return "\n".join(lines)


def _read_saved(path: str) -> tuple[str, str, dict[str, str], list[str]]:
    """Question, answer, sources and topic phrases from a saved benchmark output (the
    runner's file format: the printed answer, then '==== FULL SOURCES ====' with
    '[KEY] (kind)' blocks, then '==== PLAN ====' with the plan's repr)."""
    raw = open(path, encoding="utf-8").read()
    head, rest = raw.split("==== FULL SOURCES ====", 1)
    rest, plan = rest.split("==== PLAN ====", 1)
    topics = []
    for ent in plan.split("LinkedEntity(")[1:]:  # one entity's repr per piece
        m = re.match(r"text='([^']*)'", ent)
        alt = re.search(r"alternatives=\[([^\]]*)\]", ent)
        if m and "method='topic'" in ent:
            topics += [m.group(1)] + (re.findall(r"'([^']*)'", alt.group(1)) if alt else [])
    question = head.splitlines()[0][3:]
    answer = head.split("\n\n", 1)[1].split("\nRoute:")[0].strip()
    sources = {m.group(1): m.group(2).strip()
               for m in re.finditer(r"^\[([GYPC]\d+)\] \([a-z_]+\)\n(.*?)(?=^\[[GYPC]\d+\] \(|\Z)",
                                    rest, re.S | re.M)}
    return question, answer, sources, topics


def main() -> None:
    """Check saved benchmark answers from the command line and print the findings."""
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+", help="saved outputs of the benchmark runner")
    for path in ap.parse_args().files:
        question, answer, sources, topics = _read_saved(path)
        print(f"== {path.rsplit('/', 1)[-1]}: {question} (topics: {topics})\n"
              f"{show(check(answer, sources, topics))}\n")


if __name__ == "__main__":
    main()
