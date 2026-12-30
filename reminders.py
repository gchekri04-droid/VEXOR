"""VEXOR's reminders and timers, saved on your PC in reminders.json.

    "set a timer for 10 minutes"              -> rings in 10 minutes
    "timer 1 hour 30 minutes tea"             -> a timer with a label
    "remind me in 20 minutes to stretch"      -> a reminder after a delay
    "remind me at 3:30 pm to call the vendor" -> a reminder at a clock time (today, or tomorrow if passed)
    "remind me tomorrow at 9 to check backups"
    "reminders" / "timers"                    -> lists what is waiting, numbered
    "cancel reminder 2" / "cancel timer"      -> removes one (the only one, or by number)
    "cancel all reminders"                    -> removes them all

The app calls due() about once a second and announces anything whose time has come.
Reminders survive a restart; ones that came due while VEXOR was closed are announced as missed.
"""
import datetime
import json
import os
import re

MAX_ITEMS = 100
MAX_AHEAD = datetime.timedelta(days=30)

WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
         "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20,
         "twenty five": 25, "thirty": 30, "forty": 40, "forty five": 45, "fifty": 50, "sixty": 60, "ninety": 90}
_WORDNUM = "|".join(sorted((re.escape(w) for w in WORDS), key=len, reverse=True))
_NUM = r"(?:(\d+(?:\.\d+)?)\s*-?\s*|\b(" + _WORDNUM + r")\s*-\s*|\b(" + _WORDNUM + r")\s+)"  # "5m", "five-minute", "a day"
_UNIT = r"(days?|d|hours?|hrs?|h|minutes?|mins?|m|seconds?|secs?|s)"
_PART = re.compile(_NUM + _UNIT + r"\b", re.I)
UNIT_SECONDS = {"d": 86400, "h": 3600, "m": 60, "s": 1}

LIST = {"reminders", "timers", "my reminders", "my timers", "list reminders", "list timers", "show reminders",
        "show timers", "what reminders do i have", "what are my reminders", "any reminders", "reminders and timers"}
CANCEL_ALL = re.compile(r"^(?:cancel|clear|delete|remove|stop)\s+(?:all|every)\s+(?:my\s+)?(?:reminders?|timers?)"
                        r"(?:\s+and\s+(?:reminders?|timers?))?$", re.I)
CANCEL = re.compile(r"^(?:cancel|delete|remove|stop)\s+(?:the\s+|my\s+)?(reminder|timer)s?(?:\s+(?:number\s+)?#?(\d+))?$",
                    re.I)
TIMER = re.compile(r"^(?:please\s+)?(?:set\s+(?:a|an|the)?\s*|start\s+(?:a|an|the)?\s*)?(?:timer\b\s*(?:for\s+)?(.+)|"
                   r"(.+?)\s+timer\b\s*(.*))$", re.I)
REMIND = re.compile(r"^(?:please\s+)?(?:remind\s+me|set\s+(?:a\s+)?reminder|reminder)\b\s*(.*)$", re.I)


def _num(s):
    s = s.lower().strip()
    return float(s) if re.match(r"\d", s) else WORDS[re.sub(r"\s+", " ", s)]


def parse_duration(text):
    """'1 hour 30 minutes', 'half an hour', '90 sec', '5m' -> seconds, or None if it isn't only a duration."""
    t = text.lower().strip(" .!?,")
    t = re.sub(r"\bhalf\s+an?\s+hour\b", "30 minutes", t)
    t = re.sub(r"\ban?\s+hour\s+and\s+a\s+half\b", "90 minutes", t)
    t = re.sub(r"\ba\s+quarter\s+of\s+an\s+hour\b", "15 minutes", t)
    total, pos = 0.0, 0
    for m in _PART.finditer(t):
        if t[pos:m.start()].strip(" ,") not in ("", "and"):
            return None
        total += _num(m.group(1) or m.group(2) or m.group(3)) * UNIT_SECONDS[m.group(4).lower()[0]]
        pos = m.end()
    if pos == 0 or t[pos:].strip(" ,"):
        return None
    return int(round(total)) or None


def split_duration(text):
    """Find a duration at the start or end of text -> (seconds, rest) or (None, text)."""
    t = text.strip(" .!?,")
    words = t.split()
    for n in range(len(words), 0, -1):  # longest duration first
        secs = parse_duration(" ".join(words[:n]))
        if secs:
            return secs, " ".join(words[n:])
        secs = parse_duration(" ".join(words[-n:]))
        if secs:
            return secs, " ".join(words[:-n])
    return None, t


CLOCK = re.compile(r"\b(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)?(?=\s|$|[.,!?])", re.I)
NAMED = {"noon": (12, 0), "midday": (12, 0), "midnight": (0, 0)}


