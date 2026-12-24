"""The pieces VEXOR's window is made of. Plain Tkinter, nothing extra to install.

Nothing here moves unless VEXOR is working: an animation that never stops takes processor time from the AI brain.
"""
import tkinter as tk

from theme import blend


class Button(tk.Label):
    """A flat button that also works with Tab and Enter or Space."""

    def __init__(self, parent, th, text, command, kind="quiet", size=13, padx=12, pady=7, anchor="center"):
        self.th, self.command = th, command
        super().__init__(parent, text=text, font=th.font("body", size, "bold" if kind == "main" else "normal"),
                         padx=th.px(padx), pady=th.px(pady), cursor="hand2", takefocus=1, anchor=anchor, bd=0,
                         highlightthickness=th.px(1))
        self.parent_bg = parent["bg"]
        self.set_kind(kind)
        self.bind("<Enter>", lambda e: self.configure(bg=self.over))
        self.bind("<Leave>", lambda e: self.configure(bg=self.base))
        self.bind("<ButtonRelease-1>", self._press)
        self.bind("<Return>", self._press)
        self.bind("<space>", self._press)

    def set_kind(self, kind):
        """quiet: text only. box: outlined. main: the one thing to press. on: switched on. alert: stop or listening."""
        th = self.th
        self.base, fg, edge = {
            "quiet": (self.parent_bg, th.text, self.parent_bg),
            "box": (th.field, th.text, th.line),
            "main": (th.accent, th.on_accent, th.accent),
            "on": (blend(self.parent_bg, th.accent, 0.16), th.text, th.accent),
            "alert": (blend(self.parent_bg, th.fault, 0.18), th.text, th.fault)}[kind]
        self.over = blend(self.base, th.text, 0.10)
        self.configure(bg=self.base, fg=fg, highlightbackground=edge, highlightcolor=th.text)

    def _press(self, _event):
        self.command()
        return "break"


class Scrollbar(tk.Canvas):
    """Slim scrollbar in the window's own colours, hidden when everything fits."""

    def __init__(self, parent, th, target):
        super().__init__(parent, width=th.px(10), bg=parent["bg"], highlightthickness=0, bd=0)
        self.th, self.target, self.range, self.grab = th, target, (0.0, 1.0), 0
        target.configure(yscrollcommand=self.set)
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Button-1>", self._down)
        self.bind("<B1-Motion>", self._drag)

    def set(self, a, b):
        self.range = (float(a), float(b))
        self._draw()

    def _draw(self):
        self.delete("all")
        a, b = self.range
        if b - a < 1:
            h, w = self.winfo_height(), self.winfo_width()
            top = min(a * h, h - self.th.px(24))
            self.create_rectangle(w * 0.3, top, w * 0.8, max(b * h, top + self.th.px(24)), fill=self.th.line, outline="")

    def _down(self, e):
        a, b = self.range
        at = e.y / max(1, self.winfo_height())
        self.grab = at - a if a <= at <= b else (b - a) / 2
        self._drag(e)

    def _drag(self, e):
        self.target.yview_moveto(e.y / max(1, self.winfo_height()) - self.grab)


class WorkLine(tk.Canvas):
    """The thin line above the box you type in. A block runs along it only while VEXOR is working."""

    def __init__(self, parent, th):
        super().__init__(parent, height=th.px(3), bg=th.bg, highlightthickness=0, bd=0)
        self.th, self.job, self.x = th, None, 0.0
        self.bind("<Configure>", lambda e: self._rest())

    def _rest(self):
        if not self.job:
            self.delete("all")
            self.create_rectangle(0, self.th.px(1), self.winfo_width(), self.th.px(2), fill=self.th.line, outline="")

    def run(self, on):
        if on and not self.job:
            self.x = 0.0
            self._step()
        elif not on and self.job:
            self.after_cancel(self.job)
            self.job = None
            self._rest()

    def _step(self):
        w = self.winfo_width()
        self.delete("all")
        self.create_rectangle(0, self.th.px(1), w, self.th.px(2), fill=self.th.line, outline="")
        left = (self.x % 1.2 - 0.2) * w
        self.create_rectangle(left, 0, left + 0.2 * w, self.th.px(3), fill=self.th.accent, outline="")
        self.x += 0.02
        self.job = self.after(60, self._step)


class Faceplate(tk.Frame):
    """One box in the status column: a label, a value and a line of detail. Can be pressed if `command` is given."""

    def __init__(self, parent, th, title, command=None):
        super().__init__(parent, bg=th.panel, highlightthickness=th.px(1), highlightbackground=th.line)
        self.th = th
        self.strip = tk.Frame(self, bg=th.panel, width=th.px(4))  # lit only when something needs you
        self.strip.pack(side="left", fill="y")
        self.inside = tk.Frame(self, bg=th.panel)
        self.inside.pack(side="left", fill="both", expand=True, padx=(th.px(8), th.px(12)), pady=th.px(10))
        tk.Label(self.inside, text=title, bg=th.panel, fg=th.muted, font=th.font("sign", 12), anchor="w",
                 bd=0, padx=0, pady=0).pack(fill="x")
        self.value = tk.Label(self.inside, bg=th.panel, fg=th.text, font=th.font("sign", 20), anchor="w", bd=0, padx=0)
        self.value.pack(fill="x")
        self.detail = tk.Label(self.inside, bg=th.panel, fg=th.muted, font=th.font("body", 12), anchor="w",
                               justify="left", bd=0, padx=0, pady=0, wraplength=th.px(190))
        if command:
            for w in (self, self.inside, self.value, self.detail, *self.inside.winfo_children()):
                w.configure(cursor="hand2")
                w.bind("<ButtonRelease-1>", lambda e: command())

    def show(self, value, detail="", level=None):
        """level: None (normal), "warn" or "fault"."""
        self.value.configure(text=value)
        self.detail.configure(text=detail)
        if detail:
            self.detail.pack(fill="x", after=self.value)
        else:
            self.detail.pack_forget()
        colour = getattr(self.th, level) if level else None
        self.strip.configure(bg=colour or self.th.panel)
        self.configure(highlightbackground=colour or self.th.line)


