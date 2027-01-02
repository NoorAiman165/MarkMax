import os
from datetime import date, timedelta

import streamlit as st
from dotenv import load_dotenv

load_dotenv()

import database  # noqa: E402
import ui  # noqa: E402
from agents import llm_enabled  # noqa: E402
from flow import intake_from_text, run_markmax  # noqa: E402
from pdf_reader import extract_pdf_text  # noqa: E402

TASK_TYPES = ["Coding", "Report", "Research", "Presentation", "Study", "Other"]

st.set_page_config(page_title="MarkMax", page_icon="📚", layout="wide")
ui.setup()

if not st.session_state.get("_database_ready"):
    try:
        database.initialize_database()
        st.session_state["_database_ready"] = True
    except Exception as exc:
        st.error("Could not connect to MySQL. Check that MySQL Server is running and that .env has the right "
                 "password. You can test the connection with: python check_setup.py")
        st.code(str(exc))
        st.stop()

user = ui.require_auth(database)
if user is None:
    st.stop()
student_id = user["student_id"]

st.title("MarkMax", icon=":material/menu_book:")
st.caption("Multi-agent assignment prioritisation and deadline-aware study planning")

ui.account_sidebar(user)
with st.sidebar:
    st.header("Configuration")
    st.write("Database: MySQL")
    st.write("Gemini agents:", "Enabled" if llm_enabled() else "Off (offline mode)")
    st.caption("Offline mode uses only the deterministic Python logic and makes no model calls.")

tab1, tab2, tab3, tab4 = st.tabs(["Assignments", "Availability", "Generate plan", "History & evaluation"])

# ---------------------------------------------------------------- assignments
with tab1:
    st.subheader("Add an assignment")
    with st.form("assignment_form"):
        c1, c2 = st.columns(2)
        name = c1.text_input("Assignment name")
        course = c2.text_input("Course")
        c3, c4, c5 = st.columns(3)
        deadline = c3.date_input("Deadline", value=date.today() + timedelta(days=7))
        weight = c4.number_input("Expected marks (weight)", min_value=0.5, value=10.0, step=0.5)
        task_type = c5.selectbox("Task type", TASK_TYPES)
        estimated = st.number_input("Your estimated effort (hours)", min_value=0.25, value=3.0, step=0.25)
        if st.form_submit_button("Save assignment"):
            if not name.strip() or not course.strip():
                st.error("Enter both assignment name and course.")
            elif deadline < date.today():
                st.error("Choose a deadline that is today or later.")
            else:
                database.add_assignment(student_id, {
                    "name": name.strip(), "course": course.strip(), "deadline": deadline.isoformat(),
                    "weight": weight, "task_type": task_type, "estimated_hours": estimated})
                st.success("Assignment saved in MySQL.")
                st.rerun()

    st.subheader("Upload assignment brief (PDF)")
    pdf = st.file_uploader("Choose a text-based PDF", type=["pdf"])
    if pdf is not None and st.button("Extract brief text"):
        try:
            st.session_state["brief_text"] = extract_pdf_text(pdf)
            st.session_state.pop("parsed", None)
        except Exception as exc:
            st.error(f"PDF extraction failed: {exc}")
    if st.session_state.get("brief_text"):          # shown outside the button so later clicks still work
        st.text_area("Extracted text", st.session_state["brief_text"], height=200)
        if llm_enabled():
            if st.button("Ask Intake Agent to structure this brief"):
                with st.spinner("Intake agent is reading the brief..."):
                    try:
                        st.session_state["parsed"] = intake_from_text(st.session_state["brief_text"])
                    except Exception as exc:
                        st.error(f"Intake agent failed: {exc}")
        else:
            st.info("Set USE_LLM=true and add a Gemini key in .env to use the Intake Agent. "
                    "You can still enter the assignment details manually above.")
    parsed = st.session_state.get("parsed")
    if parsed:
        st.write("Intake Agent result (check it before saving):")
        st.json(parsed)
        items = parsed.get("assignments", []) if isinstance(parsed, dict) else []
        ready = [a for a in items if all(a.get(k) for k in ("name", "deadline", "weight", "estimated_hours"))]
        if ready and st.button(f"Save {len(ready)} complete assignment(s)"):
            for a in ready:
                database.add_assignment(student_id, {
                    "name": a["name"], "course": a.get("course") or "General", "deadline": a["deadline"],
                    "weight": float(a["weight"]), "task_type": a.get("task_type") or "Other",
                    "estimated_hours": float(a["estimated_hours"])})
            st.session_state.pop("parsed", None)
            st.rerun()
        if len(ready) < len(items):
            st.warning("Some assignments are missing fields and will not be saved. Add them manually above.")

    st.subheader("Saved assignments")
    assignments = database.list_assignments(student_id)
    if assignments:
        st.dataframe(assignments, width="stretch", hide_index=True)
        selected = st.selectbox("Select assignment to delete", options=[a["assignment_id"] for a in assignments],
                                format_func=lambda x: next(a["name"] for a in assignments if a["assignment_id"] == x))
        if st.button("Delete selected assignment"):
            database.delete_assignment(student_id, selected)
            st.rerun()
    else:
        st.info("No assignments yet. Add one above.")

