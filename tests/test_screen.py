"""What VEXOR shows and does, with a pretend AI brain and no window."""
import http.client
import json
import os
import sys
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app_git  # noqa: E402
import richtext  # noqa: E402
import settings  # noqa: E402
import vexor  # noqa: E402
import window  # noqa: E402


@pytest.fixture
def app(tmp_path, monkeypatch, caplog):
    monkeypatch.setattr(vexor, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(vexor, "save_config", lambda cfg: None)
    monkeypatch.setattr(vexor, "load_config", lambda: {**settings.DEFAULT_CONFIG, "your_name": "Sam",
                                                       "speak_replies": False, "docs_folder": str(tmp_path / "docs")})
    monkeypatch.setattr(vexor.VexorApp, "_check_brain", lambda self: None)
    monkeypatch.setattr(vexor.VexorApp, "_self_setup", lambda self: None)
    monkeypatch.setattr(window.Window, "open", lambda self: None)
    a = vexor.VexorApp(window.Loop())
    a.sent = []
    a.window.send = lambda **event: a.sent.append(event)
    yield a
    a.window.close()
    assert "window update failed" not in caplog.text


def wait_until(app, ready, seconds=10):
    end = time.time() + seconds
    while not ready():
        assert time.time() < end, "took too long"
        app.loop.step(0.01)


def on_screen(app):
    return "\n".join("".join(b[0] for b in m["bits"]) + m["foot"] for m in app._first_page()["messages"])


def test_instant_answers_never_touch_the_brain(app):
    app.brain.chat_stream = None
    app._from_page({"do": "ask", "text": "6 bar in psi"})
    app._from_page({"do": "ask", "text": "remember that the pump is P-101"})
    assert "87.02 psi" in on_screen(app) and not app.busy
    assert len(app.memory.notes) == 1


def test_an_answer_is_shown_with_its_formatting(app):
    def stream(text, notes=""):
        app.brain.last_first_words, app.brain.last_speed = 0.5, 20
        yield from ["\n", "It is **bold**"]
        time.sleep(0.1)
        yield " and done."
    app.brain.chat_stream = stream
    app._from_page({"do": "ask", "text": "explain something"})
    assert app.busy and app.shown["busy"] and app._first_page()["answering"]
    wait_until(app, lambda: not app.busy)
    app._show_numbers()
    kinds = [e["t"] for e in app.sent]
    assert kinds.index("begin") < kinds.index("live") < kinds.index("end")
    assert next(e for e in app.sent if e["t"] == "end")["message"]["bits"] == [
        ["It is ", "body"], ["bold", "strong"], [" and done.", "body"]]
    assert not app.shown["busy"]


def test_a_message_during_an_answer_waits_for_its_end(app):
    def stream(text, notes=""):
        yield "first "
        time.sleep(0.3)
        yield "second"
    app.brain.chat_stream = stream
    app._submit("explain something")
    wait_until(app, lambda: "first" in app.live)
    app._note("background news")
    assert "background news" not in on_screen(app)
    wait_until(app, lambda: not app.busy)
    text = on_screen(app)
    assert "first second" in text and text.index("second") < text.index("background news")


def test_offline_brain_is_red_and_explained(app):
    def stream(text, notes=""):
        raise OSError("refused")
        yield
    app.brain.chat_stream = stream
    app._submit("explain something")
    wait_until(app, lambda: not app.busy)
    assert "couldn't reach the AI" in on_screen(app)
    assert app._state()["brain"][::2] == ["Offline", "fault"]


def test_empty_docs_folder(app):
    app._submit("docs: how hot can the bearing get?")
    wait_until(app, lambda: not app.busy)
    assert "documents folder is empty" in on_screen(app)


def test_every_tool_button_on_the_page_exists(app):
    import re
    with open(os.path.join(window.PAGE, "index.html"), encoding="utf-8") as f:
        buttons = set(re.findall(r'data-tool="([^"]+)"', f.read()))
    assert buttons and buttons <= {a[0] for a in app._actions()}


def test_tools_from_the_list(app):
    app._from_page({"do": "tool", "text": "Timer"})
    assert {"t": "put", "text": "timer "} in app.sent
    app._from_page({"do": "tool", "text": "Moving background"})
    assert app.shown["still"]
    app._from_page({"do": "tool", "text": "no such tool"})


def test_commit_message_asks_which_repository(app, tmp_path):
    app._from_page({"do": "tool", "text": "Write a commit message"})
    assert "choose" in [e["t"] for e in app.sent]
    app._from_page({"do": "chose", "text": str(tmp_path)})
    assert "git" in on_screen(app).lower()
    (tmp_path / "GitHub" / "mine" / ".git").mkdir(parents=True)
    (tmp_path / "GitHub" / "plain").mkdir()
    assert app_git.repositories(str(tmp_path)) == [(str(tmp_path / "GitHub" / "mine"), "")]


def test_a_due_reminder_rings_and_is_shown_once(app, monkeypatch):
    opened = []
    app.window.open = lambda: opened.append(1)
    app._submit("remind me in 20 minutes to check the backup")
    assert app._state()["next"].startswith("Check the backup")
    later = app.reminders.now() + __import__("datetime").timedelta(minutes=21)
    monkeypatch.setattr(app.reminders, "now", lambda: later)
    app._tick_reminders()
    app._tick_reminders()
    assert opened == [1] and {"t": "ring"} in app.sent and app._state()["next"] is None
    assert app.messages[-1]["tag"] == "alarm"


def test_closing_quits_unless_a_reminder_should_ring(app, monkeypatch):
    app._submit("remind me in 20 minutes to check the backup")
    asked = []
    monkeypatch.setattr(window, "ask_yes_no", lambda *a: asked.append(a) or True)
    app._on_close()
    wait_until(app, lambda: asked)
    while app.loop.step(0.2):
        pass
    assert app.loop.running
    app.reminders.items.clear()
    app._on_close()
    assert not app.loop.running


# ---------- the line between the page and VEXOR ----------
@pytest.fixture
def win(tmp_path):
    loop, got = window.Loop(), []
    w = window.Window(loop, "VEXOR", got.append, lambda: {"t": "all"}, lambda: got.append("closed"), str(tmp_path / "p"))
    yield w, loop, got
    w.close()


def call(w, method, path, body=None, headers=None, host=None):
    c = http.client.HTTPConnection("127.0.0.1", w.port, timeout=5)
    c.request(method, path, body, {**(headers or {}), "Host": host or f"127.0.0.1:{w.port}"})
    return c, c.getresponse()


def test_page_files_are_served(win):
    w, _, _ = win
    for path in window.FILES:
        if path != "/":
            assert call(w, "GET", path)[1].status == 200, path
    r = call(w, "GET", f"/?k={w.key}")[1]
    assert r.status == 200 and "default-src 'self'" in r.getheader("Content-Security-Policy")


def test_only_the_page_with_the_key_gets_in(win):
    w, loop, got = win
    assert call(w, "GET", "/")[1].status == 403
    assert call(w, "GET", "/events?k=wrong")[1].status == 403
    assert call(w, "GET", f"/events?k={w.key}", host="evil.example")[1].status == 403
    assert call(w, "GET", "/../vexor.py")[1].status == 404
    say = json.dumps({"do": "ask", "text": "hi"})
    assert call(w, "POST", "/do", say)[1].status == 403
    assert call(w, "POST", "/do", "[1]", {"X-Vexor": w.key})[1].status == 400
    assert call(w, "POST", "/do", say, {"X-Vexor": w.key})[1].status == 200
    assert loop.step(1) and got == [{"do": "ask", "text": "hi"}]


def test_updates_arrive_and_a_closed_page_is_noticed(win):
    w, loop, got = win
    c, r = call(w, "GET", f"/events?k={w.key}")
    assert loop.step(2) and w.pages
    assert json.loads(r.readline()[6:]) == {"t": "all"}
    w.send(t="put", text="é")
    r.readline()
    assert json.loads(r.readline()[6:]) == {"t": "put", "text": "é"}
    r.close()
    c.close()
    end = time.time() + 10
    while not got and time.time() < end:
        loop.step(0.1)
    assert got == ["closed"] and not w.pages


def test_a_window_that_only_sleeps_keeps_vexor_running(win):
    w, loop, got = win
    w._handle = lambda: 1
    w._check_closed()
    assert got == []
    w._handle = lambda: None
    w._check_closed()
    assert got == ["closed"]


def test_a_second_vexor_shows_the_first_one(win, tmp_path):
    w, loop, got = win
    path = str(tmp_path / "running.json")
    assert not window.show_running(path, {"do": "show"})
    window.note_running(path, w)
    assert window.show_running(path, {"do": "show"}) and loop.step(1) and got == [{"do": "show"}]


def test_browser_command(tmp_path):
    edge = os.path.join("PF", "Microsoft", "Edge", "Application", "msedge.exe")
    assert window.browsers({"ProgramFiles(x86)": "PF"}, lambda p: p == edge, lambda n: None) == [edge]
    new, used = str(tmp_path / "new"), str(tmp_path)
    assert "--app=http://x" in window.browser_command("e", "http://x", new)
    assert "--window-size=1240,740" in window.browser_command("e", "u", new)
    assert "--window-size=1240,740" not in window.browser_command("e", "u", used)


def test_loop_keeps_order_and_survives_a_bad_job():
    loop, got = window.Loop(), []
    loop.after(30, got.append, "late")
    loop.after(0, lambda: 1 / 0)
    loop.after(0, got.append, "a")
    loop.after(0, got.append, "b")
    loop.after(40, loop.stop)
    loop.run()
    assert got == ["a", "b", "late"]


def test_speed_verdict():
    from app_speed import verdict
    assert verdict(0.2, 100).startswith("Very fast") and "though" not in verdict(0.2, 100)
    assert verdict(4.3, 100).startswith("Very fast") and "though" in verdict(4.3, 100)
    assert verdict(1, 20).startswith("Fast") and verdict(1, 7).startswith("Fine") and verdict(1, 2).startswith("Slow")


def test_richtext_keeps_every_word():
    text = "# Title\n- one **two**\n`three`\n```py\nx = 1\n```\n2 * 3 * 4"
    assert "".join(t for t, _ in richtext.pieces(text)) == "Title\n•  one two\nthree\nx = 1\n2 * 3 * 4"


def test_a_calm_minute(app, monkeypatch):
    import app_calm
    monkeypatch.setattr(app_calm, "IN", 0.01)
    monkeypatch.setattr(app_calm, "OUT", 0.01)
    monkeypatch.setattr(app_calm, "LINES", app_calm.LINES)
    app.loop.after = (lambda after: lambda ms, *a: after(int(ms), *a))(app.loop.after)
    app._from_page({"do": "ask", "text": "Breathe"})
    assert app.busy and app.shown["busy"]
    wait_until(app, lambda: not app.busy)
    steps = [e["step"] for e in app.sent if e["t"] == "breathe"]
    assert steps == ["start"] + ["in", "out"] * app_calm.ROUNDS + ["end"] and len(app_calm.LINES) == app_calm.ROUNDS
    assert "one minute for you" in on_screen(app)
    app._from_page({"do": "tool", "text": "Breathe"})
    app._from_page({"do": "stop"})
    assert not app.busy and on_screen(app).count("one minute for you") == 1


def test_hard_times_get_fixed_words_and_never_the_model(app):
    from app_calm import HELP, KIND, reply
    app.brain.chat_stream = None
    app._submit("I don’t want to live anymore")
    assert "988" in on_screen(app) and not app.busy
    for text in ("i want to kill myself", "I'm suicidal", "I keep hurting myself", "I can't go on like this", "i wanna die"):
        assert reply(text) == HELP, text
    assert reply("I'm so stressed") == KIND
    for text in ("how do I kill a process", "kill the task", "the battery is dying", "I'm stressed about how to size a pump, help",
                 "my code died", "end the program", "what is a dead band"):
        assert reply(text) is None, text
