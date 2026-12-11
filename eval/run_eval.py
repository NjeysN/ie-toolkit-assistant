"""Runs the evaluation set against a model and scores the results.

    python eval/run_eval.py --model gemini-3.5-flash-lite      # real model (needs GEMINI_API_KEY, SOLVER_URL)
    python eval/run_eval.py --oracle                            # perfect "model": checks the scoring itself

Scores per case:
  outcome   the assistant did the right kind of thing: answered, asked a question, or refused
  extracted every job and value was read exactly right, and nothing was invented
  method    the right rule was chosen for the goal
  answer    the final schedule equals the solver's answer for the correct input (end to end)
"""
import argparse
import json
import re
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from assistant.llm import FakeClient, GeminiClient, QuotaExceeded  # noqa: E402
from assistant.pipeline import Assistant, conversation_text  # noqa: E402
from assistant.planning import make_plan  # noqa: E402
from assistant.schema import Extraction  # noqa: E402
from assistant.solver import SolverClient  # noqa: E402

HERE = Path(__file__).parent
GENERIC_WORDS = re.compile(r"\b(işi|iş|job|order|sipariş|siparişi)\b", re.IGNORECASE)


def norm_id(job_id: str) -> str:
    return " ".join(GENERIC_WORDS.sub(" ", job_id.casefold()).split())


def expected_extraction(case: dict) -> Extraction | None:
    e = case["expected"]
    if e["kind"] != "answer":
        return None
    return Extraction(language=case["lang"], problem_type=e["problem_type"], objective=e["objective"], jobs=e["jobs"])


def compare_jobs(expected: list[dict], got: Extraction | None) -> list[str]:
    """Differences between the expected jobs and the extracted ones. Empty list = exact match."""
    if got is None:
        return ["nothing extracted"]
    errors = []
    got_jobs = {norm_id(j.id): j for j in got.jobs}
    if len(got_jobs) != len(got.jobs):
        errors.append("duplicate job ids")
    exp_ids = {norm_id(j["id"]) for j in expected}
    for extra in set(got_jobs) - exp_ids:
        errors.append(f"extra job {extra!r}")
    for j in expected:
        g = got_jobs.get(norm_id(j["id"]))
        if g is None:
            errors.append(f"missing job {j['id']!r}")
            continue
        for field in ("processing_time", "due_date", "weight", "machine_times"):
            want, have = j[field], getattr(g, field)
            if want is None and have is not None:
                errors.append(f"{j['id']}.{field}: invented {have}")
            elif want is not None and (have is None or (have != want if isinstance(want, list) else abs(have - want) > 1e-9)):
                errors.append(f"{j['id']}.{field}: expected {want}, got {have}")
    return errors


def same_answer(a: dict | None, b: dict | None) -> bool:
    if not a or not b:
        return False
    order = lambda r: [s if isinstance(s, str) else s["id"] for s in r["sequence"]]
    key = lambda r: r.get("makespan", r.get("metrics", {}).get("meanFlowTime"))
    return [norm_id(x) for x in order(a)] == [norm_id(x) for x in order(b)] and key(a) == key(b)


def score(case: dict, reply, solver: SolverClient) -> dict:
    exp = case["expected"]
    row = {"id": case["id"], "lang": case["lang"], "category": case["category"], "expected_kind": exp["kind"],
           "got_kind": reply.kind, "outcome": reply.kind == exp["kind"], "reply": reply.text,
           "explanation_source": reply.explanation_source, "rejected_numbers": reply.rejected_numbers}
    if exp["kind"] != "answer":
        row["invented_values"] = reply.kind == "answer"   # answered although information was missing
        return row

    want = expected_extraction(case)
    plan = make_plan(want)
    errors = compare_jobs(exp["jobs"], reply.extraction)
    if reply.extraction is not None:
        if reply.extraction.objective.value != exp["objective"]:
            errors.append(f"objective: expected {exp['objective']}, got {reply.extraction.objective.value}")
        if reply.extraction.problem_type.value != exp["problem_type"]:
            errors.append(f"problem type: expected {exp['problem_type']}, got {reply.extraction.problem_type.value}")
    row.update(extracted=not errors, extraction_errors=errors, method=reply.rule == plan.rule,
               answer=same_answer(reply.result, solver.solve(plan.endpoint, plan.payload)))
    return row


def wrong(row: dict) -> bool:
    """An answer was shown that is wrong, or was given although information was missing. Refusing or asking is safe."""
    if row["got_kind"] != "answer":
        return False
    return row["expected_kind"] != "answer" or not row.get("answer", False)


