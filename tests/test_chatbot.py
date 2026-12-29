from datetime import date

import pytest

import chatbot


class FakeDB:
    def __init__(self):
        self.a, self.av, self.hist, self.runs = [], {}, [], []

    def add_assignment(self, sid, t):
        self.a.append(dict(t, assignment_id=len(self.a) + 1))

    def list_assignments(self, sid):
        return [dict(x) for x in self.a]

    def delete_assignment(self, sid, i):
        self.a = [x for x in self.a if x["assignment_id"] != i]

    def save_availability(self, sid, d, h):
        self.av[d] = h

    def get_availability(self, sid, start_date=None):
        return dict(self.av)

    def history_ratio(self, sid, t):
        return 1.0

    def add_history(self, *args):
        self.hist.append(args)

    def save_planning_run(self, *args):
        self.runs.append({"status": args[1]})
        return 1

    def save_reviews(self, *args):
        pass

    def recent_runs(self, sid):
        return self.runs


@pytest.fixture
def bot(monkeypatch):
    monkeypatch.setenv("USE_LLM", "false")
    monkeypatch.delenv("MARKMAX_FAKE_LLM", raising=False)
    db = FakeDB()
    monkeypatch.setattr(chatbot, "database", db)
    return chatbot.ChatBot(1), db


def say(bot, *messages):
    return [bot.reply(m) for m in messages][-1]


def test_full_conversation(bot):
    bot, db = bot
    say(bot, "add assignment", "Lab", "DB", "in 3 days", "20", "coding", "3")
    assert db.a[0]["name"] == "Lab" and db.a[0]["weight"] == 20
    say(bot, "I can study 3 hours a day for 5 days from today")
    assert len(db.av) == 5 and db.av[date.today().isoformat()] == 3
    assert "approved" in say(bot, "generate plan")[0][1]
    say(bot, "3h a day for 5 days")
    assert bot.pending is None
    say(bot, "log hours for Lab", "4")
    assert db.hist
    assert say(bot, "history")[0][0] == "table"
    say(bot, "delete Lab", "yes")
    assert not db.a


def test_bad_answer_is_asked_again_and_cancel(bot):
    bot, db = bot
    out = say(bot, "add assignment", "Lab", "DB", "2000-01-01")
    assert "couldn't" in out[0][1]
    say(bot, "cancel")
    assert bot.pending is None and not db.a


def test_brief_asks_every_detail_for_each_assignment(bot, monkeypatch):
    bot, db = bot
    found = [{"name": "Essay", "course": "ENG", "deadline": "2000-01-01", "weight": 10, "task_type": "Report",
              "estimated_hours": None}, {"name": "Quiz"}]
    monkeypatch.setattr(chatbot, "llm_enabled", lambda: True)
    monkeypatch.setattr(chatbot, "intake_from_text", lambda t: {"assignments": found})
    bot.read_brief("some brief")
    say(bot, "ok", "ok", "tomorrow", "ok", "ok", "4")
    assert db.a[0]["name"] == "Essay" and db.a[0]["estimated_hours"] == 4
    say(bot, "ok", "OS", "tomorrow", "5", "study", "2")
    assert len(db.a) == 2 and bot.pending is None


@pytest.mark.parametrize("message,intent", [("3 hours daily for 5 days", "availability"),
                                            ("2 hours every day", "availability"), ("create a new task", "add")])
def test_common_phrasings(bot, message, intent):
    assert bot[0]._intent(message) == intent
