"""A calm minute inside the VEXOR window, and what VEXOR says when someone is having a hard time.

Breathing starts only when you ask for it. It isn't medical help, and VEXOR never says it is.
"""
import re

IN, OUT, ROUNDS = 4, 6, 6  # seconds in, seconds out, and how often: one minute
LINES = ["Sit comfortably. There is nothing to get right.", "Let your shoulders drop.",
         "Notice one sound around you.", "Thoughts will come. Let them pass.",
         "Not everything is solved now. That is fine.", "One last slow breath."]
DONE = ("That was one minute for you.\nIt won't fix everything, but you can start the next thing a little calmer. "
        "What is one small step you can take now?")
START = re.compile(r"^(?:please )?(?:(?:let'?s|let me|help me|i want to|i need to|can we) )?"
                   r"(?:breathe?|breathing|breathing exercise|meditate|meditation|mindfulness|be mindful|calm down|"
                   r"take a (?:deep )?breath|a calm minute|calm minute|relax)(?: with me| now)?$")

STRESSED = re.compile(r"^(?:i'?m|i am|i feel|feeling)(?: (?:so|very|really|too|a bit|pretty|just))? "
                      r"(?:stressed(?: out)?|overwhelmed|anxious|nervous|exhausted|burn(?:ed|t) out|worried|sad|down|"
                      r"tired of (?:it|this|everything))$")
KIND = ("That sounds like a lot.\nTell me what is on your mind and we can take it one step at a time. "
        "Or type breathe for one calm minute.")

# Someone may be in danger: these words are fixed and never left to the AI model. Better once too often than once too few.
DANGER = re.compile(
    r"\b(?:kill(?:ing)? myself|end(?:ing)? my (?:own )?life|tak(?:e|ing) my (?:own )?life|suicidal|commit(?:ting)? suicide|"
    r"hurt(?:ing)? myself|harm(?:ing)? myself|cut(?:ting)? myself|self[- ]harm(?:ing)?|(?:want|wanna|going|ready) (?:to )?die|"
    r"(?:don'?t|do not|no longer) want to (?:live|be alive|exist|be here any ?more)|(?:wish i (?:was|were)|better off) dead|"
    r"no reason to (?:live|go on)|can'?t go on(?: any ?more| like this)?|end it all)\b", re.I)
HELP = ("I'm glad you told me. Please talk to a person now.\n"
        "I'm only a program, and you deserve real help. Call someone you trust and tell them what you told me.\n\n"
        "- **In danger now?** Call your local emergency number.\n"
        "- **In the US:** call or text 988, day or night. It is free.\n"
        "- **Anywhere else:** findahelpline.com lists free helplines by country.")


def plain(text):
    return re.sub(r"\s+", " ", text.lower().replace("\u2019", "'")).strip(" .!?")


def reply(text):
    """A fixed answer for someone who is having a hard time, or None."""
    if DANGER.search(plain(text)):
        return HELP
    return KIND if STRESSED.match(plain(text)) else None


class CalmMixin:
    def _breathe(self):
        """One minute: breathe in while the dust opens, out while it closes."""
        if self.busy:
            return
        self.voice.hush()
        self.busy = self.breathing = True
        self.window.send(t="breathe", step="start")
        self._show_numbers()
        run = self.breath_run = object()
        self.loop.after(400, self._breath, run, 0)

    def _breath(self, run, n):
        if not self.breathing or run is not self.breath_run:
            return
        if n == ROUNDS * 2:
            self._end_breathing(DONE)
            return
        inward = n % 2 == 0
        words, seconds = ("Breathe in", IN) if inward else ("Breathe out", OUT)
        self.window.send(t="breathe", step="in" if inward else "out", words=words, seconds=seconds, line=LINES[n // 2])
        if self.cfg["speak_replies"]:
            self.voice.speak(words)
        self.loop.after(seconds * 1000, self._breath, run, n + 1)

    def _end_breathing(self, text=None):
        self.busy = self.breathing = False
        self.window.send(t="breathe", step="end")
        if text:
            self._say(text)
        self._show_numbers()
