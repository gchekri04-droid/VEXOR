"""VEXOR — your personal desktop assistant.

Run:  python vexor.py   (or double-click Start-VEXOR.bat)
"""
import datetime
import logging
import os
import queue
import re
import sys
import threading
import tkinter as tk
from tkinter import simpledialog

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
from theme import Theme, sharp_text
from voice import Sentences, Voice

logging.basicConfig(filename=os.path.join(DATA_DIR, "vexor.log"), level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("vexor")


class VexorApp(ScreenMixin, DocsMixin, RemindersMixin, GitMixin, SpeedMixin):
    def __init__(self, root, minimized=False):
        self.root = root
        self.minimized_start = minimized  # started by Windows at sign-in: stay quiet in the taskbar
        self.cfg = load_config()
        self.name = self.cfg["assistant_name"]
        self.memory = memory.Memory(os.path.join(DATA_DIR, "memory.json"))
        self.brain = Brain(self.cfg["model"], self._instructions(), keep_alive=self.cfg["keep_alive"],
                           context=self.cfg["context_size"])
        self.voice = Voice(rate=self.cfg["voice_rate"])
        self.ui_q = queue.Queue()
        self.busy = False
        self.docs = docs.DocLibrary(self.cfg["docs_folder"], os.path.join(DATA_DIR, "docs_index.json"),
                                    keep_alive=self.cfg["keep_alive"])
        self.docs_mode = False
        self.n_files = len(self.docs.list_files())
        self.reminders = reminders.Reminders(os.path.join(DATA_DIR, "reminders.json"))
        self.messages = []  # the conversation on screen
        self.waits = []  # seconds to the first words of each answer, for the status column
        self.last_speed = None
        self.waiting_since = None
        self.answering = False
        self.held = []  # messages that arrived while an answer was being written
        self.status_text = ""
        self.brain_state = ("Starting", "", None)
        if self.cfg["speak_replies"]:
            self.voice.warm_up()

        self.th = Theme(root, self.cfg["shift"])
        px = self.th.px
        root.title(self.name)
        root.geometry(f"{min(px(1160), root.winfo_screenwidth() - 40)}x{min(px(740), root.winfo_screenheight() - 90)}")
        root.minsize(px(460), px(420))
        try:
            root.iconbitmap(default=os.path.join(HERE, "assets", "vexor.ico"))
        except tk.TclError:  # not on Windows
            pass
        self._build_ui()
        self._show_welcome()
        root.after(50, self._drain_ui_queue)
        root.after(1000, self._tick_reminders)
        root.protocol("WM_DELETE_WINDOW", self._on_close)
        if minimized:
            root.iconify()

        if not self.cfg["your_name"]:
            root.after(300, self._ask_name)
        else:
            self._greet()
        self._check_brain()
        self._self_setup()
        if self.reminders.missed:
            root.after(800, self._announce_missed)

    def _instructions(self):
        """What the brain is told before every chat. Only changes when your name or notes change."""
        return system_prompt(self.cfg) + self.memory.always_block()

    # thread-safe UI updates: worker threads put callables on ui_q
    def _ui(self, fn, *args):
        self.ui_q.put((fn, args))

    def _drain_ui_queue(self):
        try:
            while True:
                fn, args = self.ui_q.get_nowait()
                fn(*args)
        except queue.Empty:
            pass
        except Exception:  # one bad update must not stop all the ones after it
            log.exception("window update failed")
        self.root.after(25, self._drain_ui_queue)

    def _say(self, text, tag=None, speak=True):
        self._add("bot", text, tag)
        if speak and self.cfg["speak_replies"]:
            self.voice.speak(text)

    def _note(self, text, tag="dim"):
        self._add("", text, tag)

    # ================= behaviour =================
    def _ask_name(self):
        name = simpledialog.askstring(self.name, f"Hi! I'm {self.name}. What should I call you?",
                                      parent=self.root)
        self.cfg["your_name"] = (name or "").strip()
        self._save_settings()
        self.brain.system_prompt = self._instructions()
        if self.welcome:
            self.welcome.destroy()
            self._show_welcome()
        self._greet()

    def _greet(self):
        if self.cfg["speak_replies"] and not self.minimized_start:
            who = self.cfg["your_name"]
            self.voice.speak(f"Hello{', ' + who if who else ''}. {self.name} online.")

    def _save_settings(self):
        try:
            save_config(self.cfg)
        except OSError:
            log.exception("settings not saved")

    def _toggle_speak(self):
        self.cfg["speak_replies"] = not self.cfg["speak_replies"]
        self._save_settings()
        self._show_speak()
        if self.cfg["speak_replies"]:
            self.voice.warm_up()
        else:
            self.voice.hush()

    def _new_chat(self):
        if self.busy:
            return
        self.voice.hush()
        self.brain.reset()
        self.messages = []
        self.chat.configure(state="normal")
        self.chat.delete("1.0", "end")
        self.chat.configure(state="disabled")
        self._redraw()

    def _brief_line(self):
        now = datetime.datetime.now()
        waiting = len(self.reminders.items)
        due = (f"{waiting} reminder{'s' if waiting != 1 else ''} waiting" if waiting else "No reminders waiting")
        return f"{now.strftime('%A')}, {now.strftime('%B')} {now.day}. {due}."

    def _brief(self):
        """ "brief": the start-of-shift summary, put together without the AI brain."""
        lines = [self._brief_line()]
        for it in self.reminders.items[:5]:
            lines.append(f"- {reminders.clock_text(it['due'], self.reminders.now())}: {it['message'] or it['kind']}")
        if self.memory.notes:
            lines.append("Your latest notes:")
            lines += [f"- {n['text']}" for n in self.memory.notes[-3:]]
        self.n_files = len(self.docs.list_files())
        if self.n_files:
            lines.append(f"{self.n_files} file{'s' if self.n_files != 1 else ''} ready for Ask my docs.")
        return "\n".join(lines)

    def _check_brain(self):
        def work():
            ok, msg = self.brain.status()
            if not ok and self.brain.installed_models() is None:  # Ollama isn't answering
                exe = ollama_setup.find_ollama()
                if exe is None:
                    self._ui(self._set_brain, "Not installed", "say: install ollama", "fault")
                    self._ui(self._say, ollama_setup.NOT_INSTALLED, "err", False)
                    return
                self._ui(self._set_brain, "Starting", "")
                ollama_setup.start_ollama(exe)
                ollama_setup.wait_until_up(lambda: self.brain.installed_models() is not None, 20)
                ok, msg = self.brain.status()
            if not ok and self.brain.installed_models() is not None:  # running, but the model is missing
                self._ui(self._note, f"Downloading my AI brain ({self.brain.model}), one time. This can take a while. "
                                     "Instant tools work in the meantime.")
                if selfsetup.pull_model(self.brain.url, self.brain.model, self._download_progress):
                    ok, msg = self.brain.status()
            if not ok:
                self._ui(self._set_brain, "Offline", "press here to try again", "fault")
                self._ui(self._say, "My AI brain is offline, but instant tools still work. " + msg, "err", False)
                return
            self._warm_up()
        threading.Thread(target=work, daemon=True).start()

    def _download_progress(self, done, total):
        self._ui(self._set_brain, f"{done / total:.0%}", f"downloading, {done / 1e9:.1f} of {total / 1e9:.1f} GB")

    def _warm_up(self):
        """Load the model now, in the background, so the first question is fast. Runs in a worker thread."""
        self._ui(self._set_brain, "Warming up", "you can already type")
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
        return [
            ("New chat", "Ctrl+N", self._new_chat),
            ("Ask my docs", "answers from your own files", lambda: self._set_docs_mode(True)),
            ("Chat", "normal chat, not from your files", lambda: self._set_docs_mode(False)),
            ("Talk", "Ctrl+Space", self._listen),
            ("Brief", "today, reminders and notes", say("brief")),
            ("Timer", "for example: timer 10 minutes", put("timer ")),
            ("Remind me", "for example: at 3 pm to call back", put("remind me ")),
            ("Reminders", "see what is waiting", say("reminders")),
            ("Remember a note", "kept on this PC", put("remember that ")),
            ("Memory", "see your notes", say("what do you remember")),
            ("Open docs folder", "add PDFs, Word files or notes", self._open_docs_folder),
            ("Read my docs again", "after changing files", say("update docs")),
            ("Commit message", "written from your repo changes", self._commit_message),
            ("Git help", "the basics", say("git help")), ("Learn", "learning path", say("learn")),
            ("Open an app, site or folder", "for example: open notepad", put("open ")),
            ("Search the web", "opens Google", put("search for ")),
            ("Speed test", "how fast is my brain on this PC?", self._speed_test),
            ("Day or night colours", "change the look", self._change_shift),
            ("Read replies aloud", "on or off", self._toggle_speak),
            ("Start with Windows", "so reminders ring after a restart", say("start with windows")),
            ("Lock my PC", "", say("lock my pc")), ("Check my brain", "reconnect to Ollama", self._check_brain),
            ("Help", "everything you can say", say("help"))]

    def _send_or_stop(self):
        if self.busy:
            self._stop()
        else:
            self._submit()

    def _stop(self):
        """Esc or the Stop button: stop writing and stop talking."""
        self.voice.hush()
        if self.busy:
            self.brain.stop()

    def _submit(self, text=None):
        typed = text is None
        text = (self.entry.get("1.0", "end-1c") if typed else text).strip()
        if not text or self.busy:
            return
        if typed:
            self.entry.delete("1.0", "end")
        self.voice.hush()
        self._add("you", text)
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
            self._say(reply, speak=not reply.startswith(("Waiting:", "Which one?")))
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
                if self.brain.stopped:
                    foot = (foot + "\n" if foot else "") + "Stopped."
                self._ui(self._end_answer, text, foot)
                if self.brain.last_first_words is not None:
                    self._ui(self._timed_answer, self.brain.last_first_words, self.brain.last_speed)
                    log.info("answer of %d letters, first words after %.1f s (%s)", len(text),
                             self.brain.last_first_words, self.brain.last_wait)
            except NoAnswer as e:
                self._ui(self._end_answer, str(e))
            except Exception as e:
                log.exception("brain request failed")
                state = "Offline"
                self._ui(self._end_answer, f"I couldn't reach my AI brain ({e}). Make sure the Ollama app is running, "
                                           "then press AI brain on the right, or Ctrl+K and Check my brain.", "", "err")
            finally:
                self._ui(self._answer_done, state)
        threading.Thread(target=work, daemon=True).start()

    def _timed_answer(self, first_words, speed):
        self.waits.append(first_words)
        self.last_speed = speed or self.last_speed
        self._show_numbers()

    def _answer_done(self, state):
        self.busy = False
        if state == "Offline":
            self._set_brain("Offline", "press here to try again", "fault")
        else:
            self._set_brain(state, self.brain_state[1])

    def _listen(self):
        if self.busy:
            return
        if not self.voice.can_listen:
            self._say("Voice input isn't available: " + self.voice.listen_error, "err", False)
            return
        self.busy = True
        self.voice.hush()  # so VEXOR doesn't hear itself
        self.mic_btn.configure(text="Listening")
        self.mic_btn.set_kind("alert")
        self._set_status("Speak now")

        def work():
            text, err = self.voice.listen()
            self._ui(heard, text, err)

        def heard(text, err):
            self.busy = False
            self.mic_btn.configure(text="Talk")
            self.mic_btn.set_kind("quiet")
            self._set_status("")
            if text:
                self._submit(text)
            else:
                self._say(err, "err", False)
        threading.Thread(target=work, daemon=True).start()


def selftest(path):
    """Used by the app build: check that everything VEXOR needs is inside the app, then quit."""
    import importlib
    names = ["app_docs", "app_git", "app_reminders", "app_speed", "autostart", "brain", "commands", "docs",
             "memory", "ollama_setup", "quick", "reminders", "richtext", "screen", "selfsetup",
             "settings", "theme", "voice", "widgets",
             "pyttsx3", "speech_recognition", "pypdf", "docx"]
    lines = []
    for n in names:
        try:
            importlib.import_module(n)
            lines.append(f"ok {n}")
        except Exception as e:  # report every problem, not just the first
            lines.append(f"FAIL {n}: {e}")
    try:
        r = tk.Tk()
        r.destroy()
        lines.append("ok tkinter window")
    except Exception as e:
        lines.append(f"FAIL tkinter window: {e}")
    lines.append(f"data folder {DATA_DIR}")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return 0 if not any(x.startswith("FAIL") for x in lines) else 1


def main():
    if "--selftest" in sys.argv[1:]:
        i = sys.argv.index("--selftest")
        sys.exit(selftest(sys.argv[i + 1] if len(sys.argv) > i + 1 else "vexor-selftest.txt"))
    sharp_text()
    root = tk.Tk()
    VexorApp(root, minimized="--minimized" in sys.argv[1:])
    root.mainloop()


if __name__ == "__main__":
    main()
