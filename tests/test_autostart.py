"""Tests for 'start with Windows' (autostart.py), using a fake APPDATA folder."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import autostart  # noqa: E402


def test_turn_on_and_off(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    vexor_dir = r"C:\Users\me\Documents\VEXOR"
    assert autostart.handle("do you start with windows", vexor_dir).startswith("No.")
    assert autostart.handle("Start with Windows", vexor_dir).startswith("Done.")
    assert autostart.is_enabled()
    script = open(autostart.file_path(), encoding="utf-8", newline="").read()
    assert script.count("\r\n") == 2 and "\r\r" not in script  # Windows line endings, not doubled
    # the path is quoted (it may contain spaces), runs hidden (0) and starts minimized
    assert '"""C:\\Users\\me\\Documents\\VEXOR\\Start-VEXOR.bat"" --minimized", 0, False' in script
    assert autostart.handle("don't start with windows", vexor_dir).startswith("OK")
    assert not autostart.is_enabled()
    assert autostart.handle("don’t start with windows", vexor_dir) == "VEXOR isn't set to start with Windows."


def test_not_windows(monkeypatch):
    monkeypatch.delenv("APPDATA", raising=False)
    assert autostart.handle("start with windows", "x") == "Start with Windows only works on Windows."
    assert autostart.handle("what's the weather", "x") is None
