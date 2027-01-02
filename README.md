# MarkMax: multi-agent assignment triage (CrewAI + MySQL + Streamlit)

MarkMax ranks a student's assignments by expected marks per hour of effort, corrects optimistic time
estimates with the student's own history, and builds a deadline-safe study plan.

## Student accounts
Create an account with your name, university email, and a password when you first open MarkMax.
Each account has its own assignments, availability, study history, and planning runs. Passwords
are stored as salted PBKDF2 hashes. Existing student records remain in the database; records created
by the old shared demo profile are not automatically assigned to a new account.

## Interactive simulation
Open **Simulation** in the Streamlit app to compare four planners on synthetic semesters. The controls
adjust available study time, assignment count, effort uncertainty, and history size. Results are
algorithmic simulations only—not real-student findings or Gemini evaluations.

## How it works
Five CrewAI agents (Intake, Estimator, Prioritiser, Scheduler, Critic) run inside a CrewAI Flow:

    Intake -> Estimator -> Prioritiser -> Scheduler -> Critic --approved--> done
                                              ^------rejected, with reasons (max 3 rounds)

- Code is authoritative for numbers: historical ratio, marks/hour ranking, scheduling and the validator
  (`validator.py`) that approves or rejects a plan. Agents explain results or propose a plan; they cannot override code.
- Round 1 uses a fast priority-greedy scheduler. If the validator rejects the plan, the Scheduler is called again with
  the Critic's reasons and switches to a feasibility-aware repair mode. An impossible workload is reported as infeasible.
- Offline mode (`USE_LLM=false`): no Gemini calls, only the deterministic logic. Gemini mode (`USE_LLM=true`):
  the agents run through Gemini; any Gemini failure is recorded and the code result is used, so the app never crashes.

## Files
agents.py (agents + Gemini wrapper) | flow.py (Flow + Critic loop) | scheduler.py | validator.py | database.py (MySQL) |
pdf_reader.py | app.py (Streamlit) | demo.py | eval.py | check_setup.py | schema.sql | tests/

## Run (Windows, Python 3.13)
    py -3.13 -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    copy .env.example .env        (then edit .env: set MYSQL_PASSWORD)
    python check_setup.py         (fix every [FAIL] line)
    python -m pytest              (tests, no MySQL or Gemini needed)
    python demo.py                (needs MySQL; use `python demo.py --no-db` without it)
    python eval.py 30             (simulation; no MySQL, no Gemini)
    streamlit run chat_app.py

## Gemini (optional)
Create a key at https://aistudio.google.com/apikey, then in `.env` set `GEMINI_API_KEY=...` and `USE_LLM=true`.
Run `python check_setup.py`: it finds a Gemini model that works for your key and tells you what to put in `GEMINI_MODEL`.
`python eval.py 10 --llm` runs the MarkMax column through Gemini. Report that separately from the simulation.

## Evaluation honesty
`python eval.py` is a simulation: it compares Baseline (trusts estimates, one pass), History-only and full MarkMax
(history + Critic loop) on generated semesters with hidden true hours. Do not report it as a Gemini or real-student result.
Never commit or share `.env`.
