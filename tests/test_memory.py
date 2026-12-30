"""Tests for VEXOR's memory (memory.py)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import memory  # noqa: E402


def mem(tmp_path):
    return memory.Memory(str(tmp_path / "memory.json"))


def test_remember_list_and_survives_restart(tmp_path):
    m = mem(tmp_path)
    assert "I'll remember" in m.handle("Remember that my standup is at 9:30")
    assert "I'll remember" in m.handle("note: I'm learning OPC UA")
    assert m.handle("remember that my standup is at 9:30.") == "I already remember that."
    again = mem(tmp_path)  # a fresh start reads the saved file
    out = again.handle("what do you remember?")
    assert "1. my standup is at 9:30" in out and "2. I'm learning OPC UA" in out
    assert json.load(open(tmp_path / "memory.json"))["notes"][0]["saved"]


def test_refuses_secrets(tmp_path):
    m = mem(tmp_path)
    for t in ("remember that my password is hunter2", "remember my card 4111 1111 1111 1111",
              "remember the wifi PIN is 1234", "remember my api key abc"):
        assert "won't keep" in m.handle(t)
    assert m.notes == []


def test_forget_by_number_and_by_words(tmp_path):
    m = mem(tmp_path)
    for n in ("my standup is at 9:30", "the pump seal kit is SK-4", "I prefer short answers"):
        m.add(n)
    assert "pump seal" in m.handle("forget about the pump seal")
    assert "standup" in m.handle("forget 1")
    assert [n["text"] for n in m.notes] == ["I prefer short answers"]
    assert "couldn't find" in m.handle("forget zebras")
    assert "no note number 9" in m.handle("forget 9").replace("don't have a note number", "no note number")


def test_forget_everything_needs_confirmation(tmp_path):
    m = mem(tmp_path)
    m.add("a fact")
    assert "confirm" in m.handle("forget everything")
    assert m.notes  # nothing deleted yet
    assert "kept" in m.handle("no")
    m.handle("forget everything")
    assert "notes are deleted" in m.handle("yes, forget everything")
    assert m.notes == []


def test_relevant_notes_go_to_the_brain(tmp_path):
    m = mem(tmp_path)
    m.add("my standup is at 9:30")
    assert "9:30" in m.always_block()
    assert m.question_block("when is standup?") == ""  # not sent twice
    for i in range(30):
        m.add(f"filler note number {i} about gardening")
    block = m.question_block("when is my standup?")
    assert "9:30" in block and block.count("\n- ") <= memory.TOP_K
    assert m.always_block() == ""  # the instructions stay the same from question to question


def test_normal_chat_is_not_a_command(tmp_path):
    m = mem(tmp_path)
    assert m.handle("what is OPC UA?") is None
    assert m.handle("forget it") is None  # nothing stored, so it goes to the brain as normal