def parse_clock(text, now):
    """Find 'at 3pm', 'at 15:30', 'tomorrow at 9', 'at noon' -> (datetime, rest) or (None, text)."""
    t = text.strip(" .!?,")
    tomorrow = bool(re.search(r"\btomorrow\b", t, re.I))
    t2 = re.sub(r"\s*\btomorrow\b\s*", " ", t, flags=re.I).strip()
    m = re.search(r"\b(?:at\s+)?(noon|midday|midnight)\b", t2, re.I)
    if m:
        hour, minute = NAMED[m.group(1).lower()]
        ambiguous = False
    else:
        m = None
        for cand in CLOCK.finditer(t2):
            has_at = cand.group(0).lower().startswith("at")
            if cand.group(2) or cand.group(3) or has_at:  # a bare number is not a time
                m = cand
                break
        if not m:
            return None, text
        hour, minute = int(m.group(1)), int(m.group(2) or 0)
        ampm = (m.group(3) or "").lower().replace(".", "")
        ambiguous = not ampm and 1 <= hour <= 11  # "at 5" could be 5 am or 5 pm
        if hour > 23 or minute > 59 or (ampm and not 1 <= hour <= 12):
            return None, text
        if ampm == "pm" and hour != 12:
            hour += 12
        elif ampm == "am" and hour == 12:
            hour = 0
    rest = (t2[:m.start()] + " " + t2[m.end():]).strip()
    when = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if tomorrow:
        when += datetime.timedelta(days=1)
    elif when <= now:
        if ambiguous and when + datetime.timedelta(hours=12) > now:
            when += datetime.timedelta(hours=12)  # "at 5" said at 2 pm -> 5 pm today, not 5 am tomorrow
        else:
            when += datetime.timedelta(days=1)  # 3pm already passed today -> tomorrow 3pm
    return when, re.sub(r"\s+", " ", rest)


def _clean_message(s):
    """'to stretch' -> 'stretch'; 'that the oven is on' -> 'that the oven is on' (kept, it reads naturally)."""
    s = re.sub(r"^(?:in|after|for)\s+", "", s.strip(" .!?,"), flags=re.I)
    s = re.sub(r"\s+(?:in|after|at)$", "", s, flags=re.I)
    return re.sub(r"^to\s+", "", s, flags=re.I).strip(" .!?,")


def _what(message):
    """How the message reads after 'I'll remind you ...'."""
    return message if re.match(r"(?:that|about)\b", message, re.I) else "to " + message


def describe_wait(seconds):
    seconds = int(round(seconds))
    d, seconds = divmod(seconds, 86400)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    parts = [f"{d} day{'s' if d != 1 else ''}"] if d else []
    if h:
        parts.append(f"{h} hour{'s' if h != 1 else ''}")
    if m:
        parts.append(f"{m} minute{'s' if m != 1 else ''}")
    if s and not h and not d:
        parts.append(f"{s} second{'s' if s != 1 else ''}")
    return " ".join(parts) or "now"


def clock_text(when, now):
    t = when.strftime("%I:%M %p").lstrip("0")
    if when.date() == now.date():
        return t
    if when.date() == (now + datetime.timedelta(days=1)).date():
        return f"tomorrow at {t}"
    return when.strftime("%a %d %b ") + t


