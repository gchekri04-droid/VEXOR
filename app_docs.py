"""Ask my documents inside the VEXOR window: the docs folder, the ON/off mode and cited answers."""
import logging
import os
import threading
import time

import commands
import docs
import selfsetup
from brain import NoAnswer

log = logging.getLogger("vexor")
EMPTY = ("Your docs folder is empty. Press Docs folder, drop in PDFs, Word files or notes, "
         "then ask me anything about them.")


class DocsMixin:
    def _self_setup(self):
        """Install what "Ask my docs" needs, in the background, the first time VEXOR starts."""
        def work():
            try:
                need = selfsetup.missing_packages()
                if need:
                    self._ui(self._note, "Setting up 'Ask my docs' (one time, about a minute)…")
                    ok, out = selfsetup.pip_install(need)
                    if ok:
                        self._ui(self._note, "PDF reading is ready.")
                    else:
                        log.warning("pip install %s failed: %s", need, out)
                        self._ui(self._note, "I couldn't install the PDF reader, so for now I can only read "
                                             ".txt and .md files in your docs folder.", "err")
                for _ in range(6):  # Ollama may still be starting: try for about a minute
                    have = selfsetup.has_model(self.docs.url, self.docs.embed_model)
                    if have is not None:
                        break
                    time.sleep(10)
                if have is False:
                    self._ui(self._note, "Downloading the search model for 'Ask my docs' in the background…")
                    if selfsetup.pull_model(self.docs.url, self.docs.embed_model):
                        self._ui(self._note, "Smarter document search is ready.")
            except Exception:
                log.exception("self setup failed")
        threading.Thread(target=work, daemon=True).start()

    def _open_docs_folder(self):
        os.makedirs(self.cfg["docs_folder"], exist_ok=True)
        commands._open_path(self.cfg["docs_folder"])
        self._say("Opened your docs folder. Put PDFs, Word files or notes in it, then ask me about them.", speak=False)

    def _set_docs_mode(self, on):
        if self.busy or on == self.docs_mode:
            return
        self.docs_mode = on
        self._show_mode()
        if on:
            self._refresh_docs(announce=True)
        self.entry.focus_set()

    def _read_docs(self):
        """Index new or changed files. Runs in a worker thread. Returns the number of files and passages."""
        n_files, n_chunks, _ = self.docs.refresh()
        self.n_files = n_files
        for f, err in self.docs.problems:
            self._ui(self._note, f"Couldn't read {f}: {err}", "err")
        return n_files, n_chunks

    def _refresh_docs(self, announce=False):
        self.busy = True
        self._set_status("Reading your files")
        self.work_line.run(True)

        def work():
            try:
                n_files, n_chunks = self._read_docs()
                if announce and n_files == 0:
                    self._ui(self._say, EMPTY, None, False)
                elif announce:
                    how = "" if self.docs.mode == "meaning" else \
                        " I'm searching by keywords until the search model has finished downloading."
                    self._ui(self._say, f"I've read {n_files} file{'s' if n_files != 1 else ''} ({n_chunks} passages). "
                                        f"Ask me anything about them.{how}", None, False)
            except Exception as e:
                log.exception("docs refresh failed")
                self._ui(self._say, f"I couldn't read your docs folder ({e}).", "err", False)
            finally:
                self._ui(done)

        def done():
            self.busy = False
            self._set_status("")
            self.work_line.run(False)
            self._show_numbers()
        threading.Thread(target=work, daemon=True).start()

    def _ask_docs(self, question):
        hits = []

        def stream():  # reading files and searching happen here, in the worker thread
            self._read_docs()
            if not self.docs.chunks:
                raise NoAnswer(EMPTY)
            hits.extend(self.docs.search(question))
            if not hits:
                raise NoAnswer("I couldn't find anything about that in your documents.")
            yield from self.brain.ask_stream(docs.build_prompt(question, hits))
        self._run_answer(stream, lambda answer: docs.sources_text(hits, answer))