# --------------------------------------------------------------- availability
with tab2:
    st.subheader("Set your available study hours")
    with st.form("availability_form"):
        c1, c2, c3 = st.columns(3)
        start_day = c1.date_input("Start date", value=date.today())
        n_days = c2.number_input("Number of days", min_value=1, max_value=30, value=7, step=1)
        per_day = c3.number_input("Free study hours per day", min_value=0.0, max_value=24.0, value=3.0, step=0.5)
        if st.form_submit_button("Save availability for these days"):
            for i in range(int(n_days)):
                database.save_availability(student_id, (start_day + timedelta(days=i)).isoformat(), per_day)
            st.success("Availability saved.")
    st.caption("To change a single day, save that day again with 1 day and the new hours.")
    avail = database.get_availability(student_id, start_date=date.today().isoformat())
    if avail:
        st.dataframe([{"Date": k, "Free hours": v} for k, v in avail.items()], width="stretch", hide_index=True)
    else:
        st.info("Add the hours you can study on each date.")

# ----------------------------------------------------------------------- plan
with tab3:
    st.subheader("Generate a study plan")
    assignments = database.list_assignments(student_id)
    availability = database.get_availability(student_id, start_date=date.today().isoformat())
    if st.button("Generate MarkMax plan", type="primary"):
        today = date.today().isoformat()
        open_tasks = [a for a in assignments if a["deadline"] >= today]
        if not open_tasks:
            st.error("Add at least one assignment with a deadline today or later.")
        elif not availability:
            st.error("Add available study hours first (from today onwards).")
        else:
            ratios = {a["task_type"]: database.history_ratio(student_id, a["task_type"]) for a in open_tasks}
            tasks = [{k: a[k] for k in ("name", "course", "deadline", "weight", "task_type", "estimated_hours")}
                     for a in open_tasks]
            with st.spinner("Running the five-agent pipeline and Critic checks..."):
                result = run_markmax(tasks, availability, ratios)
            run_id = database.save_planning_run(student_id, result["status"], result["rounds"], result["plan"],
                                                "\n".join(result["notes"] + result["reasons"]))
            database.save_reviews(run_id, result["reviews"])
            st.session_state["last_result"] = result

    result = st.session_state.get("last_result")
    if result:
        if result["approved"]:
            st.success(f"Plan approved after {result['rounds']} scheduler round(s).")
        else:
            st.warning("No valid plan was found. The free hours or deadlines make this workload infeasible.")
        st.write("LLM agents used:", result["llm_used"])
        st.subheader("Priority ranking")
        st.dataframe([{
            "Assignment": t["name"], "Course": t["course"], "Deadline": t["deadline"],
            "Expected marks": t["weight"], "Estimated hours": t["estimated_hours"],
            "History ratio": t.get("ratio"), "Realistic hours": t["realistic_hours"],
            "Marks/hour": round(t["priority_score"], 2)} for t in result["tasks"]],
            width="stretch", hide_index=True)
        st.subheader("Daily plan")
        if result["plan"]:
            st.dataframe(result["plan"], width="stretch", hide_index=True)
        else:
            st.info("No schedule items could be allocated.")
        if result["reasons"]:
            st.subheader("Critic feedback")
            for reason in result["reasons"]:
                st.error(reason)
        with st.expander("Critic reviews and agent log"):
            for review in result["reviews"]:
                st.write(f"Round {review['round']}: {'approved' if review['approved'] else 'rejected'}")
                for reason in review["reasons"]:
                    st.write("   -", reason)
            for note in result["notes"]:
                st.write("•", note)

# -------------------------------------------------------------------- history
with tab4:
    st.subheader("Log actual hours")
    assignments = database.list_assignments(student_id)
    if assignments:
        with st.form("actual_hours_form"):
            chosen = st.selectbox("Assignment", assignments, format_func=lambda a: a["name"])
            actual = st.number_input("Actual hours spent", min_value=0.1, value=2.0, step=0.25)
            if st.form_submit_button("Save actual hours"):
                database.add_history(student_id, chosen["course"], chosen["task_type"],
                                     chosen["estimated_hours"], actual)
                st.success("Saved. Future estimates for this task type will use this history.")
    else:
        st.info("Add an assignment first.")
    st.subheader("Previous planning runs")
    try:
        runs = database.recent_runs(student_id)
        if runs:
            st.dataframe(runs, width="stretch", hide_index=True)
        else:
            st.info("No previous planning runs.")
    except Exception as exc:
        st.warning(str(exc))
