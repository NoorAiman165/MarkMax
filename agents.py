"""The five CrewAI agents and the helpers that run them.

The LLM is Gemini, called through the official google-genai SDK wrapped as a CrewAI LLM, so every
kind of Gemini API key works. Numbers, ranking and approval are decided by Python code
(scheduler.py, validator.py); the agents explain, propose and review.
"""
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

from crewai import Agent, Crew, Process, Task
from crewai.llms.base_llm import BaseLLM

STATS = {"calls": 0, "tokens": 0}


def fake_llm_enabled():
    """Test-only switch: canned answers instead of Gemini. Used by the automated tests."""
    return os.getenv("MARKMAX_FAKE_LLM", "").strip() == "1"


def llm_enabled():
    wanted = os.getenv("USE_LLM", "false").strip().lower() in {"1", "true", "yes"}
    has_key = bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))
    return fake_llm_enabled() or (wanted and has_key)


def model_name():
    name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    return name.split("/", 1)[1] if name.startswith("gemini/") else name


def _fake_reply(prompt):
    if "[STAGE:scheduler]" in prompt:   # a deliberately flawed plan, to exercise the Critic loop
        return json.dumps({"plan": [{"assignment_name": "nobody", "date": "2000-01-01", "hours": 1}]})
    if "[STAGE:intake]" in prompt:
        return json.dumps({"assignments": [{"name": "Fake Task", "course": "TEST", "deadline": "2030-01-01",
                                            "weight": 10, "task_type": "Coding", "estimated_hours": 2}]})
    return "Fake explanation."


def _gemini(prompt):
    from google import genai
    key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    client = genai.Client(api_key=key)
    for attempt in range(5):
        try:
            response = client.models.generate_content(model=model_name(), contents=prompt)
            usage = getattr(response, "usage_metadata", None)
            STATS["tokens"] += getattr(usage, "total_token_count", 0) or 0
            return response.text or ""
        except Exception as exc:
            retryable = any(c in str(exc) for c in ("429", "500", "503", "RESOURCE_EXHAUSTED", "UNAVAILABLE"))
            if retryable and attempt < 4:
                time.sleep(6 * (attempt + 1))
                continue
            raise


class GeminiLLM(BaseLLM):
    """CrewAI-compatible LLM backed by the google-genai SDK."""

    def __init__(self):
        super().__init__(model="markmax-gemini")

    def call(self, messages, tools=None, callbacks=None, available_functions=None,
             from_task=None, from_agent=None, response_model=None):
        if isinstance(messages, str):
            prompt = messages
        else:
            prompt = "\n\n".join(str(m.get("content", "")) for m in messages)
        STATS["calls"] += 1
        return _fake_reply(prompt) if fake_llm_enabled() else _gemini(prompt)

    def get_input_tokens_count(self, *args, **kwargs):
        return 0

    def supports_function_calling(self):
        return False

    def get_context_window_size(self):
        return 30000


AGENT_SPECS = {
    "intake": ("Assignment Intake Specialist",
               "Extract complete, accurate structured assignment information from student briefs.",
               "You carefully read academic assignment briefs and never invent missing deadlines, marks or estimates."),
    "estimator": ("Student Effort Estimation Analyst",
                  "Explain realistic effort estimates using the student's historical time records.",
                  "You understand the planning fallacy and distinguish historical evidence from assumptions."),
    "prioritiser": ("Coursework Prioritisation Analyst",
                    "Explain assignment priority using expected marks per realistic hour.",
                    "You follow the specified mathematical ranking rule and use earlier deadlines to break ties."),
    "scheduler": ("Study Schedule Planner",
                  "Create a day-by-day study plan that respects availability and hard deadlines.",
                  "You allocate only available hours and never schedule work after a deadline."),
    "critic": ("Independent Study Plan Reviewer",
               "Identify missing work, deadline violations and overloaded days.",
               "You are a strict reviewer. You explain problems but do not override deterministic validation rules."),
}


def build_agent(name):
    """A fresh CrewAI Agent for one call, so a failed call can never leave an agent stuck."""
    role, goal, backstory = AGENT_SPECS[name]
    return Agent(role=role, goal=goal, backstory=backstory, llm=GeminiLLM(),
                 verbose=False, allow_delegation=False, max_iter=3)


def run_stage(name, description, expected_output):
    """Run one agent on one task inside a one-agent Crew and return the raw text."""
    agent = build_agent(name)
    task = Task(description=description, expected_output=expected_output, agent=agent)
    crew = Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)
    # A worker thread avoids "event loop already running" errors in notebooks and web frameworks.
    with ThreadPoolExecutor(max_workers=1) as pool:
        result = pool.submit(crew.kickoff).result()
    return getattr(result, "raw", str(result))


def extract_json(text):
    text = str(text).strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        text = text[start:end + 1]
    return json.loads(text)
