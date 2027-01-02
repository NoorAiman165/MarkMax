"""Chat logic for MarkMax. Understands messages and calls the same code the old tabbed app used."""
import re
from datetime import date, timedelta

import database
from agents import GeminiLLM, extract_json, llm_enabled
from flow import intake_from_text, run_markmax

TASK_TYPES = ["Coding", "Report", "Research", "Presentation", "Study", "Other"]
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
HELP = """I'm MarkMax. You can tell me things like:

- **add assignment** (I'll ask for the details)
- **show assignments** / **delete** an assignment
- **I can study 3 hours a day for 7 days from tomorrow** / **show availability**
- **generate plan** / **show plan**
- **log hours** (actual time spent)
- **history** (previous planning runs)

Attach a PDF brief with the paperclip. Type **cancel** to stop a question."""


def text(msg):
    return ("text", msg)


def table(rows):
    return ("table", rows)


# ------------------------------------------------------------------ parsers (raise ValueError)
def parse_date(s):
    s, today = s.strip().lower(), date.today()
    if s in ("today", "tomorrow"):
        return today + timedelta(days=s == "tomorrow")
    if m := re.fullmatch(r"in (\d{1,3}) days?", s):
        return today + timedelta(days=int(m[1]))
    if s in WEEKDAYS:
        return today + timedelta(days=(WEEKDAYS.index(s) - today.weekday()) % 7)
    if m := re.fullmatch(r"(\d{1,2}) ([a-z]{3,9})|([a-z]{3,9}) (\d{1,2})", s):
        day, month = int(m[1] or m[4]), (m[2] or m[3])[:3]
        if month in MONTHS:
            d = date(today.year, MONTHS.index(month) + 1, day)
            return d if d >= today else d.replace(year=d.year + 1)
    return date.fromisoformat(s)


def future_date(s):
    d = parse_date(s)
    if d < date.today():
        raise ValueError
    return d.isoformat()


def number(low, high=10000):
    def parse(s):
        m = re.fullmatch(r"\s*(\d+(?:\.\d+)?|\.\d+)\s*(?:h|hrs?|hours?|marks?|days?)?\s*", s.lower())
        if not m or not low <= float(m[1]) <= high:
            raise ValueError
        return float(m[1])
    return parse


def required(s):
    if not s.strip():
        raise ValueError
    return s.strip()


def task_type(s):
    s = s.strip().lower()
    for i, t in enumerate(TASK_TYPES, 1):
        if s in (t.lower(), str(i)):
            return t
    raise ValueError


def yes_no(s):
    s = s.strip().lower()
    if s in ("yes", "y", "save", "ok"):
        return True
    if s in ("no", "n"):
        return False
    raise ValueError


SLOTS = {
    "add": [("name", "What's the assignment name?", required),
            ("course", "Which course is it for?", required),
            ("deadline", "When is the deadline? (2027-01-15, 15 Jan, friday, in 5 days)", future_date),
            ("weight", "How many marks is it worth? (at least 0.5)", number(0.5)),
            ("task_type", "What type? " + ", ".join(TASK_TYPES), task_type),
            ("estimated_hours", "How many hours do you think it will take? (at least 0.25)", number(0.25))],
    "availability": [("per_day", "How many free study hours per day? (0 to 24)", number(0, 24)),
                     ("days", "For how many days? (1 to 30)", number(1, 30)),
                     ("start", "Starting when? (today, tomorrow, or a date)", future_date)],
    "log": [("assignment", "Which assignment did you work on?", None),
            ("actual", "How many hours did it actually take? (at least 0.1)", number(0.1))],
    "delete": [("assignment", "Which assignment should I delete?", None),
               ("confirm", "Delete it? (yes/no)", yes_no)],
}


