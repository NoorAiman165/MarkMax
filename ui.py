"""Look and feel for the MarkMax app: styles, small HTML components and charts."""
from datetime import date
from html import escape

import altair as alt
import streamlit as st

PALETTE = ["#6B8E00", "#0284C7", "#EA580C", "#DB2777", "#7C3AED", "#059669", "#A16207", "#DC2626"]

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Anton&display=swap');
.block-container {max-width:1120px; padding-top:3.5rem;}
.title {font:400 2.6rem/1.2 'Anton',Impact,sans-serif; text-transform:uppercase; color:inherit;
        border-left:8px solid #CCFF00; padding-left:14px; margin-bottom:18px;}
.steps {display:flex; flex-wrap:wrap; gap:10px; margin-bottom:20px;}
.step {flex:1; min-width:180px; padding:12px 16px; background:rgba(128,128,128,.09); border:1px solid rgba(128,128,128,.32);
       border-top:4px solid rgba(128,128,128,.32); color:inherit; font-weight:600;}
.step.done {border-top-color:#CCFF00;}
.step small {display:block; opacity:.72; font-weight:400;}
.task {display:flex; gap:16px; align-items:center; padding:15px 20px; margin-bottom:10px;
       background:rgba(128,128,128,.09); border:1px solid rgba(128,128,128,.32); border-left:5px solid var(--edge); color:inherit;}
.rank {min-width:40px; height:40px; color:#FFFFFF; font:1.3rem 'Anton',Impact,sans-serif;
       display:flex; align-items:center; justify-content:center;}
.grow {flex:1; min-width:0;}
.name {font-weight:800; font-size:1.04rem;}
.meta, .score span {opacity:.72; font-size:.84rem;}
.pill {display:inline-block; padding:1px 9px; font-size:.73rem; font-weight:600; margin-left:9px; color:#0D0D0D;}
.red {background:#FF8A80;} .amber {background:#FFD54F;} .green {background:#CCFF00;}
.bar {height:6px; background:rgba(128,128,128,.32); margin-top:10px;}
.bar div {height:100%;}
.score {text-align:right; min-width:92px;}
.score b {font:2rem 'Anton',Impact,sans-serif;}
.score span {display:block;}
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {
       background:#CCFF00 !important; color:#0D0D0D !important; border:1px solid #0D0D0D !important;}
[data-testid="stBaseButton-primary"] *, [data-testid="stBaseButton-primaryFormSubmit"] * {color:#0D0D0D !important;}
[data-testid="stMetricValue"] {font-family:'Anton',Impact,sans-serif;}
@media (max-width:640px) {.score {display:none;}}
</style>
"""


def accent():
    return "#84A900"


def setup():
    st.markdown(CSS, unsafe_allow_html=True)


def hero(title):
    st.markdown(f'<div class="title">{escape(title)}</div>', unsafe_allow_html=True)


def steps(has_tasks, has_time, has_plan):
    items = [("1. Add assignments", has_tasks), ("2. Set your free time", has_time), ("3. Generate your plan", has_plan)]
    st.markdown('<div class="steps">' + "".join(
        f'<div class="step{" done" if ok else ""}">{label}<small>{"Done" if ok else "To do"}</small></div>'
        for label, ok in items) + "</div>", unsafe_allow_html=True)


def splash():
    """Animated opening screen: moving routes behind the name."""
    lines = "".join(f'<i style="top:{8 + n * 13}%;animation-duration:{5 + n % 4 * 2}s;animation-delay:-{n}s"></i>'
                    for n in range(7))
    st.markdown(f"""<style>
.live {{position:fixed; inset:0; overflow:hidden; display:flex; flex-direction:column;
        align-items:center; justify-content:center; text-align:center; padding:20px;}}
.live i {{position:absolute; left:-60%; width:55%; height:3px; transform:rotate(-8deg);
          background:linear-gradient(90deg,transparent,#CCFF00); animation:run linear infinite;}}
@keyframes run {{to {{left:130%;}}}}
.live b {{position:relative; font:400 clamp(4rem,16vw,11rem)/1 'Anton',Impact,sans-serif; color:inherit;}}
.live p {{position:relative; color:inherit; font-size:1.15rem;}}
.st-key-enter {{position:fixed; bottom:14vh; left:50%; transform:translateX(-50%); width:220px !important; z-index:5;}}
[data-testid="stHeader"] {{z-index:10;}}
@media (prefers-reduced-motion:reduce) {{.live i {{animation:none; left:20%;}}}}
</style>
<div class="live">{lines}<b>MARKMAX</b><p>Study what earns the most marks first.</p></div>""",
                unsafe_allow_html=True)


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
