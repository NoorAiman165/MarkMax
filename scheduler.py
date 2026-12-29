"""Deterministic priority ranking and deadline-aware scheduling.

Round 1 uses a fast priority-greedy heuristic. When the validator (the Critic's rule engine) rejects
a plan, the Scheduler is called again with feedback and switches to a feasibility-aware repair mode
that admits tasks in priority order only if the whole set can still meet every deadline.
"""


def calculate_priority(tasks):
    """Rank by expected marks per realistic hour (higher first). Ties: earlier deadline, then name."""
    ranked = []
    for task in tasks:
        t = dict(task)
        hours = t.get("realistic_hours")
        hours = float(hours) if hours else float(t["estimated_hours"])
        if hours <= 0:
            raise ValueError(f"Task '{t.get('name')}' needs a positive number of hours.")
        t["realistic_hours"] = round(hours, 2)
        t["priority_score"] = float(t["weight"]) / hours
        ranked.append(t)
    ranked.sort(key=lambda t: (-round(t["priority_score"], 9), t["deadline"], t["name"]))
    return ranked


def _days(availability):
    return sorted(d for d, h in availability.items() if float(h) > 0)


def _item(task, day, hours):
    return {"assignment_name": task["name"], "date": day, "hours": round(hours, 2)}


def _allocate(task, days, cap, plan):
    """Give `task` hours on the earliest days up to its deadline. Returns the hours still missing."""
    need = float(task["realistic_hours"])
    for day in days:
        if need <= 1e-9 or day > task["deadline"]:
            break
        give = min(need, cap[day])
        if give > 1e-9:
            plan.append(_item(task, day, give))
            cap[day] -= give
            need -= give
    return max(need, 0.0)


def _edf_plan(tasks, days, availability):
    """Earliest-deadline-first allocation. Returns (plan, feasible)."""
    cap = {d: float(availability[d]) for d in days}
    plan, feasible = [], True
    for task in sorted(tasks, key=lambda t: (t["deadline"], t["name"])):
        if _allocate(task, days, cap, plan) > 0.005:
            feasible = False
    return plan, feasible


def build_schedule(tasks, availability, feedback=None):
    """Return a list of {assignment_name, date, hours}. `feedback` (a rejected-plan message) switches
    the scheduler from the greedy heuristic to the feasibility-aware repair mode."""
    ranked = calculate_priority(tasks)
    days = _days(availability)
    if not feedback:
        cap = {d: float(availability[d]) for d in days}
        plan = []
        for task in ranked:
            _allocate(task, days, cap, plan)
        return sorted(plan, key=lambda i: (i["date"], i["assignment_name"]))

    admitted, rejected = [], []
    for task in ranked:                       # highest marks/hour first
        _, ok = _edf_plan(admitted + [task], days, availability)
        (admitted if ok else rejected).append(task)
    plan, _ = _edf_plan(admitted, days, availability)
    cap = {d: float(availability[d]) for d in days}
    for item in plan:
        cap[item["date"]] -= item["hours"]
    for task in rejected:                     # best effort with what is left; the validator will report the gap
        _allocate(task, days, cap, plan)
    return sorted(plan, key=lambda i: (i["date"], i["assignment_name"]))
