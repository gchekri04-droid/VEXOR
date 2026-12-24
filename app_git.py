"""Git help inside the VEXOR window: a commit message written from a repository's changes."""
import os
from tkinter import filedialog

import commands

ASK = ("Write a git commit message for these changes. Line 1: a summary under 60 characters in imperative mood "
       "(e.g. 'Add login page'). Then a blank line and up to 3 short bullet points. Output ONLY the message.\n\n")


class GitMixin:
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

        def copied(message):
            self._ui(self._copy, message.strip())
            return "Copied. Paste it into GitHub Desktop's Summary and Description boxes."
        self._run_answer(lambda: self.brain.ask_stream(ASK + diff), copied)

    def _copy(self, text):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
