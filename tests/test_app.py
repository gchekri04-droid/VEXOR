"""The installed Windows app: where data lives, starting the AI brain, and start-with-Windows."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import autostart  # noqa: E402
import commands  # noqa: E402
import ollama_setup  # noqa: E402
import settings  # noqa: E402
import store_app  # noqa: E402


def test_data_folder_from_source_is_next_to_the_code():
    assert settings.data_dir(frozen=False, env={}, here="C:\\src\\VEXOR") == "C:\\src\\VEXOR"


def test_data_folder_for_installed_app_is_in_local_appdata():
    d = settings.data_dir(frozen=True, env={"LOCALAPPDATA": "/users/me/AppData/Local"}, here="/program")
    assert d == os.path.join("/users/me/AppData/Local", "VEXOR")


def test_start_with_windows_runs_the_exe_in_the_installed_app():
    s = autostart.script_for("C:\\VEXOR", exe="C:\\Users\\me\\AppData\\Local\\Programs\\VEXOR\\VEXOR.exe")
    assert '"""C:\\Users\\me\\AppData\\Local\\Programs\\VEXOR\\VEXOR.exe"" --minimized"' in s
    assert "Start-VEXOR.bat" in autostart.script_for("C:\\VEXOR")


def test_find_ollama_on_path_or_in_its_usual_folder():
    assert ollama_setup.find_ollama(which=lambda n: "/bin/ollama") == "/bin/ollama"
    guess = os.path.join("L", "Programs", "Ollama", "ollama.exe")
    assert ollama_setup.find_ollama(which=lambda n: None, env={"LOCALAPPDATA": "L"},
                                    exists=lambda p: p == guess) == guess
    assert ollama_setup.find_ollama(which=lambda n: None, env={}, exists=lambda p: True) is None


def test_start_ollama_runs_serve_quietly():
    calls = []
    assert ollama_setup.start_ollama("ollama", popen=lambda args, **kw: calls.append(args))
    assert calls == [["ollama", "serve"]]

    def boom(*a, **k):
        raise OSError("nope")
    assert ollama_setup.start_ollama("ollama", popen=boom) is False


def test_wait_until_up():
    answers = iter([False, False, True])
    assert ollama_setup.wait_until_up(lambda: next(answers), seconds=5, sleep=lambda s: None)
    assert not ollama_setup.wait_until_up(lambda: False, seconds=3, sleep=lambda s: None)


def test_install_only_when_asked_and_with_winget():
    assert ollama_setup.wants_install("Install Ollama!")
    assert not ollama_setup.wants_install("what is ollama")
    assert "ollama.com" in ollama_setup.install_ollama(which=lambda n: None)
    calls = []
    msg = ollama_setup.install_ollama(which=lambda n: "winget", popen=lambda args, **kw: calls.append(args))
    assert calls[0][:4] == ["winget", "install", "--id", "Ollama.Ollama"]
    assert "Reconnect" in msg


def test_store_version_uses_windows_settings_and_the_ollama_website():
    opened = []
    for text in ("start with windows", "don't start with windows", "do you start with windows"):
        assert "Startup apps" in autostart.handle(text, "x", store=True, opener=opened.append)
    assert opened == ["ms-settings:startupapps"] * 3
    assert autostart.handle("hello", "x", store=True, opener=opened.append) is None
    pages = []
    assert "Reconnect" in ollama_setup.open_ollama_page(opener=pages.append)
    assert pages == [ollama_setup.DOWNLOAD_PAGE]


def test_not_a_store_app_when_run_from_source():
    assert store_app.is_store_app() is False


def test_report_a_problem_opens_the_issues_page(monkeypatch):
    pages = []
    monkeypatch.setattr(commands.webbrowser, "open", pages.append)
    assert "public" in commands.handle("report a problem")
    assert pages == [commands.REPORT_URL]
