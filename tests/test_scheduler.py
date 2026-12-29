from scheduler import build_schedule, calculate_priority
from validator import validate_plan


def test_priority_and_tie_break():
    tasks = [
        {"name": "B", "deadline": "2026-04-05", "weight": 10, "estimated_hours": 2, "realistic_hours": 2},
        {"name": "A", "deadline": "2026-04-03", "weight": 10, "estimated_hours": 2, "realistic_hours": 2},
    ]
    assert calculate_priority(tasks)[0]["name"] == "A"


def test_priority_uses_marks_per_hour():
    tasks = [
        {"name": "Big", "deadline": "2026-04-05", "weight": 20, "estimated_hours": 10, "realistic_hours": 10},
        {"name": "Small", "deadline": "2026-04-05", "weight": 10, "estimated_hours": 2, "realistic_hours": 2},
    ]
    assert [t["name"] for t in calculate_priority(tasks)] == ["Small", "Big"]


def test_schedule_respects_capacity_and_deadline():
    tasks = [{"name": "Lab", "deadline": "2026-04-02", "weight": 10, "estimated_hours": 2, "realistic_hours": 2}]
    availability = {"2026-04-01": 1, "2026-04-02": 1}
    plan = build_schedule(tasks, availability)
    approved, reasons = validate_plan(tasks, plan, availability)
    assert approved, reasons


def test_greedy_fails_but_repair_succeeds():
    tasks = [
        {"name": "DB", "deadline": "2026-12-28", "weight": 20, "estimated_hours": 3, "realistic_hours": 3},
        {"name": "Prog", "deadline": "2026-12-29", "weight": 15, "estimated_hours": 2, "realistic_hours": 2},
    ]
    availability = {"2026-12-27": 2, "2026-12-28": 2, "2026-12-29": 2}
    ranked = calculate_priority(tasks)
    ok1, _ = validate_plan(ranked, build_schedule(tasks, availability), availability)
    assert not ok1                      # priority-greedy starves the earlier deadline
    plan = build_schedule(tasks, availability, feedback="DB is missing 1.00h")
    ok2, reasons = validate_plan(ranked, plan, availability)
    assert ok2, reasons


def test_infeasible_workload_is_reported_not_hidden():
    tasks = [{"name": "Huge", "deadline": "2026-04-02", "weight": 30, "estimated_hours": 10, "realistic_hours": 10}]
    availability = {"2026-04-01": 2, "2026-04-02": 2}
    plan = build_schedule(tasks, availability, feedback="x")
    approved, reasons = validate_plan(tasks, plan, availability)
    assert not approved and any("missing" in r for r in reasons)


def test_validator_catches_late_overload_and_unknown():
    tasks = [{"name": "A", "deadline": "2026-04-02", "weight": 5, "estimated_hours": 2, "realistic_hours": 2}]
    availability = {"2026-04-01": 1, "2026-04-03": 5}
    plan = [{"assignment_name": "A", "date": "2026-04-01", "hours": 2},
            {"assignment_name": "A", "date": "2026-04-03", "hours": 0.5},
            {"assignment_name": "Ghost", "date": "2026-04-01", "hours": 1}]
    approved, reasons = validate_plan(tasks, plan, availability)
    text = " ".join(reasons)
    assert not approved and "overloaded" in text and "after its deadline" in text and "Unknown assignment" in text
