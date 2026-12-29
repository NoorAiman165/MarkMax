"""Repeated, paired experiments on generated semesters (no LLM). Run: python experiments.py"""
import csv
import random
import statistics as st
import time
from datetime import date, timedelta
from itertools import combinations

from eval import HIDDEN_BIAS, TYPES
from flow import run_markmax
from scheduler import _edf_plan, _days, build_schedule, calculate_priority
from validator import validate_plan

RUNS, SEMESTERS = 10, 200
PLANNERS = ["EDF", "EDF+history", "Greedy", "Greedy+repair", "Greedy+history", "MarkMax",
            "Best subset (history)", "Oracle (true hours)"]


def semester(seed, capacity=1.0, noise=0.1, records=3, n_tasks=5):
    """Same generator as eval.py when the keyword arguments keep their defaults."""
    rng = random.Random(seed)
    today = date(2026, 1, 1)
    ratios = {}
    for t in TYPES:
        est = [rng.uniform(2, 6) for _ in range(records)]
        act = [e * HIDDEN_BIAS[t] * rng.uniform(1 - noise, 1 + noise) for e in est]
        ratios[t] = sum(act) / sum(est) if est else 1.0
    tasks = []
    for i in range(n_tasks):
        kind = rng.choice(TYPES)
        est = round(rng.uniform(1.5, 5), 2)
        tasks.append({"name": f"Assignment {i + 1}", "course": f"Course {i + 1}",
                      "deadline": (today + timedelta(days=rng.randint(2, 7))).isoformat(),
                      "weight": rng.randint(5, 30), "task_type": kind, "estimated_hours": est,
                      "true_hours": round(est * HIDDEN_BIAS[kind] * rng.uniform(1 - noise, 1 + noise), 2)})
    avail = {(today + timedelta(days=d)).isoformat(): round(rng.uniform(2.5, 5) * 4) / 4 * capacity
             for d in range(8)}
    return tasks, avail, ratios


def believed(tasks, ratios, margin=1.0):
    return [dict(t, realistic_hours=round(t["estimated_hours"] * ratios.get(t["task_type"], 1.0) * margin, 2))
            for t in tasks]


def greedy_repair(tasks, avail):
    """The offline MarkMax loop without the CrewAI wrapper."""
    ranked = calculate_priority(tasks)
    plan = build_schedule(ranked, avail)
    ok, reasons = validate_plan(ranked, plan, avail)
    rounds = 1
    while not ok and rounds < 3:
        plan = build_schedule(ranked, avail, "; ".join(reasons))
        ok, reasons = validate_plan(ranked, plan, avail)
        rounds += 1
    return plan


def best_subset(tasks, avail):
    """Exhaustive search for the most marks whose tasks all fit before their deadlines."""
    days, best, chosen = _days(avail), -1, []
    for k in range(len(tasks) + 1):
        for subset in combinations(tasks, k):
            w = sum(t["weight"] for t in subset)
            if w > best and _edf_plan(list(subset), days, avail)[1]:
                best, chosen = w, list(subset)
    return _edf_plan(chosen, days, avail)[0]


def make_plan(name, tasks, avail, ratios, margin=1.0, threshold=0.9):
    raw, hist = believed(tasks, {}), believed(tasks, ratios, margin)
    if name == "EDF":
        return _edf_plan(raw, _days(avail), avail)[0], raw
    if name == "EDF+history":
        return _edf_plan(hist, _days(avail), avail)[0], hist
    if name == "Greedy":
        return build_schedule(raw, avail), raw
    if name == "Greedy+repair":
        return greedy_repair(raw, avail), raw
    if name == "Greedy+history":
        return build_schedule(hist, avail), hist
    if name == "MarkMax":
        return greedy_repair(hist, avail), hist
    if name == "Best subset (history)":
        return best_subset(hist, avail), hist
    need = [dict(t, realistic_hours=t["true_hours"] * threshold + 0.01) for t in tasks]
    return best_subset(need, avail), need


def score(plan, tasks, avail, belief, threshold=0.9):
    due = {t["name"]: t["deadline"] for t in tasks}
    got = dict.fromkeys(due, 0.0)
    for item in plan:
        if item["date"] <= due[item["assignment_name"]]:
            got[item["assignment_name"]] += item["hours"]
    done = [t for t in tasks if got[t["name"]] >= threshold * t["true_hours"] - 1e-9]
    approved = validate_plan(belief, plan, avail)[0]
    return {"marks": 100 * sum(t["weight"] for t in done) / sum(t["weight"] for t in tasks),
            "success": 100 * len(done) / len(tasks), "approved": 100.0 * approved,
            "false_ok": 100.0 * (approved and len(done) < len(tasks))}


