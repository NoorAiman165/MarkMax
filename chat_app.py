"""MarkMax web app. Run: streamlit run chat_app.py"""
from datetime import date, timedelta

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

import database  # noqa: E402
import ui  # noqa: E402
from agents import llm_enabled  # noqa: E402
from chatbot import HELP, TASK_TYPES, ChatBot, text  # noqa: E402
from flow import run_markmax  # noqa: E402
from pdf_reader import extract_pdf_text  # noqa: E402

st.set_page_config(page_title="MarkMax", page_icon="🎯", layout="wide", initial_sidebar_state="expanded")
ui.setup()

if not st.session_state.get("entered"):
    ui.splash()
    if st.button("Enter MarkMax", key="enter", type="primary", width="stretch"):
        st.session_state.entered = True
        st.rerun()
    st.stop()

if "bot" not in st.session_state:
    try:
        database.initialize_database()
        st.session_state.bot = ChatBot(database.get_or_create_student("MarkMax Student"))
    except Exception as exc:
        st.error("Could not connect to MySQL. Check that the server is running and .env is correct, "
                 "or run: python check_setup.py")
        st.code(str(exc))
        st.stop()
    st.session_state.messages = [("assistant", [text(HELP)])]

bot = st.session_state.bot
sid = bot.sid
today = date.today().isoformat()


def load():
    """Current open assignments and free hours from today onwards."""
    tasks = [a for a in database.list_assignments(sid) if a["deadline"] >= today]
    return tasks, database.get_availability(sid, start_date=today)


def fingerprint(tasks, availability):
    ratios = [database.history_ratio(sid, a["task_type"]) for a in tasks]
    return repr((tasks, availability, ratios))


def notify(message):
    st.session_state.flash = message
    st.rerun()


def generate(tasks, availability, use_llm):
    ratios = {a["task_type"]: database.history_ratio(sid, a["task_type"]) for a in tasks}
    keys = ("name", "course", "deadline", "weight", "task_type", "estimated_hours")
    result = run_markmax([{k: a[k] for k in keys} for a in tasks], availability, ratios, use_llm=use_llm)
    run_id = database.save_planning_run(sid, result["status"], result["rounds"], result["plan"],
                                        "\n".join(result["notes"] + result["reasons"]))
    database.save_reviews(run_id, result["reviews"])
    bot.last_result = result
    st.session_state.plan_for = fingerprint(tasks, availability)


# ------------------------------------------------------------------ dashboard
def dashboard():
    tasks, availability = load()
    ui.hero("Dashboard")
    ui.steps(bool(tasks), bool(availability), bool(bot.last_result))
    if not tasks:
        st.info("Add your first assignment to get started.", icon="👋")
        st.page_link(PAGES[1], label="Add an assignment", icon="➕")
        return

    free = sum(availability.values())
    estimated = sum(a["estimated_hours"] * database.history_ratio(sid, a["task_type"]) for a in tasks)
    nearest = min(tasks, key=lambda a: a["deadline"])
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Open assignments", len(tasks), border=True)
    c2.metric("Marks at stake", f"{sum(a['weight'] for a in tasks):g}", border=True)
    c3.metric("Hours needed / free", f"{estimated:.1f} / {free:g}", border=True,
              help="Needed hours are your estimates corrected by your own history.")
    days = (date.fromisoformat(nearest["deadline"]) - date.today()).days
    c4.metric("Next deadline", "Today" if days == 0 else f"{days} day{'s' if days != 1 else ''}",
              help=nearest["name"], border=True)

    if not availability:
        st.warning("Tell MarkMax when you are free before generating a plan.", icon="🕒")
        st.page_link(PAGES[2], label="Set study time", icon="🕒")
        return

    left, right = st.columns([1, 2], vertical_alignment="center")
    use_llm = right.toggle("Use Gemini agents", value=False, disabled=not llm_enabled(),
                           help="Adds AI explanations. Each plan uses several requests from your daily quota.")
    if left.button("Generate plan", type="primary", icon="✨", width="stretch"):
        with st.spinner("Five agents are building and checking your plan..."):
            try:
                generate(tasks, availability, use_llm)
            except Exception as exc:
                st.error(f"Could not generate the plan: {exc}")

    result = bot.last_result
    if not result:
        pass
        return
    if st.session_state.get("plan_for") not in (None, fingerprint(tasks, availability)):
        st.warning("Your data changed since this plan was made. Generate it again.", icon="🔄")

    if result["approved"]:
        st.success(f"Plan approved by the Critic after {result['rounds']} round(s). Everything fits.", icon="✅")
    else:
        st.error("Not everything fits in your free time. The highest-value work is planned first.", icon="⚠️")
        with st.expander("What is missing"):
            for reason in result["reasons"]:
                st.write("•", reason)
    if result["llm_errors"]:
        st.warning("Gemini was unavailable for some steps, so MarkMax used its own calculations.")

    names = [t["name"] for t in result["tasks"]]
    colour = ui.colours(names)
    planned = {n: round(sum(float(i["hours"]) for i in result["plan"] if i["assignment_name"] == n), 2)
               for n in names}
    order, daily, log = st.tabs(["🎯 What to do first", "📅 Day by day", "🤖 How the agents decided"])
    with order:
        for rank, task in enumerate(result["tasks"], 1):
            ui.task_card(rank, task, planned[task["name"]], colour[task["name"]])
    with daily:
        if not result["plan"]:
            st.info("No study hours could be allocated.")
        else:
            ui.plan_chart(result["plan"], availability, names)
            rows = [{"Date": date.fromisoformat(i["date"]), "Assignment": i["assignment_name"], "Hours": i["hours"]}
                    for i in result["plan"]]
            st.dataframe(rows, hide_index=True, width="stretch",
                         column_config={"Date": st.column_config.DateColumn(format="ddd, D MMM")})
            csv = "date,assignment,hours\n" + "".join(
                '{},"{}",{}\n'.format(i["date"], i["assignment_name"].replace('"', '""'), i["hours"])
                for i in result["plan"])
            st.download_button("Download plan (CSV)", csv, "markmax_plan.csv", "text/csv", icon="⬇️")
    with log:
        for review in result["reviews"]:
            state = "approved" if review["approved"] else "rejected"
            st.markdown(f"**Critic, round {review['round']}:** {state}")
        for note in result["notes"]:
            st.write("•", note)


