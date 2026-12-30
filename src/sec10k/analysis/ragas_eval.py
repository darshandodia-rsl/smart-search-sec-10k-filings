"""RAGAS evaluation of the hybrid answerer on the 35 benchmark questions (Phase 7c).

Two steps, run separately:
  1. `collect` answers the questions and saves them.
  2. `score` has an LLM judge grade the saved answers with three RAGAS metrics.

What `collect` does: it asks every benchmark question through our own answerer
(`retrieval.answer.answer()`, called in this process) and saves, per question, everything
an LLM judge needs to score the answer: the question, the answer text, the full text of
every source the answer LLM was shown, and the reviewed reference answer. One JSON file per
question goes to `EVAL_DIR` (`data/eval_run1/Q#.json`).

Why it is needed: RAGAS metrics (faithfulness, context recall, answer correctness) replace
hand grading with repeatable scores. Collecting answers is separated from scoring them, so
the answering pipeline (Groq) and the judge run on their own budgets, and a judge can be
re-run on the same saved answers without asking the questions again.

The answerer is called in-process rather than through the `/query` API because the judge
needs each source's full text; `/query` runs the same `answer()` function.

Resumable: a question whose file already exists is skipped (unless `--force`), so a run
stopped by a budget limit continues where it left off. LLM calls inside `answer()` go
through the shared disk cache, so re-asking a question that was asked before costs nothing.

What `score` does: for each saved answer it computes, with Claude Sonnet as the judge:
  - faithfulness: share of the answer's statements that the sources support (catches
    made-up claims);
  - context recall: share of the reference answer's statements that the sources contain
    (did retrieval find what was needed?); needs a reference;
  - answer correctness: F1 between the answer's and the reference's statements (right
    facts, nothing missing, nothing extra); needs a reference.
Each score file also keeps the judge's per-statement verdicts and reasons, so a low score
can be traced to the exact claim behind it.

Answer correctness uses its factuality part only (RAGAS weights [1.0, 0.0]). RAGAS adds 25%
embedding similarity by default, but our bge model reads at most 512 tokens and gives
high cosine similarity to almost any two texts on the same topic, so it would mostly add
noise.

The judge goes through our own provider layer (`call_cached`): every judge prompt is
cached on disk, so a stopped run never pays twice, and the Sonnet schedule (night window,
weekly meter, daytime allowance) is checked before each question by the extraction
router's gate.

Run from the project root:
    .venv/bin/python -m sec10k.analysis.ragas_eval collect [Q1 Q2 ...] [--force]
    .venv/bin/python -m sec10k.analysis.ragas_eval score   [Q1 Q2 ...] [--force]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import time

from pydantic import ValidationError
from ragas.llms.base import InstructorBaseRagasLLM
from ragas.metrics.collections import AnswerCorrectness, ContextRecall, Faithfulness
from ragas.metrics.collections.context_recall.util import ContextRecallInput, ContextRecallOutput

from sec10k.config import EVAL_DIR, EVAL_REFERENCES
from sec10k.extract.llm_extract import _parse_json, call_cached
from sec10k.extraction_pipeline.router import Router
from sec10k.llm.providers import BudgetExceeded, get_llm

ANSWER_BACKEND = "groq"         # backend that answers the questions: the production path, as in the benchmark runs
JUDGE_BACKEND = "claude_cli"    # backend that grades them: Sonnet via `claude -p` (a WORKAROUND, see ProviderJudge)
JUDGE_MAX_TOKENS = 8000         # output allowance per judge call; `claude -p` uses it only for the budget check
SCORES_DIR = EVAL_DIR / "scores"


def load_references() -> list[dict]:
    """Return the 35 benchmark entries (`id`, `question`, `basis`, `reference`) from `eval/references.json`.

    The questions are the ones in `benchmark.md`; `reference` is None for Q1-Q3, which have
    no expected answer, so only reference-free metrics (faithfulness) can score them.
    """
    return json.loads(EVAL_REFERENCES.read_text())


def collect_one(entry: dict) -> dict:
    """Answer one benchmark question and return the record saved for the judge.

    `contexts` holds each source exactly as the answer LLM saw it, prefixed with its key
    ("[G3] ..."), so the judge can check a claim against the same evidence and the record
    can be traced back to a citation in the answer.
    """
    from sec10k.retrieval.answer import answer   # loads the embedding model; kept out of import time

    result = answer(entry["question"], backend=ANSWER_BACKEND)
    return {
        "id": entry["id"],
        "question": entry["question"],
        "basis": entry["basis"],
        "reference": entry["reference"],
        "answer": result.text,
        "contexts": [f"[{s.key}] {s.text}" for s in result.sources],
        "sources": [{"key": s.key, "kind": s.kind} for s in result.sources],
        "template": result.graph.template,
        "route": result.route,
        "tokens": {name: list(t) for name, t in result.tokens.items()},
        "seconds": round(result.seconds, 1),
        "claim_check": [{"kind": f.kind, "statement": f.statement, "detail": f.detail}
                        for f in result.checks],
        "collected_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


def collect(ids: list[str] | None, force: bool = False) -> None:
    """Collect answers for the given question ids (all 35 if None), one file per question.

    Skips questions already saved unless `force`. Stops cleanly at the first budget refusal,
    since every later question would be refused too; re-running continues from there.
    """
    entries = load_references()
    if ids:
        wanted = {i.upper() for i in ids}
        entries = [e for e in entries if e["id"] in wanted]
    EVAL_DIR.mkdir(parents=True, exist_ok=True)

    new_tokens = 0
    for entry in entries:
        path = EVAL_DIR / f"{entry['id']}.json"
        if path.exists() and not force:
            print(f"{entry['id']}: already collected, skipped")
            continue
        try:
            record = collect_one(entry)
        except BudgetExceeded as e:
            print(f"{entry['id']}: stopped, budget refused the call ({e}). Re-run later to continue.")
            break
        path.write_text(json.dumps(record, indent=1, ensure_ascii=False))
        spent = sum(i + o for i, o, cached in record["tokens"].values() if not cached)
        new_tokens += spent
        print(f"{entry['id']}: {record['template']}, {len(record['contexts'])} sources, "
              f"{len(record['answer'])} answer chars, {spent} new tokens, {record['seconds']}s")
    print(f"done: {new_tokens} new {ANSWER_BACKEND} tokens; files in {EVAL_DIR}")


# --------------------------------------------------------------------------------------
# Scoring
# --------------------------------------------------------------------------------------
def _json_objects(text: str) -> list[dict]:
    """Return every top-level JSON object found in `text`, in order.

    Used by `ProviderJudge` when a judge reply holds more than one JSON object (or prose
    around it), so the scores can still be read from the reply already paid for.
    """
    decoder, found, pos = json.JSONDecoder(), [], 0
    while (start := text.find("{", pos)) != -1:
        try:
            obj, end = decoder.raw_decode(text, start)
        except json.JSONDecodeError:
            pos = start + 1
            continue
        if isinstance(obj, dict):
            found.append(obj)
        pos = end
    return found


class ProviderJudge(InstructorBaseRagasLLM):
    """The LLM that RAGAS metrics call as their judge, routed through our own provider layer.

    RAGAS sends a prompt and a Pydantic model describing the JSON it expects; this class
    sends the prompt through `call_cached` (daily budget, rate limits, retries, disk cache)
    and checks the reply against that model. It records every call's tokens so `score` can
    report what a question cost.

    The default backend, Claude Sonnet through `claude -p`, is a WORKAROUND: it spends the
    user's Claude Pro plan instead of a paid judge API, so it may only run inside the Sonnet
    schedule. A production setup would call a judge model's API with its own key.
    """

    def __init__(self, backend: str = JUDGE_BACKEND):
        """Create the judge on the given backend (Sonnet by default)."""
        self.llm = get_llm(backend)
        self.calls: list[tuple[int, int, bool]] = []   # (input tokens, output tokens, from cache)

    def generate(self, prompt, response_model):
        """Ask the judge once and return its reply as an instance of `response_model`."""
        res = call_cached(self.llm, None, prompt, JUDGE_MAX_TOKENS)
        r = res.response
        self.calls.append((r.input_tokens, r.output_tokens, res.cached))
        data = _parse_json(r.text)
        if data is not None:
            return response_model.model_validate(data)
        # Not one clean JSON object: the judge sometimes writes its JSON, a remark, and a
        # corrected JSON. Use the last object in the reply that has the expected shape.
        for obj in reversed(_json_objects(r.text)):
            try:
                return response_model.model_validate(obj)
            except ValidationError:
                continue
        raise ValueError(f"judge reply has no usable JSON: {r.text[:300]!r}")

    async def agenerate(self, prompt, response_model):
        """Async form RAGAS metrics call; the work itself is the same synchronous call."""
        return self.generate(prompt, response_model)


def score_faithfulness(judge: ProviderJudge, rec: dict) -> dict:
    """Faithfulness: split the answer into statements, then ask which ones the sources support.

    Uses RAGAS's own two steps (statements, then verdicts) instead of `ascore`, so the
    per-statement verdicts can be saved next to the score.
    """
    metric = Faithfulness(llm=judge)
    statements = asyncio.run(metric._create_statements(rec["question"], rec["answer"]))
    verdicts = asyncio.run(metric._create_verdicts(statements, "\n".join(rec["contexts"])))
    return {"score": metric._compute_score(verdicts),
            "statements": [{"statement": v.statement, "supported": bool(v.verdict), "reason": v.reason}
                           for v in verdicts.statements]}


def score_context_recall(judge: ProviderJudge, rec: dict) -> dict:
    """Context recall: which statements of the reference answer can be found in the sources.

    Same prompt and formula as RAGAS's `ContextRecall.ascore`, keeping the per-statement
    classifications.
    """
    metric = ContextRecall(llm=judge)
    prompt = metric.prompt.to_string(ContextRecallInput(
        question=rec["question"], context="\n".join(rec["contexts"]), answer=rec["reference"]))
    out = asyncio.run(judge.agenerate(prompt, ContextRecallOutput))
    items = [{"statement": c.statement, "found": bool(c.attributed), "reason": c.reason}
             for c in out.classifications]
    return {"score": sum(i["found"] for i in items) / len(items) if items else None,
            "statements": items}


def score_answer_correctness(judge: ProviderJudge, rec: dict) -> dict:
    """Answer correctness (factuality only): compare the answer's statements with the reference's.

    TP = answer statements the reference supports, FP = answer statements it doesn't,
    FN = reference statements the answer misses; the score is their F1. Uses RAGAS's own
    steps so the TP/FP/FN lists can be saved.
    """
    metric = AnswerCorrectness(llm=judge, weights=[1.0, 0.0])
    answer_st = asyncio.run(metric._generate_statements(rec["question"], rec["answer"]))
    reference_st = asyncio.run(metric._generate_statements(rec["question"], rec["reference"]))
    c = asyncio.run(metric._classify_statements(rec["question"], answer_st, reference_st))
    return {"score": metric._compute_f1_score(c),
            "TP": [x.model_dump() for x in c.TP],
            "FP": [x.model_dump() for x in c.FP],
            "FN": [x.model_dump() for x in c.FN]}


def score(ids: list[str] | None, force: bool = False) -> None:
    """Score the collected answers (all collected ones if `ids` is None), one file per question.

    Before each question the router's gate is asked whether the judge may run now (for
    Sonnet: night window and weekly meter, or the user's daytime allowance); if not, the run
    stops and says why. Questions already scored are skipped unless `force`. Q1-Q3 have no
    reference, so they get faithfulness only.
    """
    records = sorted(EVAL_DIR.glob("Q*.json"), key=lambda p: int(p.stem[1:]))
    if ids:
        wanted = {i.upper() for i in ids}
        records = [p for p in records if p.stem in wanted]
    SCORES_DIR.mkdir(parents=True, exist_ok=True)
    router = Router(None)
    judge = ProviderJudge()

    for path in records:
        out_path = SCORES_DIR / path.name
        if out_path.exists() and not force:
            print(f"{path.stem}: already scored, skipped")
            continue
        gate = router.gate(judge.llm)
        if not gate.allowed:
            print(f"{path.stem}: stopped, judge may not run now ({gate.reason}). Re-run later to continue.")
            break
        rec = json.loads(path.read_text())
        judge.calls = []
        started = time.time()
        try:
            result = {"id": rec["id"], "question": rec["question"],
                      "faithfulness": score_faithfulness(judge, rec)}
            if rec["reference"]:
                result["context_recall"] = score_context_recall(judge, rec)
                result["answer_correctness"] = score_answer_correctness(judge, rec)
        except BudgetExceeded as e:
            print(f"{path.stem}: stopped, budget refused the call ({e}). Re-run later to continue.")
            break
        except ValueError as e:   # unusable judge reply: skip this question, keep scoring the rest
            print(f"{path.stem}: skipped, {e}")
            continue
        result["judge"] = {"backend": judge.llm.backend, "model": judge.llm.model,
                           "calls": judge.calls, "seconds": round(time.time() - started, 1),
                           "scored_at": time.strftime("%Y-%m-%d %H:%M:%S")}
        out_path.write_text(json.dumps(result, indent=1, ensure_ascii=False))
        new = sum(i + o for i, o, cached in judge.calls if not cached)
        shown = ", ".join(f"{m} {result[m]['score']:.3f}" for m in
                          ("faithfulness", "context_recall", "answer_correctness")
                          if m in result and result[m]["score"] is not None)
        print(f"{path.stem}: {shown} | {len(judge.calls)} judge calls, {new} new tokens, "
              f"{result['judge']['seconds']}s")


def main() -> None:
    """Parse the command line and run the chosen step."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="step", required=True)
    p = sub.add_parser("collect", help="answer the benchmark questions and save them for the judge")
    p.add_argument("ids", nargs="*", help="question ids, e.g. Q1 Q4 (default: all 35)")
    p.add_argument("--force", action="store_true", help="re-collect questions already saved")
    p = sub.add_parser("score", help="grade the collected answers with the LLM judge")
    p.add_argument("ids", nargs="*", help="question ids, e.g. Q1 Q4 (default: all collected)")
    p.add_argument("--force", action="store_true", help="re-score questions already scored")
    args = parser.parse_args()
    if args.step == "collect":
        collect(args.ids, args.force)
    else:
        score(args.ids, args.force)


if __name__ == "__main__":
    main()
