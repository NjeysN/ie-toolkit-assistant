import pytest

from assistant.planning import make_plan
from assistant.schema import JobIn, Objective, ProblemType
from conftest import FIVE_JOBS, TWO_MACHINE, extraction


@pytest.mark.parametrize("objective, rule", [
    (Objective.MEAN_FLOW_TIME, "SPT"), (Objective.MAX_LATENESS, "EDD"), (Objective.LATE_JOBS, "MooreHodgson"),
    (Objective.WEIGHTED_FLOW_TIME, "WSPT"), (Objective.MAKESPAN, "FCFS"),
])
def test_each_goal_maps_to_the_rule_that_is_optimal_for_it(objective, rule):
    plan = make_plan(extraction(objective))
    assert plan.kind == "solve" and plan.rule == rule
    assert plan.payload["rule"] == rule and len(plan.payload["jobs"]) == 5


def test_missing_due_date_is_asked_not_guessed():
    jobs = [j.model_copy(update={"due_date": None}) if j.id == "C" else j for j in FIVE_JOBS]
    plan = make_plan(extraction(Objective.MAX_LATENESS, jobs))
    assert plan.kind == "ask" and plan.message_key == "missing_due_date" and plan.details["jobs"] == ["C"]


def test_due_dates_are_not_needed_for_mean_flow_time():
    jobs = [j.model_copy(update={"due_date": None}) for j in FIVE_JOBS]
    plan = make_plan(extraction(Objective.MEAN_FLOW_TIME, jobs))
    assert plan.kind == "solve" and all(j["dueDate"] == 0 for j in plan.payload["jobs"])


def test_weighted_goal_needs_every_weight():
    jobs = [j.model_copy(update={"weight": None}) if j.id in ("A", "E") else j for j in FIVE_JOBS]
    plan = make_plan(extraction(Objective.WEIGHTED_FLOW_TIME, jobs))
    assert plan.kind == "ask" and plan.details["jobs"] == ["A", "E"]


@pytest.mark.parametrize("jobs, key", [
    ([], "no_jobs"),
    ([JobIn(id="A", processing_time=None)], "missing_processing_time"),
    ([JobIn(id="A", processing_time=-2)], "invalid_values"),
    ([JobIn(id="A", processing_time=2, weight=0)], "invalid_values"),
    ([JobIn(id="A", processing_time=1), JobIn(id="A", processing_time=2)], "duplicate_ids"),
])
def test_incomplete_or_invalid_input_leads_to_a_question(jobs, key):
    plan = make_plan(extraction(Objective.MEAN_FLOW_TIME, jobs))
    assert plan.kind == "ask" and plan.message_key == key


def test_unknown_goal_is_asked():
    assert make_plan(extraction(Objective.UNKNOWN)).message_key == "unknown_objective_single"


def test_out_of_scope_and_too_many_jobs_are_refused():
    assert make_plan(extraction(problem=ProblemType.OUT_OF_SCOPE)).kind == "reject"
    many = [JobIn(id=f"J{i}", processing_time=1) for i in range(51)]
    assert make_plan(extraction(Objective.MEAN_FLOW_TIME, many)).message_key == "too_many_jobs"


def test_flow_shop_uses_johnson_for_two_machines_and_cds_for_more():
    plan = make_plan(extraction(Objective.MAKESPAN, TWO_MACHINE, ProblemType.FLOW_SHOP))
    assert plan.kind == "solve" and plan.rule == "Johnson"
    three = [JobIn(id="A", machine_times=[1, 2, 3]), JobIn(id="B", machine_times=[3, 2, 1])]
    assert make_plan(extraction(Objective.MAKESPAN, three, ProblemType.FLOW_SHOP)).rule == "CDS"


@pytest.mark.parametrize("jobs, objective, key", [
    ([JobIn(id="A", machine_times=[1, 2]), JobIn(id="B", machine_times=None)], Objective.MAKESPAN, "missing_machine_times"),
    ([JobIn(id="A", machine_times=[1, 2]), JobIn(id="B", machine_times=[1, 2, 3])], Objective.MAKESPAN, "machine_count_mismatch"),
    ([JobIn(id="A", machine_times=[1]), JobIn(id="B", machine_times=[2])], Objective.MAKESPAN, "single_machine_in_flow_shop"),
    (TWO_MACHINE, Objective.LATE_JOBS, "flow_shop_only_makespan"),
    (TWO_MACHINE, Objective.UNKNOWN, "unknown_objective_flow_shop"),
])
def test_flow_shop_questions(jobs, objective, key):
    plan = make_plan(extraction(objective, jobs, ProblemType.FLOW_SHOP))
    assert plan.kind == "ask" and plan.message_key == key
