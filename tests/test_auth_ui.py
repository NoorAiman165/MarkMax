from pathlib import Path

import database
from streamlit.testing.v1 import AppTest


class FakeDatabase:
    def authenticate_student(self, email, password):
        if email.strip().casefold() == "student@example.edu" and password == "secure-pass-1":
            return {"student_id": 17, "student_name": "A Student"}
        return None

    def create_student_account(self, name, email, password_hash):
        return 18


def render_auth_page(database):
    import streamlit as st

    import ui

    user = ui.require_auth(database)
    if user:
        ui.account_sidebar(user)
        st.write(f"Private workspace for {user['student_name']}")


def test_login_and_sign_out_clear_the_authenticated_session():
    at = AppTest.from_function(render_auth_page, args=(FakeDatabase(),)).run(timeout=10)
    assert not at.exception
    assert len(at.text_input) == 2

    at.text_input[0].set_value("student@example.edu")
    at.text_input[1].set_value("secure-pass-1")
    at.form_submit_button[0].click().run(timeout=10)

    assert not at.exception
    assert any("Private workspace for A Student" in node.value for node in at.markdown)

    at.button(key="markmax_sign_out").click().run(timeout=10)
    assert not at.exception
    assert not any("Private workspace for A Student" in node.value for node in at.markdown)
    assert len(at.text_input) == 2


def test_registration_form_logs_in_the_new_account():
    at = AppTest.from_function(render_auth_page, args=(FakeDatabase(),)).run(timeout=10)
    at.segmented_control[0].set_value("Create account").run(timeout=10)
    assert not at.exception

    values = ["A Student", "student@example.edu", "secure-pass-1", "secure-pass-1"]
    for widget, value in zip(at.text_input, values):
        widget.set_value(value)
    at.form_submit_button[0].click().run(timeout=10)

    assert not at.exception
    assert any("Private workspace for A Student" in node.value for node in at.markdown)


def test_main_app_starts_at_sign_in_without_connecting_to_mysql(monkeypatch):
    monkeypatch.setattr(database, "initialize_database", lambda: None)
    app_path = Path(__file__).resolve().parents[1] / "chat_app.py"
    at = AppTest.from_file(str(app_path))
    at.session_state["entered"] = True
    at.run(timeout=30)

    assert not at.exception
    assert len(at.text_input) == 2


def test_legacy_app_entry_point_also_requires_sign_in(monkeypatch):
    monkeypatch.setattr(database, "initialize_database", lambda: None)
    app_path = Path(__file__).resolve().parents[1] / "app.py"
    at = AppTest.from_file(str(app_path)).run(timeout=30)

    assert not at.exception
    assert len(at.text_input) == 2
