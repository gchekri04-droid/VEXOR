"""Git help inside the VEXOR window: a commit message written from a repository's changes."""
import os
import threading
from tkinter import filedialog

import commands
import hud

ACCENT = hud.CYAN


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
