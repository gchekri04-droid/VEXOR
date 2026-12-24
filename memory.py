"""VEXOR's memory: short notes you ask it to keep, saved on your PC in memory.json.

    "remember that my standup is at 9:30"     -> saves a note
    "what do you remember"                    -> lists the notes, numbered
    "forget 2" / "forget the standup"         -> removes one note
    "forget everything"                       -> asks to confirm, then clears all notes

The notes that matter for a question are added to what the AI brain sees, so answers can use them.
Nothing is uploaded. Passwords, card numbers and similar secrets are refused: they don't belong here.
"""
import datetime
import json
import os
import re

from docs import keyword_scores

MAX_NOTES = 500
ALL_IF_AT_MOST = 15  # with this many notes or fewer, the brain sees them all
TOP_K = 8

SECRET = re.compile(r"(password|passcode|\bpin\b|\bcvv\b|secret key|api key|token|\botp\b|"
                    r"\b\d(?:[ -]?\d){11,}\b)", re.I)  # 12+ digits in a row: card / account numbers

REMEMBER = re.compile(r"^(?:please\s+)?(?:remember|note|keep in mind)(?:\s+that)?[:,]?\s+(.+)$", re.I)
LIST = {"what do you remember", "what do you know about me", "memories", "my memories", "show memories",
        "list memories", "memory"}
FORGET = re.compile(r"^forget(?:\s+about)?\s+(.+)$", re.I)
FORGET_ALL = {"forget everything", "forget all", "clear memory", "clear memories", "wipe memory"}
CONFIRM_ALL = "yes, forget everything"


class Memory:
    def __init__(self, path):
        self.path = path
        self.notes = []
        self._confirming = False
        try:
            with open(path, encoding="utf-8") as f:
                self.notes = json.load(f)["notes"]
        except (OSError, ValueError, KeyError):
            pass

    def _save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"notes": self.notes}, f, indent=1)
        os.replace(tmp, self.path)  # never leaves a half-written file

    # ---------- changes ----------
    def add(self, text):
        text = text.strip().rstrip(".")
        if not text:
            return "What should I remember?"
        if SECRET.search(text):
            return ("I won't store that: it looks like a password, code or account number. "
                    "Keep secrets in a password manager, not in me.")
        if any(n["text"].lower() == text.lower() for n in self.notes):
            return "I already remember that."
        if len(self.notes) >= MAX_NOTES:
            return f"My memory is full ({MAX_NOTES} notes). Say 'what do you remember' and forget a few first."
        self.notes.append({"text": text, "saved": datetime.date.today().isoformat()})
        self._save()
        return f"Got it. I'll remember: {text}."

    def forget(self, what):
        what = what.strip().rstrip(".")
        if what.isdigit():
            i = int(what) - 1
            if 0 <= i < len(self.notes):
                gone = self.notes.pop(i)
                self._save()
                return f"Forgotten: {gone['text']}."
            return f"I don't have a note number {what}. Say 'what do you remember' to see the numbers."
        scores = keyword_scores(what, self.notes)
        if not scores or max(scores) <= 0:
            return f"I couldn't find a note about '{what}'."
        best = max(range(len(scores)), key=scores.__getitem__)
        gone = self.notes.pop(best)
        self._save()
        return f"Forgotten: {gone['text']}."

    def clear(self):
        n = len(self.notes)
        self.notes = []
        self._save()
        return f"Done. I've forgotten all {n} note(s)."

    # ---------- reading ----------
    def listing(self):
        if not self.notes:
            return "I don't have any notes yet. Say 'remember that …' to give me one."
        lines = [f"{i}. {n['text']}" for i, n in enumerate(self.notes, 1)]
        return "Here's what I remember:\n" + "\n".join(lines) + "\nSay 'forget <number>' to remove one."

    def relevant(self, question, k=TOP_K):
        """Notes worth showing the brain for this question."""
        if len(self.notes) <= ALL_IF_AT_MOST:
            return [n["text"] for n in self.notes]
        scores = keyword_scores(question, self.notes)
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        return [self.notes[i]["text"] for i in ranked[:k] if scores[i] > 0]

    def always_block(self):
        """The notes when there are only a few: they never change between questions, so they sit in the
        instructions, which the brain only has to read once."""
        return self._block([n["text"] for n in self.notes]) if len(self.notes) <= ALL_IF_AT_MOST else ""

    def question_block(self, question):
        """With many notes, the ones that matter for this question. They go next to the question, not in the
        instructions: changing the instructions makes the brain read the whole chat again."""
        return self._block(self.relevant(question)) if len(self.notes) > ALL_IF_AT_MOST else ""

    @staticmethod
    def _block(notes):
        if not notes:
            return ""
        return ("\n\nThings the user asked you to remember (use them when relevant, don't recite them "
                "unprompted):\n" + "\n".join(f"- {n}" for n in notes))

    # ---------- commands ----------
    def handle(self, text):
        """Return a reply if `text` is a memory command, else None."""
        t = text.strip()
        low = t.lower().strip(" .!?")
        if self._confirming:
            self._confirming = False
            if low == CONFIRM_ALL.rstrip("."):
                return self.clear()
            if low in ("no", "cancel", "stop"):
                return "OK, I kept everything."
        if low in LIST:
            return self.listing()
        if low in FORGET_ALL:
            if not self.notes:
                return "There's nothing to forget."
            self._confirming = True
            return f"That deletes all {len(self.notes)} note(s). Type '{CONFIRM_ALL}' to confirm."
        m = REMEMBER.match(t)
        if m:
            return self.add(m.group(1))
        m = FORGET.match(t)
        if m and self.notes:
            return self.forget(m.group(1))
        return None
