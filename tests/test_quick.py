"""Instant answers and commands that must not need the AI brain, and questions that must still reach it."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import commands  # noqa: E402
import quick  # noqa: E402


@pytest.mark.parametrize("ask, answer", [
    ("17 * 23", "391"), ("what is 17 x 23?", "391"), ("15% of 80", "12"), ("what's 2 plus 2", "4"),
    ("1,200 / 7", "171.4286"), ("(3 + 4) * 2", "14"), ("2^10", "1,024"), ("5 / 0", "You can't divide by zero."),
    ("6 bar in psi", "6 bar = 87.0226 psi"), ("convert 80 C to F", "80 °C = 176 °F"),
    ("what is 100 degrees fahrenheit in celsius", "100 °F = 37.78 °C"), ("how many mm in an inch", "1 in = 25.4 mm"),
    ("10 hp to kw", "10 hp = 7.457 kW"), ("5 bar in kg", "I can't turn bar into kg: one is pressure, the other is weight."),
])
def test_sums_and_units(ask, answer):
    assert quick.handle(ask) == answer


@pytest.mark.parametrize("ask", ["what is OPC UA?", "24/12/2026", "555-1234", "7", "9**9**9**9", "what is 4-20 mA",
                                 "how many alarms are in a flood", "__import__('os')", "convert this to python"])
def test_not_a_sum(ask):
    assert quick.handle(ask) is None


@pytest.fixture
def opened(monkeypatch):
    seen = []
    monkeypatch.setattr(commands, "_launch", lambda t: seen.append(t) or True)
    monkeypatch.setattr(commands.webbrowser, "open", lambda u: seen.append(u))
    return seen


@pytest.mark.parametrize("say, target", [
    ("open notepad", "notepad.exe"), ("Hey VEXOR, can you open notepad please?", "notepad.exe"),
    ("open notpad", "notepad.exe"), ("could you please open youtube for me", "https://www.youtube.com"),
    ("open spotify", "spotify"),
])
def test_natural_ways_to_ask(opened, say, target):
    commands.handle(say)
    assert opened == [target]


def test_two_at_once(opened):
    assert commands.handle("open notepad and youtube") == "Opening notepad. Opening youtube."


@pytest.mark.parametrize("ask", ["what is the time complexity of quicksort", "start a story about pumps",
                                 "run through the plan with me", "what day is best to post", "can you explain PLCs"])
def test_questions_reach_the_brain(opened, ask):
    assert commands.handle(ask) is None and opened == []


def test_time_still_instant():
    for ask in ("what time is it", "what's the time?", "time", "tell me the time please"):
        assert commands.handle(ask).startswith("It's ")