# ---------------------------------------------------------------- assignments
def assignments():
    ui.hero("Assignments")
    with st.form("add", clear_on_submit=True, border=True):
        a, b = st.columns([3, 2])
        name = a.text_input("Assignment name", placeholder="e.g. Database lab report")
        course = b.text_input("Course", placeholder="e.g. Databases")
        c, d, e, f = st.columns(4)
        deadline = c.date_input("Deadline", value=date.today() + timedelta(days=7), min_value=date.today())
        weight = d.number_input("Marks", min_value=0.5, value=10.0, step=0.5)
        kind = e.selectbox("Type", TASK_TYPES)
        hours = f.number_input("Estimated hours", min_value=0.25, value=3.0, step=0.25)
        if st.form_submit_button("Add assignment", type="primary", icon="➕"):
            if not name.strip() or not course.strip():
                st.error("Enter both the assignment name and the course.")
            else:
                database.add_assignment(sid, {"name": name.strip(), "course": course.strip(),
                                              "deadline": deadline.isoformat(), "weight": weight,
                                              "task_type": kind, "estimated_hours": hours})
                notify(f"Added {name.strip()}")

    rows = database.list_assignments(sid)
    if not rows:
        st.info("Nothing here yet.")
        return
    st.subheader(f"Saved ({len(rows)})")
    shown = [{"Assignment": r["name"], "Course": r["course"], "Deadline": date.fromisoformat(r["deadline"]),
              "Marks": r["weight"], "Type": r["task_type"], "Estimate (h)": r["estimated_hours"],
              "Status": "Overdue" if r["deadline"] < today else "Open"} for r in rows]
    st.dataframe(shown, hide_index=True, width="stretch",
                 column_config={"Deadline": st.column_config.DateColumn(format="ddd, D MMM YYYY")})

    by_id = {r["assignment_id"]: r for r in rows}
    label = lambda i: f"{by_id[i]['name']} ({by_id[i]['course']})"  # noqa: E731
    finished, remove = st.columns(2)
    with finished.container(border=True):
        st.markdown("**Finished one? Log the real time**")
        chosen = st.selectbox("Finished assignment", list(by_id), format_func=label, key="log_pick")
        actual = st.number_input("Total hours it took", min_value=0.1, value=2.0, step=0.25)
        if st.button("Save hours", icon="⏱️"):
            r = by_id[chosen]
            database.add_history(sid, r["course"], r["task_type"], r["estimated_hours"], actual)
            notify(f"Logged {actual:g}h for {r['name']}")
    with remove.container(border=True):
        st.markdown("**Remove an assignment**")
        st.caption("This cannot be undone.")
        doomed = st.selectbox("Assignment to delete", list(by_id), format_func=label, key="delete_pick")
        sure = st.checkbox("Yes, delete it")
        if st.button("Delete", icon="🗑️", disabled=not sure):
            database.delete_assignment(sid, doomed)
            notify("Assignment deleted")


