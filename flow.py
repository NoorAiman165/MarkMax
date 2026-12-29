"""CrewAI Flow: Intake -> Estimator -> Prioritiser -> Scheduler -> Critic, with a reject-and-retry loop."""
import json

from crewai.flow.flow import Flow, listen, or_, router, start
from pydantic import BaseModel

import agents
from agents import extract_json, llm_enabled, run_stage
from models import Assignment
from scheduler import build_schedule, calculate_priority
from validator import validate_plan

MAX_ROUNDS = 3


class State(BaseModel):
    tasks: list = []
    availability: dict = {}
    ratios: dict = {}
    use_llm: bool = False
    ranked: list = []
    plan: list = []
    reasons: list = []
    reviews: list = []
    notes: list = []
    rounds: int = 0
    approved: bool = False
    llm_errors: int = 0


def _clip(text, n=600):
    return " ".join(str(text).split())[:n]


class MarkMaxFlow(Flow[State]):
    """Code is authoritative for numbers, ranking and approval; agents explain and propose."""

    def _agent(self, name, description, expected):
        """Call an agent. Any LLM failure is recorded and returns None, so the pipeline never crashes."""
        if not self.state.use_llm:
            return None
        try:
            return run_stage(name, description, expected)
        except Exception as exc:
            self.state.llm_errors += 1
            self.state.notes.append(f"{name} agent unavailable, code result used: {_clip(exc, 160)}")
            return None

    @start()
    def step_intake(self):
        # Structured form data is already parsed; raw briefs use intake_from_text().
        cleaned = [Assignment(**t).model_dump(exclude_none=True) for t in self.state.tasks]
        self.state.tasks = cleaned
        self.state.notes.append(f"Intake: {len(cleaned)} assignment records received and validated.")

    @listen(step_intake)
    def step_estimate(self):
        for task in self.state.tasks:
            ratio = float(self.state.ratios.get(task.get("task_type", "Other"), 1.0))
            task["ratio"] = ratio
            task["realistic_hours"] = round(float(task["estimated_hours"]) * ratio, 2)
        text = self._agent(
            "estimator",
            "[STAGE:estimator] Explain these deterministic estimate corrections in a few sentences. "
            "Do not change any number.\n" + json.dumps(self.state.tasks),
            "A short explanation.")
        self.state.notes.append("Estimator: realistic hours = estimate x historical ratio of the same task type.")
        if text:
            self.state.notes.append("Estimator agent: " + _clip(text))

    @listen(step_estimate)
    def step_prioritise(self):
        self.state.ranked = calculate_priority(self.state.tasks)
        text = self._agent(
            "prioritiser",
            "[STAGE:prioritiser] Explain this exact ranking by marks per realistic hour in a few sentences. "
            "Do not reorder or change values.\n" + json.dumps(self.state.ranked),
            "A short explanation.")
        self.state.notes.append("Prioritiser: ranked by marks per realistic hour, earlier deadline breaks ties.")
        if text:
            self.state.notes.append("Prioritiser agent: " + _clip(text))

    @listen(or_(step_prioritise, "retry"))
    def step_schedule(self):
        self.state.rounds += 1
        feedback = "; ".join(self.state.reasons) if self.state.reasons else ""
        candidate, source = None, "code scheduler"
        if self.state.use_llm and self.state.rounds <= MAX_ROUNDS:
            raw = self._agent(
                "scheduler",
                "[STAGE:scheduler] Create a study plan. Return ONLY JSON: "
                '{"plan":[{"assignment_name":"...","date":"YYYY-MM-DD","hours":1.0}]}. '
                "Respect every deadline and the free hours of each day, and give every task exactly its "
                "realistic_hours in total. Tasks in priority order: " + json.dumps(self.state.ranked) +
                " Free hours per day: " + json.dumps(self.state.availability) +
                (" Your previous plan was REJECTED: " + feedback if feedback else ""),
                "A JSON object with a plan array.")
            if raw:
                try:
                    plan = extract_json(raw).get("plan")
                    if isinstance(plan, list) and all({"assignment_name", "date", "hours"} <= set(i) for i in plan):
                        candidate, source = plan, "Scheduler agent"
                except Exception:
                    self.state.notes.append("Scheduler agent returned invalid JSON; code scheduler used.")
        if candidate is None:
            candidate = build_schedule(self.state.ranked, self.state.availability, feedback or None)
        self.state.plan = candidate
        self.state.notes.append(f"Round {self.state.rounds}: plan proposed by {source}.")

    @router(step_schedule)
    def step_review(self):
        approved, reasons = validate_plan(self.state.ranked, self.state.plan, self.state.availability)
        if not approved and self.state.use_llm and self.state.rounds == MAX_ROUNDS:
            # Last round and the agent still failed: fall back to the code repair scheduler once.
            fallback = build_schedule(self.state.ranked, self.state.availability, "fallback")
            ok2, reasons2 = validate_plan(self.state.ranked, fallback, self.state.availability)
            self.state.notes.append("Scheduler agent never produced a valid plan; code repair scheduler used.")
            self.state.plan, approved, reasons = fallback, ok2, reasons2
        self.state.reviews.append({"round": self.state.rounds, "approved": approved, "reasons": list(reasons)})
        self.state.notes.append(f"Round {self.state.rounds}: " + ("approved." if approved else "rejected."))
        comment = self._agent(
            "critic",
            "[STAGE:critic] Review this schedule in two sentences. The Python checker decides approval. "
            f"Checker approved: {approved}. Checker reasons: {json.dumps(reasons)}. Plan: {json.dumps(self.state.plan)}",
            "A concise review.")
        if comment:
            self.state.notes.append("Critic agent: " + _clip(comment))
        self.state.approved, self.state.reasons = approved, reasons
        if approved or self.state.rounds >= MAX_ROUNDS:
            return "done"
        return "retry"

    @listen("done")
    def step_finish(self):
        return True


def run_markmax(tasks, availability, ratios=None, use_llm=None):
    """Run the whole pipeline and return a plain dict result."""
    if use_llm is None:
        use_llm = llm_enabled()
    flow = MarkMaxFlow(suppress_flow_events=True, tracing=False)
    flow.kickoff(inputs={"tasks": [dict(t) for t in tasks], "availability": dict(availability),
                         "ratios": dict(ratios or {}), "use_llm": bool(use_llm)})
    s = flow.state
    return {"approved": s.approved, "status": "approved" if s.approved else "infeasible_or_rejected",
            "rounds": s.rounds, "tasks": s.ranked, "plan": s.plan, "reasons": s.reasons,
            "reviews": s.reviews, "notes": s.notes, "llm_used": bool(use_llm), "llm_errors": s.llm_errors}


def intake_from_text(brief_text):
    """Use the Intake agent to turn PDF or plain text into assignment records (needs Gemini)."""
    if not llm_enabled():
        return {"error": "LLM is disabled. Enter the assignment fields manually or set USE_LLM=true."}
    raw = run_stage(
        "intake",
        "[STAGE:intake] Extract assignments from the brief. Return ONLY JSON: "
        '{"assignments":[{"name":"","course":"","deadline":"YYYY-MM-DD","weight":0,'
        '"task_type":"one of Coding, Report, Research, Presentation, Study, Other","estimated_hours":0}]}. '
        "Do not guess missing values; use null for unknown fields.\nBrief:\n" + brief_text[:18000],
        "Valid JSON with an assignments array.")
    return extract_json(raw)
