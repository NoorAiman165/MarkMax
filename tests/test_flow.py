import os

from flow import run_markmax

TASKS = [
    {"name": "DB", "course": "D", "deadline": "2026-12-28", "weight": 20, "task_type": "Report", "estimated_hours": 3},
    {"name": "Prog", "course": "P", "deadline": "2026-12-29", "weight": 15, "task_type": "Coding", "estimated_hours": 2},
]
AVAIL = {"2026-12-27": 2, "2026-12-28": 2, "2026-12-29": 2}


def test_offline_critic_loop_repairs_plan():
    r = run_markmax(TASKS, AVAIL, {"Report": 1.0, "Coding": 1.0}, use_llm=False)
    assert r["approved"] and r["rounds"] == 2 and not r["llm_used"]
    assert r["reviews"][0]["approved"] is False and r["reviews"][1]["approved"] is True


def test_history_ratio_changes_realistic_hours():
    r = run_markmax(TASKS, AVAIL, {"Report": 1.5, "Coding": 1.0}, use_llm=False)
    by = {t["name"]: t for t in r["tasks"]}
    assert by["DB"]["realistic_hours"] == 4.5 and by["Prog"]["realistic_hours"] == 2.0


def test_infeasible_reports_failure_after_three_rounds():
    r = run_markmax(TASKS, {"2026-12-27": 1}, {}, use_llm=False)
    assert not r["approved"] and r["rounds"] == 3 and r["reasons"]


def test_agents_path_with_fake_llm_falls_back_to_valid_plan(monkeypatch):
    monkeypatch.setenv("MARKMAX_FAKE_LLM", "1")
    r = run_markmax(TASKS, AVAIL, {"Report": 1.0, "Coding": 1.0})
    assert r["llm_used"] and r["approved"]
    assert any("Critic agent" in n for n in r["notes"])
    assert any("code repair scheduler" in n for n in r["notes"])


def test_duplicate_names_cannot_hide_missing_work():
    same = [{"name": "A1", "course": c, "deadline": "2027-01-02", "weight": 10, "estimated_hours": 3}
            for c in ("DB", "OS")]
    r = run_markmax(same, {"2027-01-01": 3}, {}, use_llm=False)
    assert not r["approved"] and len({t["name"] for t in r["tasks"]}) == 2
