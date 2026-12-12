"""VEXOR — your personal desktop assistant.

Run:  python vexor.py   (or double-click Start-VEXOR.bat)
"""
import json
import logging
import os
import queue
import re
import threading
import tkinter as tk
from tkinter import filedialog, simpledialog

import commands
import docs
import hud
import memory
import reminders
from brain import Brain
from voice import Voice

HERE = os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(filename=os.path.join(HERE, "vexor.log"), level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("vexor")
CONFIG_PATH = os.path.join(HERE, "config.json")
DEFAULT_CONFIG = {
    "assistant_name": "VEXOR",
    "your_name": "",
    "model": "llama3.2",
    "speak_replies": True,
    "voice_rate": 185,
    "keep_alive": "30m",
    "docs_folder": os.path.join(os.path.expanduser("~"), "Documents", "VEXOR Docs"),
}

# ---- colours (futuristic HUD theme, shared with hud.py) ----
BG, PANEL, ACCENT, TEXT, DIM, USER, ERR = hud.BG, hud.PANEL, hud.CYAN, hud.TEXT, hud.MUTED, hud.VIOLET, hud.ERR


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            cfg.update(json.load(f))
    except (OSError, ValueError):
        pass
    return cfg


def save_config(cfg):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def system_prompt(cfg):
    who = cfg["your_name"] or "the user"
    return (
        f"You are {cfg['assistant_name']}, a friendly, sharp personal AI assistant running on "
        f"{who}'s Windows PC. Address them as {who}. Keep answers short and clear (2-5 sentences) "
        "unless asked for detail, because replies may be read aloud. "
        f"{who} is new to GitHub and coding: explain git and GitHub simply, step by step, "
        "mentioning the matching GitHub Desktop button when relevant. "
        "If you are not sure of something, say so honestly instead of guessing."
    )


class VexorApp:
    def __init__(self, root):
        self.root = root
        self.cfg = load_config()
        self.name = self.cfg["assistant_name"]
        self.brain = Brain(self.cfg["model"], system_prompt(self.cfg), keep_alive=self.cfg["keep_alive"])
        self.voice = Voice(rate=self.cfg["voice_rate"])
        self.ui_q = queue.Queue()
        self.busy = False
        self.docs = docs.DocLibrary(self.cfg["docs_folder"], os.path.join(HERE, "docs_index.json"))
        self.docs_mode = False
        self.memory = memory.Memory(os.path.join(HERE, "memory.json"))
        self.reminders = reminders.Reminders(os.path.join(HERE, "reminders.json"))

        root.title(f"{self.name} — Personal Assistant")
        root.geometry("1020x680")
        root.minsize(560, 460)
        root.configure(bg=BG)
        hud.fade_in(root)
        self.f_disp = hud.pick_font(root, "Bahnschrift", "Segoe UI Semibold", "DejaVu Sans")
        self.f_body = hud.pick_font(root, "Segoe UI", "Inter", "DejaVu Sans")
        self.f_mono = hud.pick_font(root, "Cascadia Mono", "Consolas", "DejaVu Sans Mono")
        self.f_serif = hud.pick_font(root, "Constantia", "Georgia", "DejaVu Serif")
        self._build_ui()
        root.after(50, self._drain_ui_queue)
        root.after(1000, self._tick_reminders)

        if not self.cfg["your_name"]:
            root.after(300, self._ask_name)
        else:
            self._greet()
        self._check_brain()
        if self.reminders.missed:
            root.after(800, self._announce_missed)

    # ================= UI =================
    def _build_ui(self):
        top = tk.Frame(self.root, bg=BG)
        top.pack(fill="x", padx=18, pady=(14, 8))
        self.core = hud.Core(top, size=46)
        self.core.pack(side="left")
        titles = tk.Frame(top, bg=BG)
        titles.pack(side="left", padx=(10, 0))
        tk.Label(titles, text=" ".join(self.name), fg=TEXT, bg=BG, font=(self.f_serif, 21)).pack(anchor="w")
        self.status = tk.Label(titles, text="STARTING…", fg=DIM, bg=BG, font=(self.f_mono, 9))
        self.status.pack(anchor="w")

        self.speak_var = tk.BooleanVar(value=self.cfg["speak_replies"])
        tk.Checkbutton(top, text="Speak replies", variable=self.speak_var, command=self._toggle_speak,
                       fg=DIM, bg=BG, selectcolor=PANEL, activebackground=BG, highlightthickness=0, bd=0,
                       activeforeground=TEXT, font=(self.f_body, 10)).pack(side="right")

        hud.Trace(self.root, height=2).pack(fill="x", padx=18)

        bar = tk.Frame(self.root, bg=BG)
        bar.pack(fill="x", padx=18, pady=(10, 8))
        self.docs_btn = self._button(bar, "📄  Ask my docs: off", self._toggle_docs, small=True)
        self.docs_btn.pack(side="left", padx=(0, 6))
        for label, cmd in (("Docs folder", self._open_docs_folder), ("Memory", lambda: self._submit("what do you remember")),
                           ("Reminders", lambda: self._submit("reminders")), ("Commit message", self._commit_message),
                           ("Git help", lambda: self._submit("git help")),
                           ("Commands", lambda: self._submit("help")), ("New chat", self._new_chat),
                           ("Reconnect", self._check_brain)):
            self._button(bar, label, cmd, small=True).pack(side="left", padx=(0, 6))

        bottom = tk.Frame(self.root, bg=BG)
        bottom.pack(side="bottom", fill="x", padx=18, pady=14)  # packed first so it is never cut off
        frame = tk.Frame(self.root, bg=hud.LINE, padx=1, pady=1)  # 1px border around the chat
        frame.pack(fill="both", expand=True, padx=18)
        self.chat = tk.Text(frame, bg=PANEL, fg=TEXT, wrap="word", relief="flat", bd=0,
                            font=(self.f_body, 11), padx=16, pady=14, state="disabled",
                            insertbackground=TEXT, spacing1=2, spacing3=2, highlightthickness=0)
        self.chat.pack(fill="both", expand=True)
        self.chat.tag_configure("you", foreground=hud.GOLD, font=(self.f_body, 11, "bold"))
        self.chat.tag_configure("bot", foreground=ACCENT, font=(self.f_body, 11, "bold"))
        self.chat.tag_configure("err", foreground=ERR)
        self.chat.tag_configure("alarm", foreground=hud.GOLD, font=(self.f_body, 12, "bold"))
        self.chat.tag_configure("dim", foreground=DIM, font=(self.f_mono, 10))
        self.dots = hud.Dots(self.chat)

        self.entry_box = tk.Frame(bottom, bg=hud.LINE, padx=1, pady=1)
        self.entry_box.pack(side="left", fill="x", expand=True)
        self.entry = tk.Entry(self.entry_box, bg=hud.PANEL2, fg=TEXT, relief="flat", bd=0, font=(self.f_body, 12),
                              insertbackground=ACCENT, highlightthickness=0)
        self.entry.pack(fill="x", ipady=10, ipadx=10)
        self.entry.bind("<Return>", lambda e: self._submit())
        self.entry.bind("<FocusIn>", lambda e: self.entry_box.configure(bg=ACCENT))
        self.entry.bind("<FocusOut>", lambda e: self.entry_box.configure(bg=hud.LINE))
        self.entry.focus_set()
        self.mic_btn = self._button(bottom, "🎤  Talk", self._listen)
        self.mic_btn.pack(side="left", padx=(8, 0), fill="y")
        self._button(bottom, "Send  ➤", self._submit, primary=True).pack(side="left", padx=(8, 0), fill="y")
        self.root.bind("<Control-space>", lambda e: self._listen())

    def _button(self, parent, text, cmd, small=False, primary=False):
        return hud.GlowButton(parent, text, cmd, font=(self.f_body, 9 if small else 11, "bold" if primary else "normal"),
                              primary=primary, padx=12 if small else 16, pady=5 if small else 9)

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
        self.root.after(50, self._drain_ui_queue)

    def _write(self, text, tag=None):
        self.chat.configure(state="normal")
        self.chat.insert("end", text, tag)
        self.chat.see("end")
        self.chat.configure(state="disabled")

    def _say(self, text, tag=None, speak=True):
        self._write(f"{self.name}: ", "bot")
        self._write(text + "\n\n", tag)
        if speak and self.speak_var.get():
            self.voice.speak(text)

    def _set_status(self, text, colour=DIM, state=None):
        self.status.configure(text=text.upper(), fg=colour)
        if state is None:
            low = text.lower()
            state = ("think" if "thinking" in low or "writing" in low else "listen" if "listening" in low
                     else "offline" if ("offline" in low or "not running" in low or "not downloaded" in low) else "idle")
        self.core.set_state(state)

    # ================= behaviour =================
    def _ask_name(self):
        name = simpledialog.askstring(self.name, f"Hi! I'm {self.name}. What should I call you?",
                                      parent=self.root)
        self.cfg["your_name"] = (name or "").strip()
        save_config(self.cfg)
        self.brain.system_prompt = system_prompt(self.cfg)
        self._greet()

    def _greet(self):
        who = self.cfg["your_name"]
        self._say(f"Hello{', ' + who if who else ''}. {self.name} online. "
                  "Type or press Talk (Ctrl+Space). Say 'help' to see what I can do.")

    def _toggle_speak(self):
        self.cfg["speak_replies"] = self.speak_var.get()
        save_config(self.cfg)

    def _new_chat(self):
        self.brain.reset()
        self.chat.configure(state="normal")
        self.chat.delete("1.0", "end")
        self.chat.configure(state="disabled")
        self._say("Fresh start. What's next?", speak=False)

    def _check_brain_quiet(self):
        def work():
            ok, msg = self.brain.status()
            self._ui(self._set_status, ("● " if ok else "○ ") + msg, ACCENT if ok else ERR)
        threading.Thread(target=work, daemon=True).start()

    def _check_brain(self):
        def work():
            ok, msg = self.brain.status()
            self._ui(self._set_status, ("● " if ok else "○ ") + msg, ACCENT if ok else ERR)
            if not ok:
                self._ui(self._say, "My AI brain is offline, but commands still work. " + msg, "err", False)
                return
            # load the model now, in the background, so the first question is fast
            self._ui(self._set_status, "Warming up my brain… (you can already type)", ACCENT)
            try:
                secs = self.brain.warm_up()
                log.info("brain warmed up in %.1f s", secs)
                self._ui(self._set_status, f"● Brain ready ({self.brain.model}) · warmed up in {secs:.1f}s", ACCENT)
            except Exception:
                log.exception("warm-up failed")
                self._ui(self._set_status, "● " + msg, ACCENT)
        threading.Thread(target=work, daemon=True).start()

    def _submit(self, text=None):
        text = (text if text is not None else self.entry.get()).strip()
        if not text or self.busy:
            return
        self.entry.delete(0, "end")
        self._write("You: ", "you")
        self._write(text + "\n\n")

        if text.lower().strip(" .!") in ("clear", "new chat", "reset"):
            self._new_chat()
            return
        if "commit message" in text.lower():
            self._commit_message()
            return
        reply = self.reminders.handle(text)  # before memory, so "remind me…" isn't saved as a note
        if reply is not None:
            self._say(reply, speak=not reply.startswith(("Waiting:", "Which one?")))
            return
        reply = self.memory.handle(text)
        if reply is not None:
            self._say(reply, speak=not reply.startswith("Here's what I remember"))
            return
        low = text.lower().strip(" .!?")
        if low in ("docs folder", "open docs folder", "open my docs", "documents folder"):
            self._open_docs_folder()
            return
        if low in ("update docs", "reindex", "reindex docs", "refresh docs"):
            self._refresh_docs(announce=True)
            return
        if low in ("ask my docs", "docs mode", "docs on", "docs off"):
            self._toggle_docs()
            return
        m = re.match(r"^(?:docs?\s*:|ask my docs\s*:?|from my (?:docs|documents)\s*:?)\s*(.+)$", text, re.I)
        if m:
            self._ask_docs(m.group(1))
            return
        reply = commands.handle(text, self.name)
        if reply is not None:
            self._say(reply)
            return
        if self.docs_mode:
            self._ask_docs(text)
            return
        self._ask_brain(text)

    # ================= reminders & timers =================
    def _tick_reminders(self):
        try:
            if not self.busy:  # never interrupt an answer that is still being written
                for it in self.reminders.due():
                    self._alert(reminders.Reminders.announce(it))
        except Exception:
            logging.exception("reminder tick failed")
        self.root.after(1000, self._tick_reminders)

    def _alert(self, text):
        self._write(f"{self.name}: ", "bot")
        self._write(text + "\n\n", "alarm")
        self._beep()
        try:  # bring the window to the front for a moment so the reminder is seen
            self.root.deiconify()
            self.root.lift()
            self.root.attributes("-topmost", True)
            self.root.after(1500, lambda: self.root.attributes("-topmost", False))
        except tk.TclError:
            pass
        if self.speak_var.get():
            self.voice.speak(text.replace("⏰", "").strip())

    def _beep(self):
        if commands.IS_WINDOWS:
            try:
                import winsound
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
                return
            except (ImportError, RuntimeError):
                pass
        self.root.bell()

    def _announce_missed(self):
        missed = self.reminders.missed
        self.reminders.missed = []
        lines = [f"• {reminders.Reminders.announce(it).replace('⏰ ', '')} (was due "
                 f"{it['due'].strftime('%a %d %b %I:%M %p').replace(' 0', ' ')})" for it in missed]
        self._alert("⏰ While I was closed, these came due:\n" + "\n".join(lines))

    # ================= ask my documents =================
    def _open_docs_folder(self):
        os.makedirs(self.cfg["docs_folder"], exist_ok=True)
        commands._open_path(self.cfg["docs_folder"])
        self._say("Opened your docs folder. Put PDFs, Word files or notes in it, then ask me about them.", speak=False)

    def _toggle_docs(self):
        self.docs_mode = not self.docs_mode
        self.docs_btn.configure(text="📄  Ask my docs: " + ("ON" if self.docs_mode else "off"))
        if self.docs_mode:
            self.docs_btn.set_colors(hud.blend(hud.PANEL2, hud.GOLD, 0.35))
            self._refresh_docs(announce=True)
        else:
            self.docs_btn.set_colors(hud.PANEL2, hud.blend(hud.PANEL2, hud.CYAN, 0.28))
            self._say("Back to normal chat.", speak=False)

    def _refresh_docs(self, announce=False, then=None):
        """Index new or changed files in a worker thread, then optionally run `then`."""
        self.busy = True
        self._set_status("Reading your documents…", ACCENT, "think")

        def work():
            try:
                n_files, n_chunks, _ = self.docs.refresh()
                if announce:
                    if n_files == 0:
                        self._ui(self._say, "Your docs folder is empty. Click 'Docs folder', drop in PDFs, "
                                            "Word files or notes, then ask me anything about them.", None, False)
                    else:
                        how = ("searching by meaning" if self.docs.mode == "meaning" else
                               "searching by keywords (for smarter search run: ollama pull " + docs.EMBED_MODEL + ")")
                        self._ui(self._say, f"I've read {n_files} file(s), {n_chunks} passages, {how}. "
                                            "Ask me anything about them.", None, False)
                for f, err in self.docs.problems:
                    self._ui(self._write, f"Couldn't read {f}: {err}\n\n", "err")
                self._ui(self._check_brain_quiet)
            except Exception as e:
                log.exception("docs refresh failed")
                self._ui(self._say, f"I couldn't read your docs folder ({e}).", "err", False)
            finally:
                self.busy = False
            if then:
                self._ui(then)
        threading.Thread(target=work, daemon=True).start()

    def _ask_docs(self, question):
        self._refresh_docs(then=lambda: self._answer_from_docs(question))

    def _answer_from_docs(self, question):
        hits = self.docs.search(question)
        if not self.docs.chunks:
            self._say("There's nothing in your docs folder yet. Click 'Docs folder' and add some files.", speak=False)
            return
        if not hits:
            self._say("I couldn't find anything about that in your documents.")
            return
        self.busy = True
        self._set_status("Reading the best passages…", ACCENT, "think")
        self._write(f"{self.name}: ", "bot")
        self.dots.start()
        speak = self.speak_var.get()

        def work():
            parts = []
            try:
                for piece in self.brain.ask_stream(docs.build_prompt(question, hits)):
                    if not parts:
                        self._ui(self.dots.stop)
                    parts.append(piece)
                    self._ui(self._write, piece)
                self._ui(self.dots.stop)
                self._ui(self._write, "\n" + docs.sources_text(hits, "".join(parts)) + "\n\n", "dim")
                if speak:
                    self.voice.speak(re.sub(r"\[\d+\]", "", "".join(parts)))
                self._ui(self._set_status, f"● Answered from {len(hits)} passage(s) in your documents", ACCENT)
            except Exception as e:
                log.exception("docs answer failed")
                self._ui(self.dots.stop)
                self._ui(self._write, f"I couldn't reach my AI brain ({e}). Is Ollama running?\n\n", "err")
                self._ui(self._set_status, "○ Brain offline", ERR)
            finally:
                self.busy = False
        threading.Thread(target=work, daemon=True).start()

    def _ask_brain(self, text):
        # give the brain the notes that matter for this question (kept on this PC only)
        self.brain.system_prompt = system_prompt(self.cfg) + self.memory.prompt_block(text)
        self.busy = True
        self._set_status("Thinking…", ACCENT)
        self._write(f"{self.name}: ", "bot")
        self.dots.start()
        speak = self.speak_var.get()  # read Tk variables on the UI thread only

        def work():
            parts = []
            log.info("question sent to brain (%d chars)", len(text))
            try:
                for piece in self.brain.chat_stream(text):
                    if not parts:
                        log.info("first words received")
                        self._ui(self.dots.stop)
                    parts.append(piece)
                    self._ui(self._write, piece)
                self._ui(self.dots.stop)
                self._ui(self._write, "\n\n")
                if speak:
                    self.voice.speak("".join(parts))
                fw = self.brain.last_first_words
                timing = f" · first words in {fw:.1f}s" if fw is not None else ""
                self._ui(self._set_status, f"● Brain online ({self.brain.model}){timing}", ACCENT)
                log.info("answer complete (%d chars), first words after %s s", len("".join(parts)),
                         f"{fw:.1f}" if fw is not None else "?")
            except Exception as e:
                log.exception("brain request failed")
                self._ui(self.dots.stop)
                self.brain.history = self.brain.history[:-1]  # drop the unanswered question
                self._ui(self._write, f"I couldn't reach my AI brain ({e}).\n"
                                      "Make sure the Ollama app is running, then click Reconnect.\n\n", "err")
                self._ui(self._set_status, "○ Brain offline", ERR)
            finally:
                self.busy = False
        threading.Thread(target=work, daemon=True).start()

    def _listen(self):
        if self.busy:
            return
        if not self.voice.can_listen:
            self._say("Voice input isn't available: " + self.voice.listen_error, "err", False)
            return
        self.busy = True
        self.mic_btn.configure(text="●  Listening")
        self.mic_btn.set_colors(ERR)
        self._set_status("Listening… speak now", ACCENT)

        def work():
            text, err = self.voice.listen()
            self.busy = False
            self._ui(self.mic_btn.configure, {"text": "🎤  Talk"})
            self._ui(self.mic_btn.set_colors, hud.PANEL2, hud.blend(hud.PANEL2, hud.CYAN, 0.28))
            if text:
                self._ui(self._submit, text)  # sets "Thinking…" itself
            else:
                self._ui(self._check_brain_quiet)
                self._ui(self._say, err, "err", False)
        threading.Thread(target=work, daemon=True).start()

    def _commit_message(self):
        if self.busy:
            return
        start = os.path.join(os.path.expanduser("~"), "Documents", "GitHub")
        repo = filedialog.askdirectory(title="Pick the repository folder",
                                       initialdir=start if os.path.isdir(start) else None)
        if not repo:
            return
        ok, diff = commands.repo_diff(repo)
        if not ok:
            self._say(diff, "err")
            return
        self.busy = True
        self._set_status("Writing commit message…", ACCENT)

        def work():
            try:
                msg = self.brain.ask_once(
                    "Write a git commit message for these changes. Line 1: a summary under 60 "
                    "characters in imperative mood (e.g. 'Add login page'). Then a blank line and "
                    "up to 3 short bullet points. Output ONLY the message.\n\n" + diff)
                self._ui(self._say, "Here's a commit message — paste it into GitHub Desktop's "
                                    "Summary/Description boxes:", None, False)
                self._ui(self._write, msg + "\n\n", "dim")
                self._ui(self._copy, msg)
                self._ui(self._set_status, "Commit message copied to clipboard ✓", ACCENT)
            except Exception as e:
                self._ui(self._say, f"I couldn't reach my AI brain ({e}). Is Ollama running?", "err", False)
            finally:
                self.busy = False
        threading.Thread(target=work, daemon=True).start()

    def _copy(self, text):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)


def main():
    root = tk.Tk()
    VexorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
