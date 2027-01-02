
"""Look and feel for the MarkMax app: styles, small HTML components and charts."""
from datetime import date
from html import escape

import altair as alt
import streamlit as st

from auth import hash_password, validate_registration

PALETTE = ["#6B8E00", "#0284C7", "#EA580C", "#DB2777", "#7C3AED", "#059669", "#A16207", "#DC2626"]

CSS = """
<style>

/* =========================================
   GLOBAL STYLING
========================================= */

@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&family=Manrope:wght@400;500;600;700;800&display=swap');

:root {
    --lime: #CCFF00;
    --lime-dark: #84A900;
    --text-muted: rgba(128,128,128,0.75);
    --glass: rgba(128,128,128,0.055);
    --glass-border: rgba(128,128,128,0.17);
}

.block-container {
    max-width: 1350px;
    padding-top: 2.2rem;
    padding-bottom: 3.5rem;
}

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

* {
    scrollbar-width: thin;
    scrollbar-color: #84A900 transparent;
    box-sizing: border-box;
}

*::-webkit-scrollbar {
    width: 9px;
    height: 9px;
}

*::-webkit-scrollbar-thumb {
    background: #84A900;
    border: 2px solid transparent;
    border-radius: 999px;
    background-clip: content-box;
}

*::-webkit-scrollbar-thumb:hover {
    background: #CCFF00;
    background-clip: content-box;
}

/* =========================================
   MAIN HEADINGS
========================================= */

h1, h2, h3 {
    font-family: 'Manrope', sans-serif !important;
    letter-spacing: -0.035em !important;
    font-weight: 800 !important;
}

h1 {
    letter-spacing: -0.05em !important;
}

.title {
    font: 800 clamp(1.7rem, 2.5vw, 2.25rem)/1.2
          'Manrope', 'Inter', sans-serif;
    letter-spacing: -0.045em;
    color: inherit;
    border-left: 5px solid #CCFF00;
    padding: 9px 0 9px 17px;
    margin-bottom: 25px;
    position: relative;
}

/* =========================================
   STREAMLIT CONTAINERS
========================================= */

[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 17px !important;
    border-color: var(--glass-border) !important;
    transition: border-color 0.25s ease, box-shadow 0.25s ease;
}

[data-testid="stVerticalBlockBorderWrapper"]:hover {
    border-color: rgba(204,255,0,0.32) !important;
    box-shadow: 0 7px 24px rgba(0,0,0,0.045);
}

[data-testid="stExpander"] {
    border-radius: 13px !important;
    border-color: var(--glass-border) !important;
}

/* =========================================
   PROGRESS STEPS
========================================= */

.steps {
    display: flex;
    flex-wrap: wrap;
    gap: 15px;
    margin-bottom: 30px;
}

.step {
    flex: 1;
    min-width: 180px;
    padding: 19px 20px;
    background: rgba(128,128,128,0.055);
    border: 1px solid rgba(128,128,128,0.18);
    border-top: 3px solid rgba(128,128,128,0.25);
    border-radius: 14px;
    color: inherit;
    font-weight: 700;
    transition: all 0.25s ease;
    box-shadow: 0 4px 14px rgba(0,0,0,0.025);
}

.step:hover {
    transform: translateY(-4px);
    border-color: rgba(204,255,0,0.45);
    box-shadow: 0 9px 23px rgba(0,0,0,0.07);
}

.step.done {
    border-top-color: #CCFF00;
    background: rgba(204,255,0,0.065);
}

.step small {
    display: block;
    opacity: 0.68;
    font-weight: 500;
    margin-top: 7px;
    font-size: 0.82rem;
}

/* =========================================
   TASK CARDS
========================================= */

.task {
    display: flex;
    gap: 18px;
    align-items: center;
    padding: 21px 22px;
    margin-bottom: 15px;
    background: rgba(128,128,128,0.055);
    border: 1px solid rgba(128,128,128,0.17);
    border-left: 4px solid var(--edge);
    border-radius: 16px;
    color: inherit;
    transition: transform 0.25s ease,
                border-color 0.25s ease,
                box-shadow 0.25s ease;
    box-shadow: 0 4px 13px rgba(0,0,0,0.025);
}

.task:hover {
    transform: translateY(-4px);
    box-shadow: 0 11px 27px rgba(0,0,0,0.09);
    border-color: rgba(204,255,0,0.38);
    border-left-color: var(--edge);
}

/* =========================================
   TASK RANK
========================================= */

.rank {
    min-width: 45px;
    height: 45px;
    border-radius: 13px;
    color: #FFFFFF;
    font: 800 1.1rem 'Inter', sans-serif;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 4px 11px rgba(0,0,0,0.14);
}

/* =========================================
   TASK INFORMATION
========================================= */

.grow {
    flex: 1;
    min-width: 0;
}

.name {
    font-weight: 800;
    font-size: 1.04rem;
    letter-spacing: -0.025em;
    line-height: 1.5;
}

.meta,
.score span {
    opacity: 0.7;
    font-size: 0.83rem;
    line-height: 1.7;
}

/* =========================================
   PRIORITY LABELS
========================================= */

.pill {
    display: inline-block;
    padding: 5px 11px;
    border-radius: 999px;
    font-size: 0.7rem;
    font-weight: 800;
    margin-left: 9px;
    color: #0D0D0D;
    letter-spacing: 0.01em;
    vertical-align: middle;
}

.red {
    background: #FF8A80;
}

.amber {
    background: #FFD54F;
}

.green {
    background: #CCFF00;
}

/* =========================================
   PROGRESS BAR
========================================= */

.bar {
    height: 8px;
    background: rgba(128,128,128,0.20);
    margin-top: 13px;
    border-radius: 999px;
    overflow: hidden;
}

.bar div {
    height: 100%;
    border-radius: 999px;
    transition: width 0.6s ease;
}

/* =========================================
   SCORE DISPLAY
========================================= */

.score {
    text-align: right;
    min-width: 110px;
    padding-left: 12px;
}

.score b {
    font: 900 1.9rem 'Inter', sans-serif;
    letter-spacing: -0.06em;
    color: #84A900;
}

.score span {
    display: block;
    margin-top: 4px;
    font-weight: 600;
}

/* =========================================
   BUTTONS
========================================= */

[data-testid="stBaseButton-primary"],
[data-testid="stBaseButton-primaryFormSubmit"] {
    background: #CCFF00 !important;
    color: #0D0D0D !important;
    border: 1px solid #CCFF00 !important;
    border-radius: 11px !important;
    font-weight: 800 !important;
    padding: 0.6rem 1.3rem !important;
    transition: all 0.22s ease !important;
    box-shadow: 0 4px 13px rgba(204,255,0,0.14);
}

[data-testid="stBaseButton-primary"]:hover,
[data-testid="stBaseButton-primaryFormSubmit"]:hover {
    background: #B5E600 !important;
    border-color: #B5E600 !important;
    transform: translateY(-2px);
    box-shadow: 0 7px 18px rgba(204,255,0,0.23);
}

[data-testid="stBaseButton-primary"] *,
[data-testid="stBaseButton-primaryFormSubmit"] * {
    color: #0D0D0D !important;
}

[data-testid="stBaseButton-secondary"],
[data-testid="stBaseButton-secondaryFormSubmit"] {
    border-radius: 11px !important;
    font-weight: 650 !important;
    transition: all 0.2s ease !important;
}

[data-testid="stBaseButton-secondary"]:hover {
    border-color: #84A900 !important;
    transform: translateY(-2px);
}

/* =========================================
   INPUT FIELDS
========================================= */

[data-testid="stTextInput"] input,
[data-testid="stNumberInput"] input,
[data-testid="stDateInput"] input,
[data-testid="stTextArea"] textarea {
    border-radius: 10px !important;
    border: 1px solid var(--glass-border) !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

[data-testid="stTextInput"] input:focus,
[data-testid="stNumberInput"] input:focus,
[data-testid="stDateInput"] input:focus,
[data-testid="stTextArea"] textarea:focus {
    border-color: #84A900 !important;
    box-shadow: 0 0 0 2px rgba(204,255,0,0.12) !important;
}

[data-testid="stSelectbox"] > div > div,
[data-testid="stMultiSelect"] > div > div {
    border-radius: 10px !important;
}

/* =========================================
   SEGMENTED CONTROL
========================================= */

[data-testid="stSegmentedControl"] {
    border-radius: 12px !important;
}

[data-testid="stSegmentedControl"] button {
    font-weight: 650 !important;
}

/* =========================================
   METRICS
========================================= */

[data-testid="stMetric"] {
    background: rgba(128,128,128,0.045);
    border: 1px solid var(--glass-border);
    border-radius: 15px;
    padding: 16px 18px;
    transition: transform 0.22s ease, border-color 0.22s ease;
}

[data-testid="stMetric"]:hover {
    transform: translateY(-3px);
    border-color: rgba(204,255,0,0.38);
}

[data-testid="stMetricValue"] {
    font-family: 'Inter', sans-serif;
    font-weight: 900;
    letter-spacing: -0.05em;
}

[data-testid="stMetricLabel"] {
    font-weight: 600;
}

/* =========================================
   SIDEBAR
========================================= */

[data-testid="stSidebar"] {
    border-right: 1px solid var(--glass-border);
}

[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
    line-height: 1.65;
}

[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] {
    border-radius: 10px !important;
}

/* =========================================
   ALERTS AND NOTIFICATIONS
========================================= */

[data-testid="stAlert"] {
    border-radius: 12px !important;
    border-width: 1px !important;
}

/* =========================================
   CHARTS
========================================= */

[data-testid="stVegaLiteChart"] {
    border-radius: 15px;
    overflow: hidden;
}

/* =========================================
   RESPONSIVE DESIGN
========================================= */

@media (max-width: 640px) {
    .block-container {
        padding-left: 1rem;
        padding-right: 1rem;
    }

    .score {
        display: none;
    }

    .task {
        gap: 12px;
        padding: 15px;
    }

    .step {
        min-width: 100%;
    }

    .rank {
        min-width: 38px;
        height: 38px;
    }
}

@media (prefers-reduced-motion: reduce) {
    *,
    *::before,
    *::after {
        transition: none !important;
        animation: none !important;
    }
}

</style>
"""