def experiment(planners, runs=RUNS, n=SEMESTERS, margin=1.0, threshold=0.9, **world):
    """Returns {planner: {metric: [one mean per independent run]}}."""
    out = {p: {} for p in planners}
    for r in range(runs):
        acc = {p: [] for p in planners}
        for i in range(n):
            tasks, avail, ratios = semester(100_000 * (r + 1) + i, **world)
            for p in planners:
                plan, belief = make_plan(p, tasks, avail, ratios, margin, threshold)
                acc[p].append(score(plan, tasks, avail, belief, threshold))
        for p in planners:
            for m in acc[p][0]:
                out[p].setdefault(m, []).append(st.mean(x[m] for x in acc[p]))
    return out


def ci(values):
    """Mean and 95% half-width over independent runs (t, 9 degrees of freedom)."""
    return st.mean(values), 2.262 * st.stdev(values) / len(values) ** 0.5


def save(name, header, rows):
    with open(f"results/{name}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"\n== {name}")
    print(",".join(header))
    for row in rows:
        print(",".join(str(x) for x in row))


def main():
    # 1. main ablation
    res = experiment(PLANNERS)
    metrics = ["marks", "success", "approved", "false_ok"]
    save("ablation", ["planner"] + [f"{m}_{s}" for m in metrics for s in ("mean", "ci")],
         [[p] + [round(v, 2) for m in metrics for v in ci(res[p][m])] for p in PLANNERS])
    save("ablation_runs", ["run", "planner", "marks", "success"],
         [[r + 1, p, round(res[p]["marks"][r], 3), round(res[p]["success"][r], 3)]
          for p in PLANNERS for r in range(RUNS)])
    save("paired", ["markmax_minus", "marks_diff", "marks_ci", "success_diff", "success_ci"],
         [[p] + [round(v, 2) for m in ("marks", "success")
                 for v in ci([a - b for a, b in zip(res["MarkMax"][m], res[p][m])])]
          for p in PLANNERS if p != "MarkMax"])

    # 2. sweeps
    lines = ["EDF+history", "Greedy", "Greedy+history", "MarkMax", "Oracle (true hours)"]
    sweeps = {"capacity": ("capacity", [0.5, 0.75, 1.0, 1.25, 1.5]),
              "noise": ("noise", [0.0, 0.1, 0.2, 0.3, 0.4, 0.5]),
              "n_tasks": ("n_tasks", [3, 4, 5, 6, 7, 8]),
              "margin": ("margin", [1.0, 1.05, 1.1, 1.2, 1.3]),
              "threshold": ("threshold", [0.8, 0.85, 0.9, 0.95, 1.0])}
    for name, (key, values) in sweeps.items():
        rows = []
        for v in values:
            r = experiment(lines, n=100, **{key: v})
            rows += [[v, p] + [round(x, 2) for m in ("marks", "success") for x in ci(r[p][m])] for p in lines]
        save(f"sweep_{name}", [name, "planner", "marks_mean", "marks_ci", "success_mean", "success_ci"], rows)
    rows = []
    for noise in (0.1, 0.4):
        for records in (0, 1, 3, 10, 30):
            r = experiment(["MarkMax"], n=100, noise=noise, records=records)
            rows.append([noise, records] + [round(x, 2) for x in ci(r["MarkMax"]["marks"])])
    save("sweep_history", ["noise", "records", "marks_mean", "marks_ci"], rows)

    # 3. the CrewAI Flow must produce the same plans as the direct loop; time it
    same, times = 0, []
    for i in range(200):
        tasks, avail, ratios = semester(100_000 + i)
        t0 = time.perf_counter()
        flow_plan = run_markmax(tasks, avail, ratios, use_llm=False)["plan"]
        times.append(1000 * (time.perf_counter() - t0))
        same += flow_plan == make_plan("MarkMax", tasks, avail, ratios)[0]
    save("flow_check", ["semesters", "identical_plans", "median_ms", "p95_ms"],
         [[200, same, round(st.median(times), 1), round(sorted(times)[189], 1)]])


if __name__ == "__main__":
    main()
