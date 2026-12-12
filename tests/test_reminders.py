"""Tests for VEXOR's reminders and timers (reminders.py)."""
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import reminders  # noqa: E402

AFTERNOON = datetime.datetime(2026, 12, 12, 14, 0, 0)


class Clock:
    def __init__(self, now):
        self.now = now

    def __call__(self):
        return self.now


def make(tmp_path, now=AFTERNOON):
    clock = Clock(now)
    return reminders.Reminders(str(tmp_path / "reminders.json"), clock=clock), clock


def test_durations():
    d = reminders.parse_duration
    assert d("10 minutes") == 600
    assert d("1 hour 30 minutes") == 5400
    assert d("2 hours and 15 minutes") == 8100  # "and" must not read as "an" + "d" (a day)
    assert d("half an hour") == 1800
    assert d("five-minute") == 300
    assert d("90 sec") == 90
    assert d("a day") == 86400
    assert d("tea") is None and d("10 minutes tea") is None


def test_timers(tmp_path):
    r, _ = make(tmp_path)
    assert r.handle("set a timer for 10 minutes") == "Timer set for 10 minutes."
    assert r.handle("timer 25 min pomodoro") == "Timer set for 25 minutes (pomodoro)."
    assert r.handle("a five-minute timer") == "Timer set for 5 minutes."
    assert r.handle("timer").startswith("How long?")
    for not_a_timer in ("egg timer", "what's a timer", "how do kitchen timers work"):
        assert r.handle(not_a_timer) is None


def test_reminder_phrasings(tmp_path):
    r, _ = make(tmp_path)
    assert r.handle("remind me in 20 minutes to stretch") == "OK, in 20 minutes I'll remind you to stretch."
    assert r.handle("remind me to stretch in 20 minutes") == "OK, in 20 minutes I'll remind you to stretch."
    assert r.handle("remind me at 3:30 pm to call the vendor") == "OK, at 3:30 PM I'll remind you to call the vendor."
    assert r.handle("remind me to call back at 3:30 pm") == "OK, at 3:30 PM I'll remind you to call back."
    assert r.handle("remind me tomorrow at 9 to check backups") == \
        "OK, tomorrow at 9:00 AM I'll remind you to check backups."
    assert r.handle("remind me in 1 minute about the meeting") == "OK, in 1 minute I'll remind you about the meeting."
    assert r.handle("set a reminder for 2 hours to stand up") == "OK, at 4:00 PM I'll remind you to stand up."
    assert r.handle("remind me to buy milk").startswith("When should I remind you?")
    assert r.handle("remind me in 45 days to renew") == "I can only set reminders up to 30 days ahead."
    assert r.handle("remember that my standup is at 9:30") is None  # that's memory, not a reminder


def test_clock_times_pick_the_next_one(tmp_path):
    r, _ = make(tmp_path)  # 2 pm
    assert r.handle("remind me at 5 to go") == "OK, at 5:00 PM I'll remind you to go."  # not 5 am tomorrow
    assert r.handle("remind me at 1pm to eat") == "OK, tomorrow at 1:00 PM I'll remind you to eat."
    (tmp_path / "morning").mkdir()
    r2, _ = make(tmp_path / "morning", datetime.datetime(2026, 12, 12, 8, 0))
    assert r2.handle("remind me at 9 to start") == "OK, at 9:00 AM I'll remind you to start."


def test_due_list_cancel_and_restart(tmp_path):
    r, clock = make(tmp_path)
    r.handle("timer 1 minute")
    r.handle("remind me in 10 minutes to stretch")
    r.handle("remind me at 6 pm to leave")
    assert "1. 2:01 PM (1 minute left): timer" in r.handle("reminders")
    assert r.due() == []
    clock.now += datetime.timedelta(seconds=61)
    fired = r.due()
    assert [reminders.Reminders.announce(it) for it in fired] == ["⏰ Time's up!"]
    assert r.handle("cancel reminder").startswith("Which one?")  # two left
    assert r.handle("cancel reminder 2") == "Cancelled: leave."
    # closed for an hour: the stretch reminder is reported as missed on the next start
    clock.now += datetime.timedelta(hours=1)
    again = reminders.Reminders(str(tmp_path / "reminders.json"), clock=clock)
    assert [it["message"] for it in again.missed] == ["stretch"] and again.items == []
    assert again.handle("cancel all reminders") == "There's nothing to cancel."
