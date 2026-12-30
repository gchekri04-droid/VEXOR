"""What VEXOR's page shows: the conversation and the numbers around the planet.

The page itself is in the folder "page". This part keeps everything it needs, so a page that is closed and opened
again looks the same as before.
"""
import datetime

import reminders
import richtext

SLOW = 3.0  # seconds to the first words; slower answers show in amber
KEEP = 300  # messages kept on screen
LIVE_EVERY = 40  # milliseconds between updates while an answer is being written


def _clock():
    return datetime.datetime.now().strftime("%I:%M %p").lstrip("0")


def bits_of(m):
    """A message as pieces of [text, look]."""
    if m["tag"] or m["who"] != "bot":
        return [[m["text"], m["tag"] or "body"]]
    return [list(p) for p in richtext.pieces(m["text"].strip())]


class ScreenMixin:
    def _screen_setup(self):
        self.messages = []  # the conversation on screen
        self.waits = []  # seconds to the first words of each answer
        self.last_speed = None
        self.answering = False
        self.held = []  # messages that arrived while an answer was being written
        self.live, self.live_due = "", False
        self.status_text = ""
        self.listening = False
        self.brain_state = ("Starting", "", None)
        self.shown = {}
        self.choices = None  # what happens with the answer to a question asked in the tool list

    # ================= to the page =================
    def _first_page(self):
        """Everything a freshly opened page needs."""
        self.shown = self._state()
        return {"t": "all", "messages": [self._drawn(m) for m in self.messages], "answering": self.answering,
                "live": self._live_bits(), "state": self.shown, "tools": [a[:2] for a in self._actions()]}

    def _state(self):
        now = datetime.datetime.now()
        part = "morning" if 5 <= now.hour < 12 else "afternoon" if 12 <= now.hour < 18 else "evening"
        who = self.cfg["your_name"]
        waiting = self.reminders.items
        s = {"name": self.name, "ask_name": not who, "hello": f"Good {part}{', ' + who if who else ''}.",
             "brief": self._brief_line(), "brain": list(self.brain_state), "busy": self.busy,
             "listening": self.listening, "docs": self.docs_mode, "speak": self.cfg["speak_replies"],
             "still": self.cfg["still"], "status": self.status_text, "notes": len(self.memory.notes),
             "files": self.n_files, "moons": len(waiting), "first": None, "speed": None, "next": None}
        if self.waits:
            s["first"] = [f"{self.waits[-1]:.1f} s", self.waits[-1] > SLOW]
        if self.last_speed:
            s["speed"] = f"{self.last_speed:.0f} tokens/s"
        if waiting:
            it, t = waiting[0], self.reminders.now()
            secs = max(0, (it["due"] - t).total_seconds())
            left = reminders.describe_wait(secs if secs < 60 else secs // 60 * 60)
            s["next"] = [reminders.clock_text(it["due"], t), it["message"] or it["kind"], f"in {left}"]
        return s

    def _show_numbers(self):
        """Tell the page what changed. Called once a second and after everything that changes something."""
        new = self._state()
        changed = {k: v for k, v in new.items() if self.shown.get(k) != v}
        if changed:
            self.shown = new
            self.window.send(t="state", state=changed)

    def _set_status(self, text):
        self.status_text = text
        self._show_numbers()

    def _set_brain(self, state, detail="", level=None):
        self.brain_state = (state, detail, level)
        self._show_numbers()

    def _put(self, text):
        """Start a sentence in the box for you to finish."""
        self.window.send(t="put", text=text)

    def _choose(self, title, options, then):
        """Ask a question in the tool list. `options` is a list of (name, hint); `then` gets the name or typed text."""
        self.choices = then
        self.window.send(t="choose", title=title, options=options)

    # ================= from the page =================
    def _from_page(self, m):
        do, text = m.get("do"), str(m.get("text") or "")
        if do == "show":  # VEXOR was started a second time
            self.window.open()
        elif do == "ask":
            self._submit(text)
        elif do == "tool":
            for name, _, action in self._actions():
                if name == text:
                    action()
                    break
        elif do == "stop":
            self._stop()
        elif do == "chose" and self.choices:
            then, self.choices = self.choices, None
            if text.strip():
                then(text.strip())
        elif do == "name":
            self._set_name(text)
        self._show_numbers()

    # ================= the conversation =================
    def _drawn(self, m):
        return {"who": m["who"], "bits": bits_of(m), "tag": m["tag"], "foot": m["foot"], "time": m["time"]}

    def _message(self, who, text, tag=None, foot=""):
        return {"who": who, "text": text, "tag": tag, "foot": foot, "time": _clock()}

    def _add(self, who, text, tag=None, foot=""):
        """who: "you", "bot", or "" for a small note without a name."""
        m = self._message(who, text, tag, foot)
        if self.answering:  # never write into the middle of an answer
            self.held.append(m)
        else:
            self._append(m)

    def _append(self, m):
        self.messages.append(m)
        del self.messages[:-KEEP]
        self.window.send(t="add", message=self._drawn(m))

    def _begin_answer(self):
        self.answering, self.live = True, ""
        self.window.send(t="begin")

    def _live_bits(self):
        return [list(p) for p in richtext.pieces(self.live)]

    def _answer_piece(self, piece):
        self.live += piece
        if not self.live_due:
            self.live_due = True
            self.loop.after(0 if self.live == piece else LIVE_EVERY, self._show_live)

    def _show_live(self):
        self.live_due = False
        if self.answering:
            self.window.send(t="live", bits=self._live_bits())

    def _end_answer(self, text, foot="", tag=None):
        """The answer is complete."""
        self.answering, self.live = False, ""
        m = self._message("bot", text.strip(), tag, foot)
        self.messages.append(m)
        del self.messages[:-KEEP]
        self.window.send(t="end", message=self._drawn(m))
        held, self.held = self.held, []
        for m in held:
            self._append(m)

    def _clear_page(self):
        self.messages = []
        self.window.send(t="clear")
