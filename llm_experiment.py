"""Single-agent vs multi-agent MarkMax with a real LLM.

Needs GEMINI_API_KEY and USE_LLM=true in .env.   Run: python llm_experiment.py 15
MARKMAX_FAKE_LLM=1 only checks that the script runs; never report those numbers.
"""
import csv
import json
import os
import statistics as st
import sys
import time

from dotenv import load_dotenv

load_dotenv()

import agents  # noqa: E402
from experiments import believed, score, semester  # noqa: E402
from flow import run_markmax  # noqa: E402


def single_agent(tasks, avail, ratios):
    shown = [{k: v for k, v in t.items() if k != "true_hours"} for t in tasks]
    prompt = ("[STAGE:scheduler] You are a study planner. Earn as many marks as possible. Correct each estimate "
              "by the history ratio of its task type, respect deadlines and daily free hours. Return ONLY JSON "
              '{"plan":[{"assignment_name":"","date":"YYYY-MM-DD","hours":1.0}]}\n'
              f"Assignments: {json.dumps(shown)}\nHistory ratios: {json.dumps(ratios)}\nFree hours: {json.dumps(avail)}")
    plan = agents.extract_json(agents.GeminiLLM().call(prompt))["plan"]
    names = {t["name"] for t in tasks}
    return [i for i in plan if i["assignment_name"] in names and float(i["hours"]) > 0]


def multi_agent(tasks, avail, ratios):
    given = [{k: v for k, v in t.items() if k != "true_hours"} for t in tasks]
    result = run_markmax(given, avail, ratios, use_llm=True)
    if result["llm_errors"]:
        raise RuntimeError(f"{result['llm_errors']} agent call(s) failed")
    return result["plan"]


def main():
    if not agents.llm_enabled():
        sys.exit("Set GEMINI_API_KEY and USE_LLM=true in .env first.")
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 15
    rows = []
    for i in range(n):
        tasks, avail, ratios = semester(1000 + i)
        for name, system in (("single-agent", single_agent), ("multi-agent", multi_agent)):
            calls, tokens, start = agents.STATS["calls"], agents.STATS["tokens"], time.perf_counter()
            row = {"semester": i, "system": name, "error": ""}
            try:
                plan = system(tasks, avail, ratios)
                row.update(score(plan, tasks, avail, believed(tasks, ratios)))
            except Exception as exc:                      # a failed run scores zero and is counted
                row.update(marks=0, success=0, approved=0, false_ok=0, error=str(exc)[:200])
            row.update(seconds=round(time.perf_counter() - start, 2), calls=agents.STATS["calls"] - calls,
                       tokens=agents.STATS["tokens"] - tokens)
            rows.append(row)
    fake = "_FAKE_DO_NOT_REPORT" if agents.fake_llm_enabled() else ""
    path = f"results/llm_{agents.model_name()}{fake}.csv"
    os.makedirs("results", exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    for name in ("single-agent", "multi-agent"):
        sel = [r for r in rows if r["system"] == name]
        print(name, {k: round(st.mean(r[k] for r in sel), 2)
                     for k in ("marks", "success", "approved", "seconds", "calls", "tokens")},
              "errors:", sum(bool(r["error"]) for r in sel))
    print("saved", path)


if __name__ == "__main__":
    main()
