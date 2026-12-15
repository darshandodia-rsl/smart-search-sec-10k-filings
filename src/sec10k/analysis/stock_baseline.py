"""Stock LlamaIndex baseline: answer benchmark questions with an out-of-the-box PropertyGraphIndex.

What it does: opens our existing Neo4j graph as a LlamaIndex `PropertyGraphIndex` and asks
each benchmark question through `index.as_query_engine()` with every retrieval setting left
at its default (an `LLMSynonymRetriever` plus a `VectorContextRetriever`, `include_text=True`).
For each question it saves the answer, the context the retrievers handed to the LLM, and the
Groq tokens spent, to `data/benchmark_stock_pg/Q#.txt`.

Only two things are ours, because the project's hard rules require them:
  - the LLM is `ProviderLLM` (Groq gpt-oss-120b through our rate limits, daily budget and
    cache), with the same answer-length limit as the hybrid answerer;
  - the embedding model is our local bge model, the one the entity vector index was built with.

Why it is needed: it measures what the custom retrieval code (`retrieval/query.py`,
`graph_search.py`, `answer.py`) adds over a ready-made library on the same graph and the
same questions. The answers are graded by hand against the expected answers in
`benchmark.md`, like the other benchmark runs.

Run from the project root:
    .venv/bin/python -m sec10k.analysis.stock_baseline [Q1 Q2 ...]     (default: Q1-Q10)
"""

from __future__ import annotations

import argparse
import re
import time
from typing import Any

from llama_index.core import PropertyGraphIndex
from llama_index.core.llms import CompletionResponse
from pydantic import PrivateAttr

from sec10k.config import DATA, ROOT
from sec10k.embeddings import get_embed_model
from sec10k.graph.store import shared_graph_store
from sec10k.llm.llamaindex_adapter import ProviderLLM
from sec10k.llm.providers import BudgetExceeded
from sec10k.retrieval.answer import MAX_ANSWER_TOKENS

OUT_DIR = DATA / "benchmark_stock_pg"
DEFAULT_QUESTIONS = [f"Q{i}" for i in range(1, 11)]


class CountingLLM(ProviderLLM):
    """`ProviderLLM` that also adds up the tokens of the calls it really sends (cache hits are free).

    The stock query engine makes several LLM calls per question (keyword synonyms, then the
    answer), so a per-question total is needed to report what the baseline costs.
    """
    _spent: int = PrivateAttr(default=0)
    _calls: int = PrivateAttr(default=0)

    def complete(self, prompt: str, formatted: bool = False, **kwargs: Any) -> CompletionResponse:
        """Answer through `ProviderLLM`, then count the call and its tokens."""
        out = super().complete(prompt, formatted, **kwargs)
        response, cached = self.last
        self._calls += 1
        if not cached:
            self._spent += response.total_tokens
        return out

    def take_counts(self) -> tuple[int, int]:
        """Return (calls, tokens spent) since the last take, and reset both to zero."""
        counts = (self._calls, self._spent)
        self._calls, self._spent = 0, 0
        return counts


def load_questions() -> dict[str, str]:
    """Read the question table at the top of `benchmark.md` into {"Q1": "Who does ...", ...}.

    The benchmark file is the single list of questions, so the baseline asks exactly what
    the other runs asked.
    """
    questions = {}
    for line in (ROOT / "benchmark.md").read_text().splitlines():
        m = re.match(r"\| (Q\d+) \| (.+?) \| .+ \|$", line)
        if m:
            questions.setdefault(m.group(1), m.group(2))
    return questions


def main() -> None:
    """Ask the chosen questions through the stock query engine and save one file per question."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ids", nargs="*", default=DEFAULT_QUESTIONS, help="question ids, e.g. Q4 Q6")
    args = ap.parse_args()

    questions = load_questions()
    llm = CountingLLM(backend="groq", max_tokens=MAX_ANSWER_TOKENS)
    index = PropertyGraphIndex.from_existing(
        property_graph_store=shared_graph_store(), llm=llm, embed_model=get_embed_model())
    # All retrieval defaults. The answer step does not inherit the index's LLM (it falls back
    # to LlamaIndex's global default, OpenAI), so it is named here too.
    engine = index.as_query_engine(llm=llm)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    total = 0
    for qid in args.ids:
        question = questions[qid]
        start = time.time()
        try:
            response = engine.query(question)
        except BudgetExceeded as exc:
            print(f"{qid}: stopped, Groq daily budget reached ({exc})")
            break
        calls, spent = llm.take_counts()
        total += spent
        context = "\n\n---\n\n".join(n.node.get_content() for n in response.source_nodes)
        (OUT_DIR / f"{qid}.txt").write_text(
            f"# {qid}: {question}\n\n"
            f"LLM calls: {calls}   Groq tokens spent: {spent}   "
            f"retrieved nodes: {len(response.source_nodes)}   seconds: {time.time() - start:.0f}\n\n"
            f"## Answer\n\n{response}\n\n## Context given to the LLM\n\n{context}\n")
        print(f"{qid}: {calls} calls, {spent} tokens, {len(response.source_nodes)} nodes -> {OUT_DIR / (qid + '.txt')}")
    print(f"total Groq tokens spent: {total}")


if __name__ == "__main__":
    main()
