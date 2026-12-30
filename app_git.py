"""Git help inside the VEXOR window: a commit message written from a repository's changes."""
import os

import commands
import window

ASK = ("Write a git commit message for these changes. Line 1: a summary under 60 characters in imperative mood "
       "(e.g. 'Add login page'). Then a blank line and up to 3 short bullet points. Output ONLY the message.\n\n")


def repositories(home=None):
    """Repositories in the usual places, last used first: [(folder, "")]."""
    home, found = home or os.path.expanduser("~"), []
    for place in ("Documents/GitHub", "GitHub", "source/repos", "Documents", "Desktop", "Projects"):
        folder = os.path.join(home, *place.split("/"))
        try:
            with os.scandir(folder) as names:
                found += [e.path for e in names if os.path.exists(os.path.join(e.path, ".git"))]
        except OSError:
            pass
    return [(f, "") for f in sorted(set(found), key=os.path.getmtime, reverse=True)[:30]]


class GitMixin:
    def _commit_message(self):
        if self.busy:
            return
        self._choose("Which repository? Pick one, or paste its folder", repositories(), self._write_commit)

    def _write_commit(self, repo):
        if self.busy:
            return
        repo = os.path.expanduser(repo.strip().strip('"'))
        ok, diff = commands.repo_diff(repo)
        if not ok:
            self._say(diff, "err")
            return

        def copied(message):
            self._ui(self._copy, message.strip())
            return "Copied. Paste it into GitHub Desktop's Summary and Description boxes."
        self._run_answer(lambda: self.brain.ask_stream(ASK + diff), copied)

    def _copy(self, text):
        window.copy_text(text)