def accent():
    return "#84A900"


def setup():
    st.markdown(CSS, unsafe_allow_html=True)


def require_auth(database):
    user = st.session_state.get("markmax_user")
    if user:
        return user

    left, right = st.columns([1.1, 0.9], gap="large", vertical_alignment="center")
    with left:
        st.title("Make every study hour count.", icon=":material/auto_awesome:")
        st.write(
            "Plan your semester around what matters most. MarkMax turns your deadlines, "
            "available time, and real study history into a plan that fits you."
        )
        with st.container(border=True):
            st.markdown("**One personal workspace, built for your semester**")
            st.markdown(":material/track_changes: Prioritize work by marks and effort")
            st.markdown(":material/calendar_month: Build a schedule around your free time")
            st.markdown(":material/insights: Improve estimates as you log actual hours")

    with right:
        with st.container(border=True):
            st.subheader("Your MarkMax account")
            mode = st.segmented_control(
                "Account",
                ["Sign in", "Create account"],
                default="Sign in",
                key="auth_mode",
                label_visibility="collapsed",
            )
            if mode == "Create account":
                with st.form("create_account_form"):
                    name = st.text_input("Your name", max_chars=120)
                    email = st.text_input("University email", max_chars=190)
                    password = st.text_input(
                        "Password", type="password", max_chars=256
                    )
                    confirmation = st.text_input(
                        "Confirm password", type="password", max_chars=256
                    )
                    submitted = st.form_submit_button(
                        "Create my account",
                        type="primary",
                        icon=":material/person_add:",
                        width="stretch",
                    )
                if submitted:
                    error = validate_registration(name, email, password, confirmation)
                    if error:
                        st.error(error)
                    else:
                        student_id = database.create_student_account(
                            name.strip(), email, hash_password(password)
                        )
                        if student_id is None:
                            st.error("An account with that email already exists. Sign in instead.")
                        else:
                            _start_user_session(
                                {
                                    "student_id": student_id,
                                    "student_name": name.strip(),
                                    "email": email.strip(),
                                }
                            )
            else:
                with st.form("sign_in_form"):
                    email = st.text_input("University email", max_chars=190)
                    password = st.text_input(
                        "Password", type="password", max_chars=256
                    )
                    submitted = st.form_submit_button(
                        "Sign in",
                        type="primary",
                        icon=":material/login:",
                        width="stretch",
                    )
                if submitted:
                    user = database.authenticate_student(email, password)
                    if user is None:
                        st.error("Email or password is incorrect.")
                    else:
                        user["email"] = email.strip()
                        _start_user_session(user)

            st.caption("Your assignments and study history are private to your account.")
    return None


