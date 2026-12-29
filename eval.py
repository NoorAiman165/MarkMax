"""Reproducible evaluation on generated semesters.

Default: a pure algorithmic simulation (no LLM, no database). It compares three planners:
  1. Baseline        trusts the student's estimates, one scheduling pass, no Critic
  2. History-only    corrects estimates with past history, one scheduling pass, no Critic
  3. MarkMax         history-corrected estimates + the Critic reject-and-repair loop
`python eval.py --llm 10` runs the MarkMax column through the Gemini agents (needs USE_LLM=true and a key).
Never describe simulation numbers as Gemini or real-student results.
"""
import random
import sys
from datetime import date, timedelta

from dotenv import load_dotenv

load_dotenv()

from flow import run_markmax  # noqa: E402
from scheduler import build_schedule, calculate_priority  # noqa: E402
from validator import validate_plan  # noqa: E402

TYPES = ["Coding", "Report", "Research", "Study"]
HIDDEN_BIAS = {"Coding": 1.6, "Report": 1.3, "Research": 1.45, "Study": 1.1}   # how much students under-estimate


def make_semester(seed):
    rng = random.Random(seed)
    today = date(2026, 1, 1)
    # three past records per type: this is the history the Estimator learns from
    ratios = {}
    for t in TYPES:
        est = [rng.uniform(2, 6) for _ in range(3)]
        act = [e * HIDDEN_BIAS[t] * rng.uniform(0.9, 1.1) for e in est]
        ratios[t] = sum(act) / sum(est)
    tasks = []
    for i in range(5):
        kind = rng.choice(TYPES)
        est = round(rng.uniform(1.5, 5), 2)
        tasks.append({
            "name": f"Assignment {i + 1}", "course": f"Course {i + 1}",
            "deadline": (today + timedelta(days=rng.randint(2, 7))).isoformat(),
            "weight": rng.randint(5, 30), "task_type": kind, "estimated_hours": est,
            "true_hours": round(est * HIDDEN_BIAS[kind] * rng.uniform(0.9, 1.1), 2),
        })
    availability = {(today + timedelta(days=d)).isoformat(): round(rng.uniform(2.5, 5) * 4) / 4 for d in range(8)}
    return tasks, availability, ratios


def score(plan, tasks, availability, believed_tasks):
    """A task counts as completed if it receives at least 90% of its hidden TRUE hours before its
    deadline. No planner ever sees the true hours."""
    got = {}
    for item in plan:
        task = next((t for t in tasks if t["name"] == item["assignment_name"]), None)
        if task and item["date"] <= task["deadline"]:
            got[task["name"]] = got.get(task["name"], 0) + item["hours"]
    done = [t for t in tasks if got.get(t["name"], 0) >= 0.9 * t["true_hours"]]
    total = sum(t["weight"] for t in tasks)
    return len(done) / len(tasks), sum(t["weight"] for t in done) / total, int(validate_plan(calculate_priority(believed_tasks), plan, availability)[0])


def believed(tasks, ratios=None):
    """What the planner thinks each task needs (estimate, or estimate x learned ratio)."""
    return [dict(t, realistic_hours=round(t["estimated_hours"] * (ratios or {}).get(t["task_type"], 1.0), 2))
            for t in tasks]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    runs = int(args[0]) if args else 30
    use_llm = "--llm" in sys.argv
    names = ["Baseline", "History-only", "MarkMax"]
    totals = {n: [0.0, 0.0, 0.0, 0.0] for n in names}
    for i in range(runs):
        tasks, availability, ratios = make_semester(1000 + i)
        base_t, hist_t = believed(tasks), believed(tasks, ratios)
        plans = {
            "Baseline": (build_schedule(base_t, availability), 1),
            "History-only": (build_schedule(hist_t, availability), 1),
        }
        result = run_markmax(tasks, availability, ratios, use_llm=use_llm)
        plans["MarkMax"] = (result["plan"], result["rounds"])
        for name, (plan, rounds) in plans.items():
            s = score(plan, tasks, availability, base_t if name == "Baseline" else hist_t)
            for j in range(3):
                totals[name][j] += s[j]
            totals[name][3] += rounds
    mode = "Gemini agents for MarkMax" if use_llm else "algorithmic simulation, no LLM"
    print(f"\n{runs} generated semesters x 5 assignments ({mode})\n")
    print("| Planner | Task success rate | Marks secured | Plans passing the validator | Avg scheduler rounds |")
    print("|---|---|---|---|---|")
    for name in names:
        t = totals[name]
        print(f"| {name} | {t[0] / runs:.1%} | {t[1] / runs:.1%} | {t[2] / runs:.1%} | {t[3] / runs:.2f} |")
    print("\nSuccess = at least 90% of the hidden TRUE hours placed before the deadline. 'Passing the validator' = no "
          "overloaded day, no work after a deadline and every task fully planned, judged on the hours the planner believed.")
    print("A workload that does not fit the free hours cannot succeed for any planner.")
    print("These are simulated results, not real-student findings." if not use_llm else
          "LLM mode: MarkMax column used Gemini; other columns are non-LLM baselines.")


if __name__ == "__main__":
    main()