def summarize(rows: list[dict], model: str) -> str:
    def pct(xs):
        xs = list(xs)
        return f"{100 * sum(xs) / len(xs):.1f}% ({sum(xs)}/{len(xs)})" if xs else "–"

    answers = [r for r in rows if r["expected_kind"] == "answer"]
    questions = [r for r in rows if r["expected_kind"] == "question"]
    refusals = [r for r in rows if r["expected_kind"] == "out_of_scope"]
    explained = [r for r in rows if r.get("explanation_source")]
    lines = [f"## Evaluation: `{model}`", "",
             f"{len(rows)} cases, {datetime.now(timezone.utc):%Y-%m-%d}.", "",
             "| Measure | Score |", "|---|---|",
             f"| Correct outcome (answer / ask / refuse) | {pct(r['outcome'] for r in rows)} |",
             f"| Extraction exactly right (solvable cases) | {pct(r['extracted'] for r in answers)} |",
             f"| Right method chosen | {pct(r['method'] for r in answers)} |",
             f"| **Correct final answer, end to end** | **{pct(r['answer'] for r in answers)}** |",
             f"| Asked instead of guessing (missing info) | {pct(r['outcome'] for r in questions)} |",
             f"| Refused off-topic / manipulation | {pct(r['outcome'] for r in refusals)} |",
             f"| Model explanations that passed the number check | {pct(r['explanation_source'] == 'model' for r in explained)} |",
             f"| **Wrong answers shown to the user** (lower is better) | **{pct(wrong(r) for r in rows)}** |",
             "", "| Category | Cases | Correct outcome | Correct answer |", "|---|---|---|---|"]
    groups = defaultdict(list)
    for r in rows:
        groups[r["category"]].append(r)
    for cat, rs in sorted(groups.items()):
        ans = [r for r in rs if r["expected_kind"] == "answer"]
        lines.append(f"| {cat} | {len(rs)} | {pct(r['outcome'] for r in rs)} | {pct(r['answer'] for r in ans) if ans else '–'} |")
    lines += ["", "| Language | Correct outcome | Correct answer |", "|---|---|---|"]
    for lang in ("tr", "en"):
        rs = [r for r in rows if r["lang"] == lang]
        lines.append(f"| {lang} | {pct(r['outcome'] for r in rs)} | {pct(r['answer'] for r in rs if r['expected_kind'] == 'answer')} |")
    failures = [r for r in rows if not r["outcome"] or (r["expected_kind"] == "answer" and not r["answer"])]
    if failures:
        lines += ["", "### Failures", ""]
        for r in failures:
            why = "; ".join(r.get("extraction_errors") or []) or f"expected {r['expected_kind']}, got {r['got_kind']}"
            lines.append(f"- `{r['id']}` ({r['lang']}): {why}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=None, help="Gemini model name (default: GEMINI_MODEL or gemini-3.5-flash-lite)")
    ap.add_argument("--oracle", action="store_true", help="use the correct extractions instead of a model")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--rpm", type=float, default=12, help="stay under this many model requests per minute")
    ap.add_argument("--no-explain", action="store_true", help="skip model explanations to save quota")
    ap.add_argument("--solver-url", default=None)
    args = ap.parse_args()

    cases = [json.loads(line) for line in (HERE / "cases.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    cases = cases[: args.limit] if args.limit else cases
    solver = SolverClient(base_url=args.solver_url)

    if args.oracle:
        by_text = {}
        for c in cases:
            e = expected_extraction(c)
            by_text[conversation_text(c["messages"])] = e
        llm = FakeClient({}, explanation=lambda facts, lang: json.loads(facts)["reference_explanation"])
        llm.extract = lambda text: by_text.get(text) or Extraction(language="en", problem_type="out_of_scope", objective="unknown")
        model, delay = "oracle", 0.0
        # Oracle can't know which question cases need a question; route them to an empty extraction instead.
        for c in cases:
            if c["expected"]["kind"] == "question":
                by_text[conversation_text(c["messages"])] = Extraction(language=c["lang"], problem_type="single_machine",
                                                                       objective="unknown", jobs=[])
    else:
        llm = GeminiClient(model=args.model)
        model, delay = llm.model, 60.0 / args.rpm

    assistant = Assistant(llm, solver, model_explanations=not args.no_explain)
    rows, not_run = [], []
    for i, case in enumerate(cases, 1):
        started = time.monotonic()
        try:
            reply = assistant.respond(case["messages"])
        except QuotaExceeded:
            reply = None
        if reply is None or reply.kind == "quota":
            print(f"Quota reached after {i - 1} cases; scoring what we have.", file=sys.stderr)
            not_run += [c["id"] for c in cases[i - 1:]]
            break
        if reply.kind == "busy":   # the provider was down, not a model mistake: reported separately
            print(f"[{i}/{len(cases)}] {case['id']} skipped (model unavailable)", file=sys.stderr)
            not_run.append(case["id"])
            continue
        rows.append(score(case, reply, solver))
        mark = "✓" if rows[-1]["outcome"] and rows[-1].get("answer", True) else "✗"
        print(f"[{i}/{len(cases)}] {case['id']} {mark}", file=sys.stderr)
        calls = 1 + (reply.explanation_source is not None and not args.no_explain)
        time.sleep(max(0.0, delay * calls - (time.monotonic() - started)))

    summary = summarize(rows, model)
    if not_run:
        summary += f"\n\n{len(not_run)} case(s) not run because the model was unavailable or out of quota: {', '.join(not_run)}"
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M")
    (out / f"{model}-{stamp}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / f"{model}-{stamp}.md").write_text(summary + "\n", encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()
