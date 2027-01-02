from contextlib import contextmanager

import database
from auth import hash_password, validate_registration, verify_password


def test_password_hash_is_salted_and_verifiable():
    first = hash_password("markmax-study-2026")
    second = hash_password("markmax-study-2026")

    assert first != second
    assert verify_password("markmax-study-2026", first)
    assert not verify_password("incorrect-password", first)


def test_password_verification_rejects_malformed_hashes():
    assert not verify_password("any-password", "not-a-password-hash")
    assert not verify_password("x" * 257, hash_password("markmax-study-2026"))


def test_registration_validation_checks_email_and_password_confirmation():
    assert validate_registration("A student", " STUDENT@EXAMPLE.EDU ", "strong-pass-1", "strong-pass-1") is None
    assert validate_registration("A student", "not-an-email", "strong-pass-1", "strong-pass-1")
    assert validate_registration("A student", "student@example.edu", "short", "short")
    assert validate_registration("A student", "student@example.edu", "strong-pass-1", "different-pass")


def test_database_authentication_returns_only_the_matching_student(monkeypatch):
    stored_hash = hash_password("strong-pass-1")
    queries = []

    class Cursor:
        def execute(self, query, params):
            queries.append((query, params))

        def fetchone(self):
            return {
                "student_id": 42,
                "student_name": "A student",
                "password_hash": stored_hash,
            }

        def close(self):
            pass

    class Connection:
        def cursor(self, dictionary=False):
            assert dictionary
            return Cursor()

    @contextmanager
    def fake_connection():
        yield Connection()

    monkeypatch.setattr(database, "get_connection", fake_connection)

    student = database.authenticate_student(" STUDENT@EXAMPLE.EDU ", "strong-pass-1")
    assert student == {"student_id": 42, "student_name": "A student"}
    assert queries[0][1] == ("student@example.edu",)
    assert database.authenticate_student("student@example.edu", "wrong-password") is None