class Trend(tk.Canvas):
    """The last answers as bars. The dashed line is the target; bars above it are amber."""

    BARS = 14

    def __init__(self, parent, th, target):
        super().__init__(parent, height=th.px(40), bg=th.panel, highlightthickness=0, bd=0)
        self.th, self.target, self.values = th, target, []
        self.bind("<Configure>", lambda e: self._draw())

    def show(self, values):
        self.values = values[-self.BARS:]
        self._draw()

    def _draw(self):
        self.delete("all")
        w, h, th = self.winfo_width(), self.winfo_height(), self.th
        top = max([self.target * 1.6, *self.values])
        step = w / self.BARS
        for i, v in enumerate(self.values):
            y = h - max(th.px(2), v / top * (h - 2))
            self.create_rectangle(i * step, y, (i + 1) * step - th.px(3), h, outline="",
                                  fill=th.warn if v > self.target else th.muted)
        y = h - self.target / top * (h - 2)
        self.create_line(0, y, w, y, fill=th.text, dash=(2, 3))


class Palette(tk.Frame):
    """Ctrl+K: type a few letters, press Enter. `actions` is a list of (name, hint, function)."""

    ROWS = 9

    def __init__(self, root, th, actions, ask, on_close):
        super().__init__(root, bg=th.panel, highlightthickness=th.px(1), highlightbackground=th.muted,
                         highlightcolor=th.muted)
        self.th, self.actions, self.ask, self.on_close = th, actions, ask, on_close
        self.found, self.at = [], 0
        self.entry = tk.Entry(self, bg=th.panel, fg=th.text, insertbackground=th.accent, relief="flat", bd=0,
                              highlightthickness=0, font=th.font("body", 17))
        self.entry.pack(fill="x", padx=th.px(18), pady=th.px(14))
        tk.Frame(self, bg=th.line, height=th.px(1)).pack(fill="x")
        self.rows = tk.Frame(self, bg=th.panel)
        self.rows.pack(fill="both", expand=True, pady=th.px(6))
        for keys, fn in (("<KeyRelease>", self._typed), ("<Return>", lambda e: self._run()),
                         ("<Escape>", lambda e: self.close()), ("<Down>", lambda e: self._move(1)),
                         ("<Up>", lambda e: self._move(-1)), ("<FocusOut>", lambda e: self.after(150, self.close))):
            self.entry.bind(keys, fn)
        self.last = None
        self._typed()
        self.place(relx=0.5, y=th.px(70), anchor="n", width=th.px(560))
        self.lift()
        self.entry.focus_set()

    @staticmethod
    def match(query, actions):
        """Actions whose name or hint has every word that was typed, names that start with it first."""
        words = query.lower().split()
        hits = [a for a in actions if all(w in f"{a[0]} {a[1]}".lower() for w in words)]
        return sorted(hits, key=lambda a: not a[0].lower().startswith(query.lower().strip()))

    def _typed(self, _e=None):
        q = self.entry.get()
        if q != self.last:
            self.last, self.at = q, 0
            self.found = self.match(q, self.actions)[:self.ROWS]
            if q.strip() and not self.found:
                self.found = [(f"Ask VEXOR: {q.strip()}", "", lambda: self.ask(q.strip()))]
            self._draw()

    def _move(self, by):
        self.at = (self.at + by) % max(1, len(self.found))
        self._draw()
        return "break"

    def _draw(self):
        th = self.th
        for w in self.rows.winfo_children():
            w.destroy()
        for i, (name, hint, _) in enumerate(self.found):
            bg = blend(th.panel, th.accent, 0.18) if i == self.at else th.panel
            row = tk.Frame(self.rows, bg=bg, cursor="hand2")
            row.pack(fill="x")
            tk.Label(row, text=name, bg=bg, fg=th.text, font=th.font("body", 14), anchor="w").pack(
                side="left", padx=(th.px(18), th.px(10)), pady=th.px(6))
            tk.Label(row, text=hint, bg=bg, fg=th.muted, font=th.font("body", 12), anchor="e").pack(
                side="right", padx=th.px(18))
            for w in (row, *row.winfo_children()):
                w.bind("<ButtonPress-1>", lambda e, n=i: self._run(n))

    def _run(self, n=None):
        n = self.at if n is None else n
        if n < len(self.found):
            action = self.found[n][2]
            self.close()
            action()
        return "break"

    def close(self):
        if self.winfo_exists():
            self.destroy()
            self.on_close()
