"""Command-line demo. `python demo.py` uses MySQL; `python demo.py --no-db` needs no database."""
import sys
from datetime import date, timedelta

from dotenv import load_dotenv

load_dotenv()

from flow import run_markmax  # noqa: E402

USE_DB = "--no-db" not in sys.argv


def main():
    today = date.today()
    tasks = [
        {"name": "Database Assignment", "course": "DBMS", "deadline": (today + timedelta(days=3)).isoformat(),
         "weight": 20, "task_type": "Report", "estimated_hours": 5},
        {"name": "Programming Project", "course": "Programming", "deadline": (today + timedelta(days=6)).isoformat(),
         "weight": 25, "task_type": "Coding", "estimated_hours": 6},
        {"name": "Operating Systems Quiz Preparation", "course": "OS",
         "deadline": (today + timedelta(days=2)).isoformat(), "weight": 10, "task_type": "Study",
         "estimated_hours": 3},
    ]
    availability = {(today + timedelta(days=i)).isoformat(): 4.0 for i in range(7)}

    if USE_DB:
        import database as db
        db.initialize_database()
        sid = db.get_or_create_student("MarkMax Demo Student")
        if db.history_ratio(sid, "Report") == 1.0:
            db.add_history(sid, "Computer Science", "Report", 4.0, 5.8)
        if db.history_ratio(sid, "Coding") == 1.0:
            db.add_history(sid, "Programming", "Coding", 3.0, 4.2)
        for day, hours in availability.items():
            db.save_availability(sid, day, hours)
        ratios = {t: db.history_ratio(sid, t) for t in ("Report", "Coding", "Study")}
    else:
        ratios = {"Report": 1.45, "Coding": 1.4, "Study": 1.0}

    result = run_markmax(tasks, availability, ratios)
    if USE_DB:
        run_id = db.save_planning_run(sid, result["status"], result["rounds"], result["plan"],
                                      "\n".join(result["notes"] + result["reasons"]))
        db.save_reviews(run_id, result["reviews"])

    print("\n=== MARKMAX RESULT ===")
    print("Status:", result["status"], "| LLM used:", result["llm_used"], "| scheduler rounds:", result["rounds"])
    print("\nRanked tasks:")
    for t in result["tasks"]:
        print(f"- {t['name']}: {t['priority_score']:.2f} marks/hour; {t['realistic_hours']:.2f} realistic hours "
              f"(estimate {t['estimated_hours']}h x ratio {t['ratio']})")
    print("\nPlan:")
    for item in result["plan"]:
        print(f"- {item['date']}: {item['assignment_name']} - {item['hours']}h")
    print("\nCritic reviews:")
    for r in result["reviews"]:
        print(f"- Round {r['round']}: {'approved' if r['approved'] else 'rejected'}", *r["reasons"], sep="\n    ")
    print("\nNotes:")
    for n in result["notes"]:
        print("-", n)
    if USE_DB:
        print("\nSaved planning run to MySQL. Run ID:", run_id)


if __name__ == "__main__":
    main()
