"""The window itself, with a pretend AI brain. Skipped where there is no screen."""
import os
import sys
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
tk = pytest.importorskip("tkinter")
import richtext  # noqa: E402
import settings  # noqa: E402
import vexor  # noqa: E402
from widgets import Palette  # noqa: E402


@pytest.fixture
def app(tmp_path, monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no screen")
    monkeypatch.setattr(vexor, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(vexor, "save_config", lambda cfg: None)
    monkeypatch.setattr(vexor, "load_config", lambda: {**settings.DEFAULT_CONFIG, "your_name": "Sam",
                                                       "speak_replies": False, "docs_folder": str(tmp_path / "docs")})
    monkeypatch.setattr(vexor.VexorApp, "_check_brain", lambda self: None)
    monkeypatch.setattr(vexor.VexorApp, "_self_setup", lambda self: None)
    errors = []
    root.report_callback_exception = lambda *e: errors.append(e[1])
    a = vexor.VexorApp(root)
    yield a
    root.destroy()
    assert errors == []


def wait_until(app, ready, seconds=10):
    end = time.time() + seconds
    while not ready():
        assert time.time() < end, "took too long"
        app.root.update()
        time.sleep(0.01)
    app.root.update()


def on_screen(app):
    return app.chat.get("1.0", "end")


def test_instant_answers_never_touch_the_brain(app):
    app.brain.chat_stream = None
    app._submit("6 bar in psi")
    app._submit("remember that the pump is P-101")
    assert "87.02 psi" in on_screen(app) and not app.busy
    assert "1 note" in app.p_know.value["text"]


def test_an_answer_is_shown_with_its_formatting_and_timing(app):
    def stream(text, notes=""):
        app.brain.last_first_words, app.brain.last_speed = 0.5, 20
        yield from ["\n", "It is **bold**", " and done."]
    app.brain.chat_stream = stream
    app._submit("explain something")
    assert app.busy and app.send_btn["text"] == "Stop"
    wait_until(app, lambda: not app.busy)
    assert "It is bold and done." in on_screen(app) and "thinking" not in on_screen(app)
    assert app.p_first.value["text"] == "0.5 s" and app.send_btn["text"] == "Send"
    before = on_screen(app)
    app._change_shift()
    app.root.update()
    assert app.th.shift == "day" and on_screen(app) == before


def test_a_message_during_an_answer_waits_for_its_end(app):
    def stream(text, notes=""):
        yield "first "
        time.sleep(0.3)
        yield "second"
    app.brain.chat_stream = stream
    app._submit("explain something")
    wait_until(app, lambda: "first" in on_screen(app))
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
    assert "couldn't reach my AI brain" in on_screen(app)
    assert app.brain_state[0] == "Offline" and app.brain_state[2] == "fault"


def test_empty_docs_folder(app):
    app._submit("docs: how hot can the bearing get?")
    wait_until(app, lambda: not app.busy)
    assert "docs folder is empty" in on_screen(app)


def test_tool_list(app):
    acts = app._actions()
    assert [a[0] for a in Palette.match("rem", acts)][:3] == ["Remind me", "Reminders", "Remember a note"]
    app._open_palette()
    app.palette.entry.insert(0, "day or")
    app.palette._typed()
    app.palette._run()
    assert app.palette is None and app.th.shift == "day"


def test_speed_verdict():
    from app_speed import verdict
    assert verdict(0.2, 100).startswith("Very fast") and "though" not in verdict(0.2, 100)
    assert verdict(4.3, 100).startswith("Very fast") and "though" in verdict(4.3, 100)
    assert verdict(1, 20).startswith("Fast") and verdict(1, 7).startswith("Fine") and verdict(1, 2).startswith("Slow")


def test_richtext_keeps_every_word():
    text = "# Title\n- one **two**\n`three`\n```py\nx = 1\n```\n2 * 3 * 4"
    assert "".join(t for t, _ in richtext.pieces(text)) == "Title\n•  one two\nthree\nx = 1\n2 * 3 * 4"