def _start_user_session(user):
    database_ready = st.session_state.get("_database_ready", False)
    st.session_state.clear()
    st.session_state["_database_ready"] = database_ready
    st.session_state["markmax_user"] = user
    st.rerun()


def account_sidebar(user):
    st.sidebar.caption("Signed in as")
    st.sidebar.markdown(f"**{user['student_name']}**")
    if user.get("email"):
        st.sidebar.caption(user["email"])
    if st.sidebar.button(
        "Sign out", icon=":material/logout:", width="stretch", key="markmax_sign_out"
    ):
        _start_user_session(None)


def hero(title):
    st.markdown(f'<div class="title">{escape(title)}</div>', unsafe_allow_html=True)


def steps(has_tasks, has_time, has_plan):
    items = [("1. Add assignments", has_tasks), ("2. Set your free time", has_time), ("3. Generate your plan", has_plan)]
    st.markdown('<div class="steps">' + "".join(
        f'<div class="step{" done" if ok else ""}">{label}<small>{"Done" if ok else "To do"}</small></div>'
        for label, ok in items) + "</div>", unsafe_allow_html=True)


def splash():
    """Animated opening screen: moving routes behind the name."""
    lines = "".join(
        f'<i style="top:{8 + n * 13}%;animation-duration:{5 + n % 4 * 2}s;animation-delay:-{n}s"></i>'
        for n in range(7)
    )

    st.markdown(f"""
<style>
.live {{
    position: fixed;
    inset: 0;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
    padding: 20px;
    background:
        radial-gradient(ellipse at 50% 45%, rgba(132,169,0,0.13), transparent 58%);
}}

.live i {{
    position: absolute;
    left: -60%;
    width: 55%;
    height: 3px;
    transform: rotate(-8deg);
    background: linear-gradient(90deg, transparent, #CCFF00, transparent);
    animation: run linear infinite;
    opacity: 0.7;
}}

@keyframes run {{
    to {{ left: 130%; }}
}}

.live .brand {{
    position: relative;
    z-index: 2;
    animation: brandFade 1.2s ease both;
}}

.live .brand-tag {{
    display: inline-block;
    padding: 7px 16px;
    margin-bottom: 25px;
    border: 1px solid rgba(132,169,0,0.45);
    border-radius: 999px;
    color: #84A900;
    font: 700 0.75rem 'Inter', sans-serif;
    letter-spacing: 0.22em;
    text-transform: uppercase;
}}

.live .brand b {{
    display: block;
    font: 900 clamp(3.5rem, 13vw, 9rem)/1 'Manrope', sans-serif;
    letter-spacing: -0.085em;
    color: inherit;
}}

.live .brand .accent {{
    color: #84A900;
    text-shadow: 0 0 35px rgba(204,255,0,0.16);
}}

.live .brand-line {{
    width: 85px;
    height: 4px;
    margin: 27px auto;
    border-radius: 99px;
    background: #CCFF00;
    box-shadow: 0 0 20px rgba(204,255,0,0.4);
}}

.live .brand p {{
    position: relative;
    color: inherit;
    font: 500 clamp(1rem, 2vw, 1.25rem)/1.8 'Inter', sans-serif;
    opacity: 0.75;
    letter-spacing: 0.015em;
}}

.live .brand p span {{
    display: block;
    font-weight: 800;
    color: #84A900;
}}

@keyframes brandFade {{
    from {{
        opacity: 0;
        transform: translateY(22px);
    }}
    to {{
        opacity: 1;
        transform: translateY(0);
    }}
}}

.st-key-enter {{
    position: fixed;
    bottom: 14vh;
    left: 50%;
    transform: translateX(-50%);
    width: 220px !important;
    z-index: 5;
}}

[data-testid="stHeader"] {{
    z-index: 10;
}}

@media (prefers-reduced-motion: reduce) {{
    .live i {{
        animation: none;
        left: 20%;
    }}
    .live .brand {{
        animation: none;
    }}
}}
</style>

<div class="live">
    {lines}
    <div class="brand">
        <div class="brand-tag">Your Academic Success Partner</div>
        <b>MARK<span class="accent">MAX</span></b>
        <div class="brand-line"></div>
        <p>
            Study smarter.
            <span>Prioritize better. Achieve more.</span>
        </p>
    </div>
</div>
""", unsafe_allow_html=True)


