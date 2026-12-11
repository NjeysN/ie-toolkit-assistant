"""Tests for the evaluation set and the scoring code, so a wrong score can't come from the evaluator."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))

from assistant.planning import make_plan  # noqa: E402
from assistant.schema import Extraction, JobIn  # noqa: E402
from run_eval import compare_jobs, expected_extraction, norm_id  # noqa: E402

CASES = [json.loads(line) for line in (Path(__file__).resolve().parents[1] / "eval" / "cases.jsonl").read_text(encoding="utf-8").splitlines() if line]


def test_the_set_is_large_and_mixed():
    assert len(CASES) >= 90
    assert len({c["id"] for c in CASES}) == len(CASES)
    assert sum(c["lang"] == "tr" for c in CASES) > len(CASES) / 2
    assert {c["expected"]["kind"] for c in CASES} == {"answer", "question", "out_of_scope"}


def test_every_solvable_case_is_complete():
    for c in CASES:
        if c["expected"]["kind"] == "answer":
            assert make_plan(expected_extraction(c)).kind == "solve", c["id"]


def test_job_names_match_regardless_of_generic_words_and_case():
    assert norm_id("A işi") == norm_id("a") == "a"
    assert norm_id("Sipariş 3") == norm_id("3")
    assert norm_id("Job J2") == "j2"


def test_exact_extraction_has_no_errors_and_an_invented_value_is_caught():
    expected = [{"id": "A", "processing_time": 3, "due_date": None, "weight": None, "machine_times": None}]
    ok = Extraction(language="en", problem_type="single_machine", objective="mean_flow_time", jobs=[JobIn(id="A", processing_time=3)])
    assert compare_jobs(expected, ok) == []
    invented = ok.model_copy(update={"jobs": [JobIn(id="A", processing_time=3, due_date=10)]})
    assert compare_jobs(expected, invented) == ["A.due_date: invented 10.0"]
    wrong = ok.model_copy(update={"jobs": [JobIn(id="A", processing_time=2.5)]})
    assert compare_jobs(expected, wrong) == ["A.processing_time: expected 3, got 2.5"]


def test_missing_and_extra_jobs_are_reported():
    expected = [{"id": "A", "processing_time": 3, "due_date": None, "weight": None, "machine_times": None}]
    got = Extraction(language="en", problem_type="single_machine", objective="mean_flow_time", jobs=[JobIn(id="B", processing_time=3)])
    assert sorted(compare_jobs(expected, got)) == ["extra job 'b'", "missing job 'A'"]
