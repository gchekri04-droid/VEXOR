"""VEXOR's window: the tool list on the left, the conversation in the middle, the status column on the right.

The conversation is written like a control-room event list: time, who, what.
"""
import datetime
import os
import time
import tkinter as tk

import reminders
import richtext
from settings import HERE
from widgets import Button, Faceplate, Palette, Scrollbar, Trend, WorkLine

SLOW = 3.0  # seconds to the first words; answers slower than this show in amber
HINT = "Ask anything, or type / for the list of tools"
STATUS_FROM = 1000  # window width (at 100% scaling) from which the status column is shown
TOOLS_FROM = 720


def _clock():
    return datetime.datetime.now().strftime("%I:%M %p").lstrip("0")


class ScreenMixin:
    # ================= building =================
    def _build_ui(self):
        root, th = self.root, self.th
        for w in root.winfo_children():
            w.destroy()
        root.configure(bg=th.bg)
        self.palette = None
        self.welcome = None
        self._build_tools()
        self._build_status()
        self._build_middle()
        root.bind("<Control-space>", lambda e: self._listen())
        root.bind("<Control-k>", lambda e: self._open_palette())
        root.bind("<Control-n>", lambda e: self._new_chat())
        root.bind("<Escape>", lambda e: self._stop())
        root.bind("<Configure>", self._fit)
        self._shown = None
        self._fit()

    def _build_tools(self):
        th = self.th
        self.tools = tk.Frame(self.root, bg=th.rail, width=th.px(196))
        self.tools.pack_propagate(False)
        head = tk.Frame(self.tools, bg=th.rail)
        head.pack(fill="x", padx=th.px(14), pady=(th.px(16), th.px(14)))
        size = min((32, 40, 48, 64), key=lambda s: abs(s - th.px(32)))
        try:
            self.logo = tk.PhotoImage(file=os.path.join(HERE, "assets", f"logo-{size}.png"))
            tk.Label(head, image=self.logo, bg=th.rail, bd=0).pack(side="left", padx=(0, th.px(10)))
        except tk.TclError:  # the picture is missing: the name alone is fine
            pass
        tk.Label(head, text=self.name, bg=th.rail, fg=th.text, font=th.font("sign", 21)).pack(side="left")

        def tool(text, command, kind="quiet", **pack):
            b = Button(self.tools, th, text, command, kind, anchor="w", padx=10)
            b.pack(fill="x", padx=th.px(8), pady=th.px(1), **pack)
            return b
        tool("New chat", self._new_chat, "box").pack_configure(pady=(0, th.px(12)))
        for text, command in (("Reminders", lambda: self._submit("reminders")),
                              ("Memory", lambda: self._submit("what do you remember")),
                              ("Docs folder", self._open_docs_folder), ("Commit message", self._commit_message),
                              ("Git help", lambda: self._submit("git help")), ("Speed test", self._speed_test)):
            tool(text, command)
        tool("All tools   Ctrl+K", self._open_palette)
        self.shift_btn = tool(f"Colours: {th.shift} shift", self._change_shift, side="bottom")
        self.shift_btn.pack_configure(pady=(th.px(1), th.px(12)))
        self.speak_btn = tool("", self._toggle_speak, side="bottom")
        self._show_speak()

    def _build_status(self):
        th = self.th
        self.side = tk.Frame(self.root, bg=th.bg, width=th.px(236))
        self.side.pack_propagate(False)

        def plate(title, command=None):
            p = Faceplate(self.side, th, title, command)
            p.pack(fill="x", padx=(0, th.px(14)), pady=(0, th.px(8)))
            return p
        tk.Frame(self.side, bg=th.bg, height=th.px(14)).pack()
        self.p_brain = plate("AI brain", self._check_brain)
        self.p_first = plate("First words after")
        self.trend = Trend(self.p_first.inside, th, SLOW)
        self.trend.pack(fill="x", pady=(th.px(8), 0))
        self.p_next = plate("Next reminder", lambda: self._submit("reminders"))
        self.p_know = plate("What I can use", lambda: self._submit("what do you remember"))
        tk.Label(self.side, bg=th.bg, fg=th.muted, font=th.font("body", 12), justify="left", anchor="w",
                 wraplength=th.px(210), text="Chats, notes and files stay on this PC. Only Talk uses the internet, "
                                             "to turn your voice into text.").pack(
            side="bottom", fill="x", padx=(th.px(4), th.px(14)), pady=th.px(14))
        self._show_brain()
        self._show_numbers()

    def _build_middle(self):
        th = self.th
        self.middle = tk.Frame(self.root, bg=th.bg)
        bottom = tk.Frame(self.middle, bg=th.bg)
        bottom.pack(side="bottom", fill="x", padx=th.px(18), pady=(0, th.px(16)))  # first, so it is never cut off
        self.work_line = WorkLine(bottom, th)
        self.work_line.pack(fill="x", pady=(0, th.px(10)))
        above = tk.Frame(bottom, bg=th.bg)
        above.pack(fill="x", pady=(0, th.px(8)))
        self.chat_btn = Button(above, th, "Chat", lambda: self._set_docs_mode(False), size=12, padx=12, pady=4)
        self.chat_btn.pack(side="left")
        self.docs_btn = Button(above, th, "Ask my docs", lambda: self._set_docs_mode(True), size=12, padx=12, pady=4)
        self.docs_btn.pack(side="left", padx=th.px(4))
        self.status = tk.Label(above, text=self.status_text, bg=th.bg, fg=th.muted, font=th.font("body", 12))
        self.status.pack(side="right")
        self._show_mode()

        self.box = tk.Frame(bottom, bg=th.field, highlightthickness=th.px(1), highlightbackground=th.line,
                            highlightcolor=th.accent)
        self.box.pack(fill="x")
        self.send_btn = Button(self.box, th, "Send", self._send_or_stop, "main", size=14, padx=18, pady=8)
        self.send_btn.pack(side="right", anchor="s", padx=th.px(6), pady=th.px(6))
        self.mic_btn = Button(self.box, th, "Talk", self._listen, size=14, padx=12, pady=8)
        self.mic_btn.pack(side="right", anchor="s", pady=th.px(6))
        self.entry = tk.Text(self.box, height=1, wrap="word", bg=th.field, fg=th.text, relief="flat", bd=0,
                             font=th.font("body", 15), insertbackground=th.accent, highlightthickness=0, undo=True,
                             padx=th.px(14), pady=th.px(13))
        self.entry.pack(side="left", fill="x", expand=True)
        self.hint = tk.Label(self.box, text=HINT, bg=th.field, fg=th.muted, font=th.font("body", 15), cursor="xterm",
                             bd=0, padx=0, pady=0)
        self.hint.bind("<Button-1>", lambda e: self.entry.focus_set())
        self.entry.bind("<Return>", self._enter)
        self.entry.bind("<Tab>", self._tab)
        self.entry.bind("<Up>", self._last_question)
        self.entry.bind("<Key-slash>", self._slash)
        self.entry.bind("<<Modified>>", self._typed)
        self.entry.bind("<FocusIn>", lambda e: self.box.configure(highlightbackground=th.accent))
        self.entry.bind("<FocusOut>", lambda e: self.box.configure(highlightbackground=th.line))
        self._show_hint()

        area = tk.Frame(self.middle, bg=th.bg)
        area.pack(fill="both", expand=True, padx=(th.px(18), th.px(8)), pady=(th.px(14), th.px(8)))
        gutter = th.px(126)
        self.chat = tk.Text(area, bg=th.bg, fg=th.text, wrap="word", relief="flat", bd=0, font=th.font("body", 15),
                            padx=th.px(4), pady=th.px(6), state="disabled", highlightthickness=0, cursor="arrow",
                            tabs=(th.px(66), gutter), spacing2=th.px(3), spacing3=th.px(3), width=1, height=1,
                            selectbackground=th.accent, selectforeground=th.on_accent)
        Scrollbar(area, th, self.chat).pack(side="right", fill="y")
        self.chat.pack(side="left", fill="both", expand=True)
        self.area = area
        tag = self.chat.tag_configure
        tag("stamp", foreground=th.muted, font=th.font("sign", 13), lmargin1=0, lmargin2=gutter, spacing1=th.px(14))
        tag("you", foreground=th.accent, font=th.font("sign", 13))
        tag("bot", foreground=th.text, font=th.font("sign", 13))
        tag("body", lmargin1=gutter, lmargin2=gutter)
        for name, look in (("strong", dict(font=th.font("body", 15, "bold"))),
                           ("inline", dict(font=th.font("mono", 14), background=th.field)),
                           ("code", dict(font=th.font("mono", 13), background=th.field, wrap="none")),
                           ("dim", dict(foreground=th.muted, font=th.font("body", 13))),
                           ("err", dict(foreground=th.fault)),
                           ("alarm", dict(foreground=th.warn, font=th.font("body", 16, "bold")))):
            tag(name, lmargin1=gutter, lmargin2=gutter, **look)
        self.chat.bind("<Control-c>", lambda e: None)
        self.entry.focus_set()

    def _fit(self, _event=None):
        """Show the side columns only when there is room for them."""
        w = self.root.winfo_width() / self.th.scale
        want = (w >= TOOLS_FROM, w >= STATUS_FROM) if w > 1 else (True, True)
        if want == self._shown:
            return
        self._shown = want
        for part in (self.tools, self.side, self.middle):
            part.pack_forget()
        if want[0]:
            self.tools.pack(side="left", fill="y")
        if want[1]:
            self.side.pack(side="right", fill="y")
        self.middle.pack(side="left", fill="both", expand=True)

    def _change_shift(self):
        """Swap night and day colours. The window is built again and the conversation written back into it."""
        if self.busy:
            return
        draft = self.entry.get("1.0", "end-1c")
        self.th.use("day" if self.th.shift == "night" else "night")
        self.cfg["shift"] = self.th.shift
        self._save_settings()
        self._build_ui()
        self._redraw()
        self.entry.insert("1.0", draft)

    # ================= the box you type in =================
    def _typed(self, _event=None):
        if self.entry.edit_modified():
            self.entry.edit_modified(False)
            self._show_hint()
            self.root.after_idle(self._grow)

    def _grow(self):
        lines = self.entry.count("1.0", "end", "displaylines")
        lines = (lines[0] if isinstance(lines, tuple) else lines) or 1
        self.entry.configure(height=max(1, min(6, lines)))

    def _show_hint(self):
        if self.entry.get("1.0", "end-1c"):
            self.hint.place_forget()
        else:
            self.hint.place(in_=self.entry, x=self.th.px(2), y=0)

    def _enter(self, event):
        if event.state & 1:  # Shift+Enter: a new line
            return None
        self._submit()
        return "break"

    def _tab(self, _event):
        self.send_btn.focus_set()
        return "break"

    def _slash(self, _event):
        if not self.entry.get("1.0", "end-1c"):
            self._open_palette()
            return "break"
        return None

    def _last_question(self, _event):
        """Up arrow in the empty box brings back your last question."""
        asked = [m["text"] for m in self.messages if m["who"] == "you"]
        if self.entry.get("1.0", "end-1c") or not asked:
            return None
        self.entry.insert("1.0", asked[-1])
        return "break"

    def _open_palette(self):
        if self.palette is None:
            self.palette = Palette(self.root, self.th, self._actions(), self._submit, self._palette_closed)
        return "break"

    def _palette_closed(self):
        self.palette = None
        if self.entry.winfo_exists():
            self.entry.focus_set()

    def _put(self, text):
        """Start a sentence in the box for you to finish."""
        self.entry.delete("1.0", "end")
        self.entry.insert("1.0", text)
        self.entry.focus_set()

    # ================= the conversation =================
    def _add(self, who, text, tag=None, foot=""):
        """who: "you", "bot", or "" for a small note without a name."""
        m = {"who": who, "text": text, "tag": tag, "foot": foot, "time": _clock()}
        if self.answering:  # never write into the middle of an answer
            self.held.append(m)
        else:
            self.messages.append(m)
            self._draw_message(m)

    def _draw_message(self, m):
        if self.welcome:
            self.welcome.destroy()
            self.welcome = None
        c = self.chat
        follow = c.yview()[1] > 0.995 or m["who"] == "you"
        c.configure(state="normal")
        if m["who"]:
            name = "You" if m["who"] == "you" else self.name
            c.insert("end", m["time"] + "\t", "stamp", name + "\t", ("stamp", m["who"]))
        if m["tag"]:
            c.insert("end", m["text"], m["tag"])
        elif m["who"] == "bot":
            for text, tag in richtext.pieces(m["text"].strip()):
                c.insert("end", text, tag)
        else:
            c.insert("end", m["text"], "body")
        if m["foot"]:
            c.insert("end", "\n" + m["foot"], "dim")
        c.insert("end", "\n")
        c.configure(state="disabled")
        if follow:
            c.see("end")

    def _redraw(self):
        if not self.messages:
            self._show_welcome()
        for m in self.messages:
            self._draw_message(m)

    def _begin_answer(self):
        """Write "09:17 VEXOR" and count the seconds until the first words arrive."""
        self._draw_message({"who": "bot", "time": _clock(), "text": "", "tag": "body",
                            "foot": ""})
        self.chat.configure(state="normal")
        self.chat.delete("end-2c")  # the answer goes on the same line as the name
        self.chat.mark_set("answer", "end-1c")
        self.chat.mark_gravity("answer", "left")
        self.chat.configure(state="disabled")
        self.answering = True
        self.waiting_since = time.monotonic()
        self.send_btn.configure(text="Stop")
        self.send_btn.set_kind("alert")
        self.work_line.run(True)
        self._count_wait()

    def _count_wait(self):
        if self.waiting_since is None:
            return
        self._replace_answer([(f"thinking, {time.monotonic() - self.waiting_since:.0f} s", "dim")])
        self.root.after(1000, self._count_wait)

    def _replace_answer(self, bits):
        c = self.chat
        follow = c.yview()[1] > 0.995
        c.configure(state="normal")
        c.delete("answer", "end-1c")
        for text, tag in bits:
            c.insert("end-1c", text, tag)
        c.configure(state="disabled")
        if follow:
            c.see("end")

    def _answer_piece(self, piece):
        if self.waiting_since is not None:
            self.waiting_since = None
            self._replace_answer([])
        follow = self.chat.yview()[1] > 0.995
        self.chat.configure(state="normal")
        self.chat.insert("end-1c", piece, "body")
        self.chat.configure(state="disabled")
        if follow:
            self.chat.see("end")

    def _end_answer(self, text, foot="", tag=None):
        """The answer is complete: write it again with its formatting, and remember it for a colour change."""
        self.waiting_since = None
        text = text.strip()
        self._replace_answer(([(text, tag)] if tag else richtext.pieces(text)) +
                             ([("\n" + foot, "dim")] if foot else []) + [("\n", "body")])
        self.messages.append({"who": "bot", "text": text, "tag": tag, "foot": foot,
                              "time": _clock()})
        self.work_line.run(False)
        self.send_btn.configure(text="Send")
        self.send_btn.set_kind("main")
        self.answering = False
        for m in self.held:
            self.messages.append(m)
            self._draw_message(m)
        self.held = []

    # ================= start page =================
    def _show_welcome(self):
        th = self.th
        f = self.welcome = tk.Frame(self.area, bg=th.bg)
        f.place(x=0, y=0, relwidth=1, relheight=1)
        inner = tk.Frame(f, bg=th.bg)
        inner.place(relx=0.04, rely=0.46, anchor="w", relwidth=0.92)
        hour = datetime.datetime.now().hour
        part = "morning" if 5 <= hour < 12 else "afternoon" if 12 <= hour < 18 else "evening"
        who = self.cfg["your_name"]
        tk.Label(inner, text=f"Good {part}{', ' + who if who else ''}.", bg=th.bg, fg=th.text, anchor="w",
                 font=th.font("sign", 32)).pack(fill="x")
        tk.Label(inner, text=self._brief_line(), bg=th.bg, fg=th.muted, anchor="w", justify="left",
                 font=th.font("body", 15)).pack(fill="x", pady=(th.px(4), th.px(22)))
        for text, why, action in (
                ("Explain a PLC scan cycle in simple words", "asks my AI brain",
                 lambda: self._submit("Explain a PLC scan cycle in simple words")),
                ("6 bar in psi", "instant, no AI needed", lambda: self._submit("6 bar in psi")),
                ("Remind me in 20 minutes to …", "finish the sentence", lambda: self._put("remind me in 20 minutes to ")),
                ("Ask my docs", "answers from your own files, with the page", lambda: self._set_docs_mode(True))):
            row = tk.Frame(inner, bg=th.bg)
            row.pack(fill="x", pady=th.px(3))
            Button(row, th, text, action, "box", size=14, padx=14, pady=8).pack(side="left")
            tk.Label(row, text=why, bg=th.bg, fg=th.muted, font=th.font("body", 13)).pack(side="left", padx=th.px(12))

    # ================= status =================
    def _set_status(self, text):
        self.status_text = text
        self.status.configure(text=text)

    def _set_brain(self, state, detail="", level=None):
        self.brain_state = (state, detail, level)
        self._show_brain()

    def _show_brain(self):
        self.p_brain.show(*self.brain_state)

    def _show_numbers(self):
        """First words, next reminder, notes and files. Called once a second, so it only looks things up."""
        if self.waits:
            last = self.waits[-1]
            speed = f"written at {self.last_speed:.0f} tokens a second" if self.last_speed else ""
            self.p_first.show(f"{last:.1f} s", speed, "warn" if last > SLOW else None)
        else:
            self.p_first.show("–", "no answers yet")
        if self.trend.values != self.waits[-Trend.BARS:]:
            self.trend.show(self.waits)
        if self.reminders.items:
            it, now = self.reminders.items[0], self.reminders.now()
            secs = max(0, (it["due"] - now).total_seconds())
            left = reminders.describe_wait(secs if secs < 60 else secs // 60 * 60)
            self.p_next.show(reminders.clock_text(it["due"], now), f"{it['message'] or it['kind']}, in {left}")
        else:
            self.p_next.show("None")
        notes, files = len(self.memory.notes), self.n_files
        self.p_know.show(f"{notes} note{'s' * (notes != 1)}, {files} file{'s' * (files != 1)}")

    def _show_speak(self):
        on = self.cfg["speak_replies"]
        self.speak_btn.configure(text="Reads aloud: on" if on else "Reads aloud: off")

    def _show_mode(self):
        self.chat_btn.set_kind("quiet" if self.docs_mode else "on")
        self.docs_btn.set_kind("on" if self.docs_mode else "quiet")
