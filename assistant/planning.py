"""Deterministic decisions: is the extracted problem complete, and which method solves it?

No language model here. Every rule is plain code, so it can be tested exactly. If something is missing
or contradictory, the assistant asks the user instead of guessing.
"""
from dataclasses import dataclass, field

from .schema import Extraction, Objective, ProblemType

MAX_JOBS = 50

RULE_FOR_OBJECTIVE = {
    Objective.MEAN_FLOW_TIME: "SPT",
    Objective.MAX_LATENESS: "EDD",
    Objective.LATE_JOBS: "MooreHodgson",
    Objective.WEIGHTED_FLOW_TIME: "WSPT",
    Objective.MAKESPAN: "FCFS",   # on one machine every order gives the same makespan
}


@dataclass
class Plan:
    kind: str                     # "solve", "ask" or "reject"
    message_key: str = ""         # for ask/reject: which message to show
    details: dict = field(default_factory=dict)
    endpoint: str = ""            # for solve: API path
    payload: dict = field(default_factory=dict)
    rule: str = ""                # for solve: method used


def _ask(key: str, **details) -> Plan:
    return Plan(kind="ask", message_key=key, details=details)


def make_plan(e: Extraction) -> Plan:
    if e.problem_type == ProblemType.OUT_OF_SCOPE:
        return Plan(kind="reject", message_key="out_of_scope")
    if not e.jobs:
        return _ask("no_jobs")
    if len(e.jobs) > MAX_JOBS:
        return Plan(kind="reject", message_key="too_many_jobs", details={"max": MAX_JOBS})

    ids = [j.id.strip() for j in e.jobs]
    duplicates = sorted({i for i in ids if ids.count(i) > 1})
    if duplicates or any(not i for i in ids):
        return _ask("duplicate_ids", jobs=duplicates or ["(empty)"])

    if e.problem_type == ProblemType.FLOW_SHOP:
        return _plan_flow_shop(e)
    return _plan_single_machine(e)


def _plan_single_machine(e: Extraction) -> Plan:
    missing_time = [j.id for j in e.jobs if j.processing_time is None]
    if missing_time:
        return _ask("missing_processing_time", jobs=missing_time)
    negative = [j.id for j in e.jobs
                if j.processing_time < 0 or (j.due_date is not None and j.due_date < 0) or (j.weight is not None and j.weight <= 0)]
    if negative:
        return _ask("invalid_values", jobs=negative)
    if e.objective == Objective.UNKNOWN:
        return _ask("unknown_objective_single")

    if e.objective in (Objective.MAX_LATENESS, Objective.LATE_JOBS):
        missing_due = [j.id for j in e.jobs if j.due_date is None]
        if missing_due:
            return _ask("missing_due_date", jobs=missing_due)
    if e.objective == Objective.WEIGHTED_FLOW_TIME:
        missing_weight = [j.id for j in e.jobs if j.weight is None]
        if missing_weight:
            return _ask("missing_weight", jobs=missing_weight)

    rule = RULE_FOR_OBJECTIVE[e.objective]
    jobs = [{"id": j.id.strip(), "processingTime": j.processing_time,
             "dueDate": j.due_date if j.due_date is not None else 0,
             "weight": j.weight if j.weight is not None else 1} for j in e.jobs]
    return Plan(kind="solve", endpoint="/api/v1/scheduling/single-machine",
                payload={"jobs": jobs, "rule": rule}, rule=rule)


def _plan_flow_shop(e: Extraction) -> Plan:
    missing = [j.id for j in e.jobs if not j.machine_times]
    if missing:
        return _ask("missing_machine_times", jobs=missing)
    counts = {len(j.machine_times) for j in e.jobs}
    if len(counts) > 1:
        return _ask("machine_count_mismatch", jobs=[j.id for j in e.jobs])
    if counts == {1}:
        return _ask("single_machine_in_flow_shop")
    negative = [j.id for j in e.jobs if any(t < 0 for t in j.machine_times)]
    if negative:
        return _ask("invalid_values", jobs=negative)
    if e.objective == Objective.UNKNOWN:
        return _ask("unknown_objective_flow_shop")
    if e.objective != Objective.MAKESPAN:
        return _ask("flow_shop_only_makespan")

    jobs = [{"id": j.id.strip(), "times": j.machine_times} for j in e.jobs]
    machines = counts.pop()
    rule = "Johnson" if machines == 2 else "CDS"
    return Plan(kind="solve", endpoint="/api/v1/scheduling/flow-shop",
                payload={"jobs": jobs, "method": "Auto"}, rule=rule)
