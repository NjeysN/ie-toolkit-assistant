import json
from pathlib import Path

import httpx
import pytest

from assistant.schema import Extraction, JobIn, Language, Objective, ProblemType
from assistant.solver import SolverClient

FIXTURES = json.loads((Path(__file__).parent / "fixtures" / "solver_responses.json").read_text(encoding="utf-8"))

FIVE_JOBS = [JobIn(id="A", processing_time=6, due_date=8, weight=1), JobIn(id="B", processing_time=2, due_date=6, weight=3),
             JobIn(id="C", processing_time=8, due_date=18, weight=2), JobIn(id="D", processing_time=3, due_date=15, weight=1),
             JobIn(id="E", processing_time=9, due_date=23, weight=1)]
TWO_MACHINE = [JobIn(id="A", machine_times=[5, 2]), JobIn(id="B", machine_times=[3, 6]), JobIn(id="C", machine_times=[8, 4]),
               JobIn(id="D", machine_times=[10, 7]), JobIn(id="E", machine_times=[7, 12])]


def extraction(objective=Objective.LATE_JOBS, jobs=None, problem=ProblemType.SINGLE_MACHINE, lang=Language.TR, unit="gün"):
    return Extraction(language=lang, problem_type=problem, objective=objective,
                      jobs=FIVE_JOBS if jobs is None else jobs, time_unit=unit)


def recorded_solver() -> SolverClient:
    """Answers with responses recorded from the real IE Toolkit API; unknown requests fail loudly."""
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/health":
            return httpx.Response(200, json={"status": "ok"})
        body = json.loads(request.content)
        if any(j["id"] == "BAD" for j in body["jobs"]):
            return httpx.Response(400, json={"error": "Job BAD: processing time can't be negative."})
        for f in FIXTURES.values():
            if f["payload"] == body:
                return httpx.Response(200, json=f["response"])
        return httpx.Response(500, json={"error": f"no recorded response for {body}"})

    return SolverClient(base_url="http://solver", transport=httpx.MockTransport(handle))


@pytest.fixture
def solver():
    return recorded_solver()
