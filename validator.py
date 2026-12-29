from collections import defaultdict
from datetime import date

HOURS_TOLERANCE = 0.02   # plan hours are rounded to 2 decimals


def validate_plan(tasks, plan, availability):
    """Return (approved, reasons). This Python function is the source of truth for approval."""
    reasons = []
    by_task = defaultdict(float)
    by_day = defaultdict(float)
    task_map = {task["name"]: task for task in tasks}

    for item in plan:
        name = item.get("assignment_name")
        day_text = item.get("date")
        try:
            hours = float(item.get("hours", 0))
        except (TypeError, ValueError):
            reasons.append(f"Invalid hours for {name}: {item.get('hours')}")
            continue
        if name not in task_map:
            reasons.append(f"Unknown assignment in plan: {name}")
            continue
        try:
            day = date.fromisoformat(str(day_text))
        except ValueError:
            reasons.append(f"Invalid date for {name}: {day_text}")
            continue
        deadline = date.fromisoformat(str(task_map[name]["deadline"]))
        if day > deadline:
            reasons.append(f"{name} is scheduled on {day_text}, after its deadline ({deadline}).")
        if hours <= 0:
            reasons.append(f"{name} has a non-positive allocation.")
        by_task[name] += hours
        by_day[str(day_text)] += hours

    for day_text, used in sorted(by_day.items()):
        capacity = float(availability.get(day_text, 0))
        if used > capacity + HOURS_TOLERANCE:
            reasons.append(f"{day_text} is overloaded: {used:.2f}h scheduled, {capacity:.2f}h available.")

    for task in tasks:
        required = float(task.get("realistic_hours") or task["estimated_hours"])
        allocated = by_task[task["name"]]
        if allocated + HOURS_TOLERANCE < required:
            reasons.append(f"{task['name']} is missing {required - allocated:.2f}h "
                           f"({allocated:.2f}h allocated of {required:.2f}h required).")

    if not plan and tasks:
        reasons.append("The plan is empty.")
    return len(reasons) == 0, reasons