def due_pill(deadline):
    days = (date.fromisoformat(str(deadline)) - date.today()).days
    if days < 0:
        return '<span class="pill red">Overdue</span>'
    label = "Due today" if days == 0 else "Due tomorrow" if days == 1 else f"Due in {days} days"
    tone = "red" if days <= 1 else "amber" if days <= 4 else "green"
    return f'<span class="pill {tone}">{label}</span>'


def colours(names):
    return {n: PALETTE[i % len(PALETTE)] for i, n in enumerate(names)}


def task_card(rank, task, planned, colour):
    need = float(task["realistic_hours"])
    share = min(planned / need, 1.0) if need else 0
    st.markdown(f"""
<div class="task" style="--edge:{colour}">
  <div class="rank" style="background:{colour}">{rank}</div>
  <div class="grow">
    <div class="name">{escape(task["name"])}{due_pill(task["deadline"])}</div>
    <div class="meta">{escape(task["course"])} · {task["weight"]:g} marks · your estimate {task["estimated_hours"]:g}h,
      realistic {need:g}h · planned {planned:g}h ({share:.0%})</div>
    <div class="bar"><div style="width:{share:.0%};background:{colour}"></div></div>
  </div>
  <div class="score"><b>{task["priority_score"]:.1f}</b><span>marks per hour</span></div>
</div>""", unsafe_allow_html=True)


