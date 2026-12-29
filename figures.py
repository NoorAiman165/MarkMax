"""Draw the paper's figures from results/*.csv. Run after experiments.py."""
import csv

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BLUE, ORANGE, GREY, DARK = "#2a78d6", "#eb6834", "#a3a29c", "#3d3d3a"
STYLE = {"MarkMax": (BLUE, "-", "o"), "EDF+history": (ORANGE, "-", "s"), "Greedy+history": (GREY, "-", "^"),
         "Greedy": (GREY, ":", "v"), "Oracle (true hours)": (DARK, "--", None)}
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "font.size": 10,
                     "axes.grid": True, "grid.alpha": 0.25, "savefig.dpi": 200})


def read(name):
    with open(f"results/{name}.csv") as f:
        return list(csv.DictReader(f))


def ablation():
    rows = sorted(read("ablation"), key=lambda r: float(r["marks_mean"]))
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    y = range(len(rows))
    vals = [float(r["marks_mean"]) for r in rows]
    ax.barh(y, vals, xerr=[float(r["marks_ci"]) for r in rows],
            color=[BLUE if r["planner"] == "MarkMax" else GREY for r in rows], capsize=2)
    ax.set_yticks(y, [r["planner"] for r in rows])
    for i, v in enumerate(vals):
        ax.text(v + 2, i, f"{v:.1f}%", va="center")
    ax.set_xlim(0, 112)
    ax.set_xlabel("Marks secured (%), mean of 10 runs with 95% CI")
    ax.grid(axis="y", visible=False)
    ax.set_title("Marks secured by planner (simulation, 2,000 semesters)", loc="left")
    fig.tight_layout()
    fig.savefig("results/fig1_ablation.png")


def sweep(name, key, label, title, out):
    rows = read(f"sweep_{name}")
    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    for p, (color, line, marker) in STYLE.items():
        pts = [r for r in rows if r["planner"] == p]
        ax.errorbar([float(r[key]) for r in pts], [float(r["marks_mean"]) for r in pts],
                    yerr=[float(r["marks_ci"]) for r in pts], color=color, ls=line, marker=marker,
                    lw=2, ms=5, capsize=2, label=p)
    ax.set_ylim(0, 105)
    ax.set_xlabel(label)
    ax.set_ylabel("Marks secured (%)")
    ax.set_title(title, loc="left")
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.17), fontsize=9)
    fig.tight_layout()
    fig.savefig(f"results/{out}.png")


def history():
    rows = read("sweep_history")
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    for noise, color, marker in (("0.1", BLUE, "o"), ("0.4", ORANGE, "s")):
        pts = [r for r in rows if r["noise"] == noise]
        ax.errorbar(range(len(pts)), [float(r["marks_mean"]) for r in pts],
                    yerr=[float(r["marks_ci"]) for r in pts], color=color, marker=marker, lw=2, capsize=2,
                    label=f"effort noise ±{float(noise):.0%}")
        ax.set_xticks(range(len(pts)), [r["records"] for r in pts])
    ax.set_ylim(0, 105)
    ax.set_xlabel("History records per task type")
    ax.set_ylabel("Marks secured by MarkMax (%)")
    ax.set_title("One past record helps a lot; noisy effort caps the gain", loc="left")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig("results/fig5_history.png")


ablation()
sweep("capacity", "capacity", "Free study time (multiple of default)", "MarkMax pulls ahead when time is short",
      "fig2_capacity")
sweep("n_tasks", "n_tasks", "Concurrent assignments", "The gap widens with more assignments", "fig3_tasks")
sweep("noise", "noise", "Random variation in true effort (±)", "Unpredictable effort hurts every planner",
      "fig4_noise")
history()
print("figures written")