# ----------------------------------------------------------------- study time
def study_time():
    ui.hero("Study time")
    with st.form("free", border=True):
        a, b, c = st.columns(3)
        start = a.date_input("Start date", value=date.today(), min_value=date.today())
        count = b.number_input("Number of days", min_value=1, max_value=30, value=7)
        per_day = c.number_input("Free hours per day", min_value=0.0, max_value=24.0, value=3.0, step=0.5)
        if st.form_submit_button("Save", type="primary", icon="💾"):
            for i in range(int(count)):
                database.save_availability(sid, (start + timedelta(days=i)).isoformat(), per_day)
            notify("Study time saved")
    availability = database.get_availability(sid, start_date=today)
    if not availability:
        st.info("No free hours saved yet.")
        return
    st.metric("Total free hours ahead", f"{sum(availability.values()):g}", border=True)
    st.bar_chart([{"Day": d, "Free hours": h} for d, h in availability.items()], x="Day", y="Free hours",
                 color=ui.accent(), height=280)


# ------------------------------------------------------------------ assistant
def show(role, blocks):
    with st.chat_message(role):
        for kind, content in blocks:
            if kind == "table":
                st.dataframe(content, width="stretch", hide_index=True)
            elif kind == "log":
                with st.expander("Critic reviews and agent log"):
                    st.markdown(content)
            elif kind == "brief":
                with st.expander("Extracted text"):
                    st.text(content)
            else:
                st.markdown(content)


def assistant():
    ui.hero("Assistant")
    suggestions = ["show assignments", "generate plan", "add assignment"]
    clicked = None
    for column, suggestion in zip(st.columns(len(suggestions)), suggestions):
        if column.button(suggestion.capitalize(), width="stretch"):
            clicked = suggestion
    for role, blocks in st.session_state.messages:
        show(role, blocks)
    prompt = st.chat_input("Message MarkMax", accept_file=True, file_type=["pdf"])
    if not (prompt or clicked):
        return
    said = clicked or prompt.text or "Uploaded a PDF brief"
    st.session_state.messages.append(("user", [text(said)]))
    show("user", [text(said)])
    with st.spinner("Working..."):
        try:
            if prompt and prompt.files:
                bot.pending = None
                answer = bot.read_brief(extract_pdf_text(prompt.files[0]))
            else:
                before = bot.last_result
                answer = bot.reply(said)
                if bot.last_result is not before:
                    st.session_state.plan_for = fingerprint(*load())
        except Exception as exc:
            bot.pending = None
            answer = [text(f"Something went wrong: {exc}")]
    st.session_state.messages.append(("assistant", answer))
    show("assistant", answer)


# -------------------------------------------------------------------- history
def history():
    ui.hero("History")
    runs = database.recent_runs(sid, 20)
    if not runs:
        st.info("No plans yet.")
        return
    a, b = st.columns(2)
    a.metric("Plans shown", len(runs), border=True)
    b.metric("Approved", sum(r["status"] == "approved" for r in runs), border=True)
    st.dataframe([{"Created": r["created_at"], "Result": "Approved" if r["status"] == "approved" else "Did not fit",
                   "Rounds": r["scheduler_rounds"]} for r in runs], hide_index=True, width="stretch",
                 column_config={"Created": st.column_config.DatetimeColumn(format="D MMM, HH:mm")})
    with st.expander("Notes from the latest run"):
        st.text(runs[0]["critic_notes"] or "No notes.")


PAGES = [st.Page(dashboard, title="Dashboard", icon="📊", default=True),
         st.Page(assignments, title="Assignments", icon="📝"),
         st.Page(study_time, title="Study time", icon="🕒"),
         st.Page(assistant, title="Assistant", icon="💬"),
         st.Page(history, title="History", icon="🗂️")]

page = st.navigation(PAGES)
st.logo("assets/logo.svg", size="large")
with st.sidebar:
    st.caption("🟢 Gemini ready" if llm_enabled() else "⚪ Offline mode")
if "flash" in st.session_state:
    st.toast(st.session_state.pop("flash"), icon="✅")
page.run()