class Reminders:
    def __init__(self, path, clock=datetime.datetime.now):
        self.path = path
        self.now = clock
        self.items = []
        self.missed = []  # came due while VEXOR was closed; the app announces them at start
        try:
            with open(path, encoding="utf-8") as f:
                for it in json.load(f)["items"]:
                    it["due"] = datetime.datetime.fromisoformat(it["due"])
                    self.items.append(it)
        except (OSError, ValueError, KeyError, TypeError):
            self.items = []
        now = self.now()
        self.missed = [it for it in self.items if it["due"] <= now]
        if self.missed:
            self.items = [it for it in self.items if it["due"] > now]
            self._save()

    def _save(self):
        tmp = self.path + ".tmp"
        data = {"items": [dict(it, due=it["due"].isoformat(timespec="seconds")) for it in self.items]}
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)
        os.replace(tmp, self.path)

    def add(self, kind, when, message, at_clock=False):
        now = self.now()
        if when - now > MAX_AHEAD:
            return "I can only set reminders up to 30 days ahead."
        if when <= now:
            return "That time has already passed."
        if len(self.items) >= MAX_ITEMS:
            return f"You already have {MAX_ITEMS} reminders. Cancel some first."
        self.items.append({"kind": kind, "due": when, "message": message, "set": now.isoformat(timespec="seconds")})
        self.items.sort(key=lambda it: it["due"])
        self._save()
        wait = describe_wait((when - now).total_seconds())
        if kind == "timer":
            return f"Timer set for {wait}{' (' + message + ')' if message else ''}."
        if at_clock or (when - now).total_seconds() >= 3600 * 2:
            at = clock_text(when, now)
            at = at if at.startswith("tomorrow") else "at " + at
            return f"OK, {at} I'll remind you {_what(message)}." if message else f"OK, I'll remind you {at}."
        return f"OK, in {wait} I'll remind you {_what(message)}." if message else f"OK, I'll remind you in {wait}."

    def due(self):
        """Remove and return everything whose time has come."""
        now = self.now()
        fired = [it for it in self.items if it["due"] <= now]
        if fired:
            self.items = [it for it in self.items if it["due"] > now]
            self._save()
        return fired

    def listing(self):
        if not self.items:
            return "No reminders or timers set."
        now = self.now()
        n = len(self.items)
        lines = [f"Waiting: {n} reminder{'s' if n != 1 else ''}."]
        for i, it in enumerate(self.items, 1):
            left = describe_wait(max(0, (it["due"] - now).total_seconds()))
            what = it["message"] or ("timer" if it["kind"] == "timer" else "reminder")
            lines.append(f"{i}. {clock_text(it['due'], now)} ({left} left): {what}")
        lines.append(f"\nTo remove one, type cancel reminder {n}." if n > 1 else "\nTo remove it, type cancel reminder.")
        return "\n".join(lines)

    def cancel(self, kind, number):
        if not self.items:
            return "There's nothing to cancel."
        if number is None:
            same = [it for it in self.items if it["kind"] == kind] or self.items
            if len(same) > 1:
                return "Which one?\n" + self.listing()
            it = same[0]
        else:
            if not 1 <= number <= len(self.items):
                return f"There's no number {number}.\n" + self.listing()
            it = self.items[number - 1]
        self.items.remove(it)
        self._save()
        return f"Cancelled: {it['message'] or it['kind']}."

    @staticmethod
    def announce(it):
        if it["kind"] == "timer":
            return f"Time's up{': ' + it['message'] if it['message'] else ''}."
        msg = re.sub(r"^that\s+", "", it["message"], flags=re.I)
        return f"{msg[:1].upper() + msg[1:] if msg else 'You asked me to remind you now'}."

    def handle(self, text):
        """Return a reply if text is a reminder/timer command, else None."""
        t = text.strip()
        low = t.lower().strip(" .!?")
        if low in LIST:
            return self.listing()
        if CANCEL_ALL.match(low):
            n = len(self.items)
            self.items = []
            self._save()
            return f"Cancelled {n} reminder{'s' if n != 1 else ''}." if n else "There's nothing to cancel."
        m = CANCEL.match(low)
        if m:
            return self.cancel(m.group(1).lower(), int(m.group(2)) if m.group(2) else None)

        m = REMIND.match(t)
        if m:
            body = m.group(1).strip(" .!?,")
            now = self.now()
            when, rest = parse_clock(body, now)
            at_clock = when is not None
            if when is None:
                secs, rest = self._find_duration(body)
                if secs is None:
                    return ('When should I remind you? Say, for example, "remind me in 20 minutes to stretch" '
                            'or "remind me at 3 pm to call back".')
                when = now + datetime.timedelta(seconds=secs)
            return self.add("reminder", when, _clean_message(rest), at_clock)

        if low in ("timer", "set a timer", "set timer", "start a timer", "start timer", "set a reminder", "reminder"):
            return 'How long? Say, for example, "timer 10 minutes".' if "timer" in low else \
                'When should I remind you? Say, for example, "remind me in 20 minutes to stretch".'
        m = TIMER.match(t)
        if m:
            if m.group(1) is not None:
                secs, label = split_duration(m.group(1))
            else:  # "10 minute timer", "a 5 min timer for tea"
                secs = parse_duration(re.sub(r"^(?:set|start)?\s*(?:a|an)?\s*", "", m.group(2), flags=re.I))
                label = m.group(3)
            if not secs:
                return None if m.group(1) is None else 'How long? Say, for example, "timer 10 minutes".'
            return self.add("timer", self.now() + datetime.timedelta(seconds=secs), _clean_message(label))
        return None

    @staticmethod
    def _find_duration(body):
        """'in 20 minutes to stretch' / 'to stretch in 20 minutes' -> (1200, 'to stretch')."""
        words = body.split()
        for i, w in enumerate(words):
            if w.lower() in ("in", "after", "for"):
                for j in range(len(words), i + 1, -1):  # longest duration after "in" first
                    secs = parse_duration(" ".join(words[i + 1:j]))
                    if secs:
                        return secs, " ".join(words[:i] + words[j:])
        return split_duration(body)
