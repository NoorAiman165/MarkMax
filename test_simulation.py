from eval import simulate_semesters


def test_simulation_returns_planner_averages_and_student_drilldown():
    result = simulate_semesters(
        3,
        free_time_scale=0.8,
        assignments=4,
        history_records=0,
    )

    assert len(result["summary"]) == 4
    assert len(result["students"]) == 3
    assert len(result["students"][0]["tasks"]) == 4
    assert {row["Planner"] for row in result["summary"]} == {
        "No history (baseline)",
        "Deadline first + history",
        "MarkMax",
        "Perfect knowledge (upper limit)",
    }
    assert all(0 <= row["Marks secured (%)"] <= 100 for row in result["summary"])