def plan_chart(plan, availability, names):
    """Stacked hours per day, with a tick showing the free time on that day."""
    last = max(item["date"] for item in plan)
    bars_data = [{"Day": i["date"], "Assignment": i["assignment_name"], "Hours": i["hours"]} for i in plan]
    free = [{"Day": d, "Free": h} for d, h in sorted(availability.items()) if d <= last]
    x = alt.X("yearmonthdate(Day):O", title=None, axis=alt.Axis(format="%a %d %b", labelAngle=0))
    scale = colours(names)
    bars = alt.Chart(alt.Data(values=bars_data)).mark_bar(cornerRadius=4, stroke="#0D0D0D", strokeWidth=1.5).encode(
        x=x, y=alt.Y("sum(Hours):Q", title="Hours"),
        color=alt.Color("Assignment:N", scale=alt.Scale(domain=list(scale), range=list(scale.values())),
                        legend=alt.Legend(orient="top", title=None)),
        tooltip=["Assignment:N", "Hours:Q"])
    limit = alt.Chart(alt.Data(values=free)).mark_tick(color="#888888", thickness=2, size=34).encode(
        x=x, y="Free:Q", tooltip=[alt.Tooltip("Free:Q", title="Free hours")])
    st.altair_chart((bars + limit).properties(height=300), width="stretch")