class ChatBot:
    def __init__(self, student_id):
        self.sid = student_id
        self.use_llm = None
        self.pending = None      # {"flow": str, "data": dict}
        self.last_result = None
        self.queue = []          # assignments from a PDF still to be asked about

    def _llm_enabled(self):
        return llm_enabled() if self.use_llm is None else self.use_llm

    # -------------------------------------------------------------- conversation
    def reply(self, message):
        msg = message.strip()
        low = msg.lower()
        if low in ("cancel", "stop", "never mind"):
            self.pending, self.queue = None, []
            return [text("Cancelled.")]
        if self.pending:
            return self._answer(msg)
        intent = self._intent(low)
        fields = {}
        if self._llm_enabled() and intent in (None, "add"):
            intent, fields = self._ask_llm(msg, intent)
        if intent in ("add", "availability", "log", "delete"):
            return self._begin(intent, msg, fields)
        actions = {"list": self._list, "show_availability": self._show_availability,
                   "plan": self._plan, "show_plan": self._show_plan, "history": self._history}
        return actions[intent]() if intent in actions else [text(HELP)]

    def _intent(self, low):
        def has(pattern):
            return re.search(rf"\b(?:{pattern})\b", low)
        if has("help|hi|hello"):
            return "help"
        if has("delete|remove"):
            return "delete"
        if has("history|previous|past runs"):
            return "history"
        if has("add|new assignment"):
            return "add"
        if has("log|actual|spent"):
            return "log"
        if has(r"(?:\d\s*h|hrs?|hours?) (?:a|per|each) day"):
            return "availability"
        if has("availability|available|free|can study"):
            return "show_availability" if has("show|list|what") else "availability"
        if has("show plan|my plan|last plan"):
            return "show_plan"
        if has("plan|schedule"):
            return "plan"
        if has("assignments?"):
            return "list"
        return None

    def _ask_llm(self, msg, fallback):
        prompt = (f"Today is {date.today()}. Classify this message to a study planner. Return ONLY JSON "
                  '{"intent":"add|list|delete|availability|show_availability|plan|show_plan|log|history|help",'
                  '"fields":{}}. For add, fields may hold name, course, deadline (YYYY-MM-DD), weight, '
                  "task_type, estimated_hours. Include only what the message states.\nMessage: " + msg)
        try:
            data = extract_json(GeminiLLM().call(prompt))
            return data.get("intent") or fallback, data.get("fields") or {}
        except Exception:
            return fallback, {}      # same as the rest of MarkMax: fall back to code

    def _begin(self, flow, msg, fields):
        data = {}
        if flow in ("delete", "log"):
            rows = database.list_assignments(self.sid)
            if not rows:
                return [text("You have no assignments yet. Type **add assignment**.")]
            if found := [a for a in rows if a["name"].lower() in msg.lower()]:
                data["assignment"] = max(found, key=lambda a: len(a["name"]))
        if flow == "availability":
            low = msg.lower()
            for key, pattern in (("per_day", r"(\d+(?:\.\d+)?)\s*(?:h\b|hrs?\b|hours?)"),
                                 ("days", r"(\d+)\s*days?"),
                                 ("start", r"(?:from|starting) (today|tomorrow|\d{4}-\d\d-\d\d|\d{1,2} [a-z]+|[a-z]+day)")):
                if m := re.search(pattern, low):
                    fields[key] = m[1]
        if flow == "availability" and {"per_day", "days"} <= fields.keys():
            fields.setdefault("start", "today")
        for key, _, parse in SLOTS[flow]:
            if parse and fields.get(key) not in (None, ""):
                try:
                    data[key] = parse(str(fields[key]))
                except ValueError:
                    pass
        self.pending = {"flow": flow, "data": data}
        return self._next()

    def _next(self):
        flow, data = self.pending["flow"], self.pending["data"]
        for key, question, _ in SLOTS[flow]:
            if key not in data:
                if key == "assignment":
                    rows = database.list_assignments(self.sid)
                    question += "\n\n" + "\n".join(f"{i}. {a['name']} ({a['course']})" for i, a in enumerate(rows, 1))
                if hint := self.pending.get("suggest", {}).get(key):
                    question += f"\n\nFrom the brief: **{hint}**. Type **ok** to keep it, or type the correct value."
                return [text(question)]
        self.pending = None
        return getattr(self, "_do_" + flow)(data)

    def _answer(self, msg):
        data = self.pending["data"]
        key, _, parse = next(s for s in SLOTS[self.pending["flow"]] if s[0] not in data)
        hint = self.pending.get("suggest", {}).get(key)
        if hint and msg.lower() in ("ok", "yes"):
            msg = hint
        try:
            if key == "assignment":
                rows = database.list_assignments(self.sid)
                if msg.isdigit() and 0 < int(msg) <= len(rows):
                    data[key] = rows[int(msg) - 1]
                else:
                    data[key] = next(a for a in rows if a["name"].lower() == msg.lower())
            else:
                data[key] = parse(msg)
        except (ValueError, StopIteration):
            return [text("I couldn't use that answer. Try again, or type **cancel**.")] + self._next()
        return self._next()

    # -------------------------------------------------------------- actions
    def _do_add(self, d):
        database.add_assignment(self.sid, d)
        saved = [text(f"Saved **{d['name']}** ({d['course']}), due {d['deadline']}, {d['weight']:g} marks, "
                      f"{d['estimated_hours']:g}h estimated.")]
        return saved + (self._ask_about_next() if self.queue else [])

    def _ask_about_next(self):
        found = self.queue.pop(0)
        hints = {}
        for key, _, parse in SLOTS["add"]:       # keep only values that pass the normal checks
            if found.get(key) not in (None, ""):
                try:
                    parse(str(found[key]))
                    hints[key] = str(found[key])
                except ValueError:
                    pass
        self.pending = {"flow": "add", "data": {}, "suggest": hints}
        return self._next()

    def _do_availability(self, d):
        start = date.fromisoformat(d["start"])
        for i in range(int(d["days"])):
            database.save_availability(self.sid, (start + timedelta(days=i)).isoformat(), d["per_day"])
        return [text(f"Saved {d['per_day']:g}h per day for {int(d['days'])} day(s) from {d['start']}.")]

    def _do_log(self, d):
        a = d["assignment"]
        database.add_history(self.sid, a["course"], a["task_type"], a["estimated_hours"], d["actual"])
        return [text(f"Logged {d['actual']:g}h for **{a['name']}**. Future {a['task_type']} estimates will use it.")]

    def _do_delete(self, d):
        if not d["confirm"]:
            return [text("Kept it.")]
        database.delete_assignment(self.sid, d["assignment"]["assignment_id"])
        return [text(f"Deleted **{d['assignment']['name']}**.")]

    def _list(self):
        rows = database.list_assignments(self.sid)
        return [text("Your saved assignments:"), table(rows)] if rows else [text("No assignments yet.")]

    def _show_availability(self):
        avail = database.get_availability(self.sid, start_date=date.today().isoformat())
        if not avail:
            return [text("No free hours saved yet. Try: **3 hours a day for 7 days**.")]
        return [table([{"Date": k, "Free hours": v} for k, v in avail.items()])]

    def _plan(self):
        today = date.today().isoformat()
        open_tasks = [a for a in database.list_assignments(self.sid) if a["deadline"] >= today]
        availability = database.get_availability(self.sid, start_date=today)
        if not open_tasks:
            return [text("Add at least one assignment with a deadline today or later.")]
        if not availability:
            return [text("Tell me your free study hours first, e.g. **3 hours a day for 7 days**.")]
        ratios = {a["task_type"]: database.history_ratio(self.sid, a["task_type"]) for a in open_tasks}
        keys = ("name", "course", "deadline", "weight", "task_type", "estimated_hours")
        result = run_markmax(
            [{k: a[k] for k in keys} for a in open_tasks],
            availability,
            ratios,
            use_llm=self._llm_enabled(),
        )
        run_id = database.save_planning_run(self.sid, result["status"], result["rounds"], result["plan"],
                                            "\n".join(result["notes"] + result["reasons"]))
        database.save_reviews(run_id, result["reviews"])
        self.last_result = result
        return self._show_plan()

    def _show_plan(self):
        r = self.last_result
        if not r:
            return [text("No plan in this chat yet. Type **generate plan**.")]
        head = (f"Plan approved after {r['rounds']} scheduler round(s)." if r["approved"] else
                "No valid plan was found. The free hours or deadlines make this workload infeasible.")
        out = [text(f"{head} LLM agents used: {r['llm_used']}."), text("**Priority ranking**"), table([{
            "Assignment": t["name"], "Course": t["course"], "Deadline": t["deadline"],
            "Expected marks": t["weight"], "Estimated hours": t["estimated_hours"], "History ratio": t.get("ratio"),
            "Realistic hours": t["realistic_hours"], "Marks/hour": round(t["priority_score"], 2)}
            for t in r["tasks"]]), text("**Daily plan**")]
        out.append(table(r["plan"]) if r["plan"] else text("No schedule items could be allocated."))
        if r["reasons"]:
            out.append(text("**Critic feedback**\n\n" + "\n".join(f"- {x}" for x in r["reasons"])))
        log = [f"Round {v['round']}: {'approved' if v['approved'] else 'rejected'} {'; '.join(v['reasons'])}"
               for v in r["reviews"]] + r["notes"]
        out.append(("log", "\n".join(f"- {x}" for x in log)))
        return out

    def _history(self):
        runs = database.recent_runs(self.sid)
        return [table(runs)] if runs else [text("No previous planning runs.")]

    # -------------------------------------------------------------- PDF briefs
    def read_brief(self, brief):
        out, items = [("brief", brief)], []
        if not brief:
            out.append(text("I found no selectable text (scanned PDFs need OCR), so I'll ask you instead."))
        elif self._llm_enabled():
            try:
                items = [a for a in intake_from_text(brief).get("assignments", []) if isinstance(a, dict)]
            except Exception as exc:
                out.append(text(f"The Intake Agent failed, so I'll ask you instead: {exc}"))
        else:
            out.append(text("Gemini is off, so I can't fill in details from the PDF. I'll ask you instead."))
        self.queue = items or [{}]
        out.append(text(f"Let's go through {len(self.queue)} assignment(s). Type **cancel** to stop."))
        return out + self._ask_about_next()
