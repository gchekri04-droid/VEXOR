"""VEXOR — your personal desktop assistant.

Run:  python vexor.py   (or double-click Start-VEXOR.bat)
"""
import datetime
import logging
import os
import re
import sys
import threading

from app_calm import CalmMixin, START, plain, reply as kind_reply
from app_docs import DocsMixin
from app_git import GitMixin
from app_reminders import RemindersMixin
from app_speed import SpeedMixin
import autostart
import commands
import docs
import memory
import ollama_setup
import reminders
import selfsetup
from brain import Brain, NoAnswer
from screen import ScreenMixin
from settings import DATA_DIR, FROZEN, HERE, load_config, save_config, system_prompt
from voice import Sentences, Voice
import window

logging.basicConfig(filename=os.path.join(DATA_DIR, "vexor.log"), level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("vexor")
PROFILE = os.path.join(os.environ.get("LOCALAPPDATA") or DATA_DIR, "VEXOR-window")  # Edge's own files for this window


class VexorApp(ScreenMixin, CalmMixin, DocsMixin, RemindersMixin, GitMixin, SpeedMixin):
    def __init__(self, loop, minimized=False):
        self.loop = loop
        self.quiet_start = minimized  # started by Windows at sign-in: no window until you open VEXOR
        self.cfg = load_config()
        self.name = self.cfg["assistant_name"]
        self.memory = memory.Memory(os.path.join(DATA_DIR, "memory.json"))
        self.brain = Brain(self.cfg["model"], self._instructions(), keep_alive=self.cfg["keep_alive"],
                           context=self.cfg["context_size"])
        self.voice = Voice(rate=self.cfg["voice_rate"])
        self.busy = self.breathing = False
        self.docs = docs.DocLibrary(self.cfg["docs_folder"], os.path.join(DATA_DIR, "docs_index.json"),
                                    keep_alive=self.cfg["keep_alive"])
        self.docs_mode = False
        self.n_files = len(self.docs.list_files())
        self.reminders = reminders.Reminders(os.path.join(DATA_DIR, "reminders.json"))
        self._screen_setup()
        if self.cfg["speak_replies"]:
            self.voice.warm_up()

        self.window = window.Window(loop, self.name, self._from_page, self._first_page, self._on_close, PROFILE)
        window.note_running(os.path.join(DATA_DIR, "running.json"), self.window)
        if not minimized:
            self.window.open()
        loop.after(1000, self._tick_reminders)
        if self.cfg["your_name"]:
            self._greet()
        self._check_brain()
        self._self_setup()
        if self.reminders.missed:
            loop.after(800, self._announce_missed)

    def _instructions(self):
        """What the brain is told before every chat. Only changes when your name or notes change."""
        return system_prompt(self.cfg) + self.memory.always_block()

    def _ui(self, fn, *args):
        """Worker threads use this: do it in VEXOR's own thread."""
        self.loop.after(0, fn, *args)

    def _say(self, text, tag=None, speak=True):
        self._add("bot", text, tag)
        if speak and self.cfg["speak_replies"]:
            self.voice.speak(text)

    def _note(self, text, tag="dim"):
        self._add("", text, tag)

    # ================= behaviour =================
    def _set_name(self, name):
        """The answer to "What should I call you?" on the first page."""
        self.cfg["your_name"] = name.strip()[:40]
        self._save_settings()
        self.brain.system_prompt = self._instructions()
        self._greet()

    def _greet(self):
        if self.cfg["speak_replies"] and not self.quiet_start:
            who = self.cfg["your_name"]
            self.voice.speak(f"Hello{', ' + who if who else ''}. {self.name} is ready.")

    def _save_settings(self):
        try:
            save_config(self.cfg)
        except OSError:
            log.exception("settings not saved")

    def _toggle_speak(self):
        self.cfg["speak_replies"] = not self.cfg["speak_replies"]
        self._save_settings()
        if self.cfg["speak_replies"]:
            self.voice.warm_up()
        else:
            self.voice.hush()

    def _new_chat(self):
        if self.busy:
            return
        self.voice.hush()
        self.brain.reset()
        self._clear_page()

    def _toggle_still(self):
        """Stop or start the moving dust."""
        self.cfg["still"] = not self.cfg["still"]
        self._save_settings()

    def _brief(self):
        """ "brief": today, put together without the AI brain."""
        now, items = datetime.datetime.now(), self.reminders.items
        lines = [f"{now.strftime('%A')}, {now.strftime('%B')} {now.day}.",
                 f"{len(items)} reminder{'s' if len(items) != 1 else ''} waiting:" if items else "No reminders waiting."]
        lines += [f"- {reminders.clock_text(it['due'], self.reminders.now())}: {it['message'] or it['kind']}" for it in items[:5]]
        if self.memory.notes:
            lines += ["", "Your latest notes:"] + [f"- {n['text']}" for n in self.memory.notes[-3:]]
        return "\n".join(lines)

    def _check_brain(self):
        def work():
            ok, msg = self.brain.status()
            if not ok and self.brain.installed_models() is None:  # Ollama isn't answering
                exe = ollama_setup.find_ollama()
                if exe is None:
                    self._ui(self._set_brain, "AI not installed", "", "fault")
                    self._ui(self._say, ollama_setup.NOT_INSTALLED, "err", False)
                    return
                self._ui(self._set_brain, "Starting", "")
                ollama_setup.start_ollama(exe)
                ollama_setup.wait_until_up(lambda: self.brain.installed_models() is not None, 20)
                ok, msg = self.brain.status()
            if not ok and self.brain.installed_models() is not None:  # running, but the model is missing
                self._ui(self._note, f"Downloading the AI ({self.brain.model}). This happens once and takes a while. "
                                     "Everything in the menu works already.")
                if selfsetup.pull_model(self.brain.url, self.brain.model, self._download_progress):
                    ok, msg = self.brain.status()
            if not ok:
                self._ui(self._set_brain, "Offline", "press to try again", "fault")
                self._ui(self._say, "The AI is offline.\n" + msg + " Everything else in the menu still works.", "err", False)
                return
            self._warm_up()
        threading.Thread(target=work, daemon=True).start()

    def _download_progress(self, done, total):
        self._ui(self._set_brain, f"{done / total:.0%}", f"downloading, {done / 1e9:.1f} of {total / 1e9:.1f} GB")

    def _warm_up(self):
        """Load the model now, in the background, so the first question is fast. Runs in a worker thread."""
        self._ui(self._set_brain, "Getting ready", "")
        try:
            log.info("brain warmed up in %.1f s", self.brain.warm_up())
        except Exception:
            log.exception("warm-up failed")
        self._ui(self._set_brain, "Ready", self._where_it_runs())

    def _where_it_runs(self):
        r = self.brain.running()
        if not r:
            return self.brain.model
        where = ("graphics card" if r["gpu"] > 0.95 else "processor" if r["gpu"] < 0.05
                 else f"{r['gpu']:.0%} on graphics card")
        return f"{self.brain.model} on the {where}" if "%" not in where else f"{self.brain.model}, {where}"

    def _actions(self):
        """Everything in the Ctrl+K list: (name, hint, what to do)."""
        say = lambda text: (lambda: self._submit(text))  # noqa: E731
        put = lambda text: (lambda: self._put(text))  # noqa: E731
        on = lambda x: "on now" if x else "off now"  # noqa: E731
        return [
            ("New chat", "start fresh", self._new_chat),
            ("Ask my documents", "answers from your own files", lambda: self._set_docs_mode(True)),
            ("Chat", "normal chat again", lambda: self._set_docs_mode(False)),
            ("Talk", "Ctrl+Space", self._listen),
            ("Remind me", "at 3 pm to call back", put("remind me ")),
            ("Timer", "10 minutes", put("timer ")),
            ("Reminders", "what is waiting", say("reminders")),
            ("Breathe", "one calm minute", self._breathe),
            ("My day", "date, reminders and notes", say("brief")),
            ("Remember a note", "stays on this PC", put("remember that ")),
            ("My notes", "what I remember", say("what do you remember")),
            ("Open", "an app, website or folder", put("open ")),
            ("Search the web", "with Google", put("search for ")),
            ("Write a commit message", "from your changes", self._commit_message),
            ("Git basics", "", say("git help")), ("Learn to code", "free courses", say("learn")),
            ("Add documents", "opens the folder", self._open_docs_folder),
            ("Read my documents again", "after a change", say("update docs")),
            ("Read answers aloud", on(self.cfg["speak_replies"]), self._toggle_speak),
            ("Moving background", on(not self.cfg["still"]), self._toggle_still),
            ("Start with Windows", "so reminders always ring", say("start with windows")),
            ("Speed test", "how fast I am here", self._speed_test),
            ("Reconnect the AI", "if it is offline", self._check_brain),
            ("Lock my PC", "", say("lock my pc")),
            ("Help", "what I can do", say("help"))]

    def _stop(self):
        """Esc or the Stop button: stop writing and stop talking."""
        self.voice.hush()
        if self.breathing:
            self._end_breathing()
        elif self.busy:
            self.brain.stop()

    def _submit(self, text):
        text = text.strip()
        if not text or self.busy:
            return
        self.voice.hush()
        if START.match(plain(text)):
            self._breathe()
            return
        self._add("you", text)
        answer = kind_reply(text)
        if answer:
            self._say(answer)
            return
        low = text.lower().strip(" .!?")

        if low in ("clear", "new chat", "reset"):
            self._new_chat()
            return
        if low in ("commit message", "write a commit message", "write commit message"):
            self._commit_message()
            return
        if low in ("speed test", "speedtest", "test your speed", "how fast are you"):
            self._speed_test()
            return
        if low in ("brief", "shift brief", "morning brief", "daily brief", "good morning"):
            self._say(self._brief(), speak=low == "good morning")
            return
        m = re.match(r"^(?:use|switch to)\s+model\s+(\S+)$", low)
        if m:
            self._use_model(m.group(1))
            return
        if ollama_setup.wants_install(text):
            self._say(ollama_setup.install_ollama(), speak=False)
            return
        reply = autostart.handle(text, HERE, sys.executable if FROZEN else None)
        if reply is not None:
            self._say(reply, speak=False)
            return
        reply = self.reminders.handle(text)  # before memory, so "remind me…" isn't saved as a note
        if reply is not None:
            self._say(reply, speak=not reply.startswith(("Waiting", "Which one?")))
            self._show_numbers()
            return
        reply = self.memory.handle(text)
        if reply is not None:
            self._say(reply, speak=not reply.startswith("Here's what I remember"))
            self._show_numbers()
            return
        if low in ("docs folder", "open docs folder", "open my docs", "documents folder"):
            self._open_docs_folder()
            return
        if low in ("update docs", "reindex", "reindex docs", "refresh docs"):
            self._refresh_docs(announce=True)
            return
        if low in ("ask my docs", "docs mode", "docs on", "docs off"):
            self._set_docs_mode(low != "docs off")
            return
        m = re.match(r"^(?:docs?\s*:|ask my docs\s*:?|from my (?:docs|documents)\s*:?)\s*(.+)$", text, re.I | re.S)
        if m:
            self._ask_docs(m.group(1))
            return
        reply = commands.handle(text, self.name)
        if reply is not None:
            self._say(reply, speak=len(reply) < 300)
            return
        if self.docs_mode:
            self._ask_docs(text)
            return
        self._ask_brain(text)

    def _ask_brain(self, text):
        self.brain.system_prompt = self._instructions()
        notes = self.memory.question_block(text)  # the notes that matter for this question (kept on this PC only)
        self._run_answer(lambda: self.brain.chat_stream(text, notes))

    def _run_answer(self, stream, footer=None):
        """Show an answer while the brain writes it. `stream` gives the pieces; it and `footer` (which gets the full
        answer) run in a worker thread. `stream` may raise NoAnswer to say something instead."""
        self.busy = True
        self.brain.start()
        self._set_brain("Thinking", self.brain_state[1])
        self._begin_answer()
        speak = self.cfg["speak_replies"]

        def work():
            parts, sentences = [], Sentences()
            state = "Ready"
            try:
                for piece in stream():
                    if not parts:
                        piece = piece.lstrip()
                    if not piece:
                        continue
                    parts.append(piece)
                    self._ui(self._answer_piece, piece)
                    if speak and not self.brain.stopped:  # start talking after the first sentence, not at the end
                        for s in sentences.feed(piece):
                            self.voice.speak(s)
                text = "".join(parts)
                if speak and not self.brain.stopped:
                    self.voice.speak(sentences.rest())
                foot = footer(text) if footer and text else ""
                if isinstance(foot, tuple):  # it replaces the answer
                    text, foot = foot
                if self.brain.stopped:
                    foot = (foot + "\n" if foot else "") + "Stopped."
                self._ui(self._end_answer, text, foot)
                if self.brain.last_first_words is not None:
                    log.info("answer of %d letters, first words after %.1f s (%s)", len(text),
                             self.brain.last_first_words, self.brain.last_wait)
            except NoAnswer as e:
                self._ui(self._end_answer, str(e))
            except Exception as e:
                log.exception("brain request failed")
                state = "Offline"
                self._ui(self._end_answer, f"I couldn't reach the AI.\nOpen the Ollama app, then press Offline at the top. ({e})", "", "err")
            finally:
                self._ui(self._answer_done, state)
        threading.Thread(target=work, daemon=True).start()

    def _answer_done(self, state):
        self.busy = False
        if state == "Offline":
            self._set_brain("Offline", "press to try again", "fault")
        else:
            self._set_brain(state, self.brain_state[1])

    def _listen(self):
        if self.busy:
            return
        if not self.voice.can_listen:
            self._say("I can't hear you yet.\n" + self.voice.listen_error, "err", False)
            return
        self.busy = True
        self.voice.hush()  # so VEXOR doesn't hear itself
        self.listening = True
        self._set_status("Speak now")

        def work():
            text, err = self.voice.listen()
            self._ui(heard, text, err)

        def heard(text, err):
            self.busy = False
            self.listening = False
            self._set_status("")
            if text:
                self._submit(text)
            else:
                self._say(err, "err", False)
        threading.Thread(target=work, daemon=True).start()


def selftest(path):
    """Used by the app build: check that everything VEXOR needs is inside the app, then quit."""
    import importlib
    names = ["app_calm", "app_docs", "app_git", "app_reminders", "app_speed", "autostart", "brain", "commands", "docs",
             "memory", "ollama_setup", "quick", "reminders", "richtext", "screen", "selfsetup",
             "settings", "voice", "window",
             "pyttsx3", "speech_recognition", "pypdf", "docx"]
    lines = []
    for n in names:
        try:
            importlib.import_module(n)
            lines.append(f"ok {n}")
        except Exception as e:  # report every problem, not just the first
            lines.append(f"FAIL {n}: {e}")
    for folder, name, _ in window.FILES.values():
        lines.append(f"{'ok' if os.path.isfile(os.path.join(folder, name)) else 'FAIL'} file {name}")
    lines.append(f"browsers {window.browsers()}")
    lines.append(f"data folder {DATA_DIR}")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return 0 if not any(x.startswith("FAIL") for x in lines) else 1


def main():
    if "--selftest" in sys.argv[1:]:
        i = sys.argv.index("--selftest")
        sys.exit(selftest(sys.argv[i + 1] if len(sys.argv) > i + 1 else "vexor-selftest.txt"))
    quiet = "--minimized" in sys.argv[1:]
    running = os.path.join(DATA_DIR, "running.json")
    if window.show_running(running, {"do": "ping" if quiet else "show"}):
        return  # VEXOR is already running: its window comes up
    loop = window.Loop()
    VexorApp(loop, minimized=quiet)
    loop.run()
    try:
        os.remove(running)
    except OSError:
        pass


if __name__ == "__main__":
    main()
