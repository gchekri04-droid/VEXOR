"""Ask my documents inside the VEXOR window: the docs folder, the ON/off mode and cited answers."""
import logging
import os
import threading
import time

import commands
import docs
import hud
import selfsetup

ACCENT, ERR = hud.CYAN, hud.ERR
log = logging.getLogger("vexor")


class DocsMixin:
    def _self_setup(self):
        """Install what "Ask my docs" needs, in the background, the first time VEXOR starts."""
        def work():
            try:
                need = selfsetup.missing_packages()
                if need:
                    self._ui(self._write, "Setting up 'Ask my docs' (one time, about a minute)…\n\n", "dim")
                    ok, out = selfsetup.pip_install(need)
                    if ok:
                        self._ui(self._write, "PDF reading is ready.\n\n", "dim")
                    else:
                        log.warning("pip install %s failed: %s", need, out)
                        self._ui(self._write, "I couldn't install the PDF reader, so for now I can only read "
                                              ".txt and .md files in your docs folder.\n\n", "err")
                for _ in range(6):  # Ollama may still be starting: try for about a minute
                    have = selfsetup.has_model(self.docs.url, self.docs.embed_model)
                    if have is not None:
                        break
                    time.sleep(10)
                if have is False:
                    self._ui(self._write, "Downloading the search model for 'Ask my docs' in the background…\n\n",
                             "dim")
                    if selfsetup.pull_model(self.docs.url, self.docs.embed_model):
                        self._ui(self._write, "Smarter document search is ready.\n\n", "dim")
            except Exception:
                log.exception("self setup failed")
        threading.Thread(target=work, daemon=True).start()

    def _open_docs_folder(self):
        os.makedirs(self.cfg["docs_folder"], exist_ok=True)
        commands._open_path(self.cfg["docs_folder"])
        self._say("Opened your docs folder. Put PDFs, Word files or notes in it, then ask me about them.", speak=False)

    def _toggle_docs(self):
        self.docs_mode = not self.docs_mode
        self.docs_btn.configure(text="📄  Ask my docs: " + ("ON" if self.docs_mode else "off"))
        if self.docs_mode:
            self.docs_btn.set_colors(hud.blend(hud.PANEL2, hud.GOLD, 0.35))
            self._refresh_docs(announce=True)
        else:
            self.docs_btn.set_colors(hud.PANEL2, hud.blend(hud.PANEL2, hud.CYAN, 0.28))
            self._say("Back to normal chat.", speak=False)

    def _refresh_docs(self, announce=False, then=None, quiet=False):
        """Index new or changed files in a worker thread, then optionally run `then`."""
        self.busy = True
        self._set_status("Reading your documents…", ACCENT, "think")

        def work():
            try:
                n_files, n_chunks, _ = self.docs.refresh()
                if announce:
                    if n_files == 0:
                        self._ui(self._say, "Your docs folder is empty. Click 'Docs folder', drop in PDFs, "
                                            "Word files or notes, then ask me anything about them.", None, False)
                    else:
                        how = ("searching by meaning" if self.docs.mode == "meaning" else
                               "searching by keywords (for smarter search run: ollama pull " + docs.EMBED_MODEL + ")")
                        self._ui(self._say, f"I've read {n_files} file(s), {n_chunks} passages, {how}. "
                                            "Ask me anything about them.", None, False)
                for f, err in self.docs.problems:
                    self._ui(self._write, f"Couldn't read {f}: {err}\n\n", "err")
                if not quiet:
                    self._ui(self._check_brain_quiet)
            except Exception as e:
                log.exception("docs refresh failed")
                self._ui(self._say, f"I couldn't read your docs folder ({e}).", "err", False)
            finally:
                self.busy = False
            if then:
                self._ui(then)
        threading.Thread(target=work, daemon=True).start()

    def _ask_docs(self, question):
        self._refresh_docs(then=lambda: self._answer_from_docs(question), quiet=True)

    def _answer_from_docs(self, question):
        if not self.docs.chunks:
            self._say("There's nothing in your docs folder yet. Click 'Docs folder' and add some files.", speak=False)
            return
        self.busy = True
        self._set_status("Reading the best passages…", ACCENT, "think")
        self._write(f"{self.name}: ", "bot")
        self.dots.start()
        speak = self.speak_var.get()

        def work():
            parts = []
            try:
                hits = self.docs.search(question)  # asks the search model, so never on the window's own thread
                if not hits:
                    self._ui(self.dots.stop)
                    self._ui(self._write, "I couldn't find anything about that in your documents.\n\n")
                    self._ui(self._check_brain_quiet)
                    return
                for piece in self.brain.ask_stream(docs.build_prompt(question, hits)):
                    if not parts:
                        self._ui(self.dots.stop)
                    parts.append(piece)
                    self._ui(self._write, piece)
                self._ui(self.dots.stop)
                self._ui(self._write, "\n" + docs.sources_text(hits, "".join(parts)) + "\n\n", "dim")
                if speak:
                    self.voice.speak("".join(parts))
                self._ui(self._set_status, f"● Answered from {len(hits)} passage(s) in your documents", ACCENT)
            except Exception as e:
                log.exception("docs answer failed")
                self._ui(self.dots.stop)
                self._ui(self._write, f"I couldn't reach my AI brain ({e}). Is Ollama running?\n\n", "err")
                self._ui(self._set_status, "○ Brain offline", ERR)
            finally:
                self.busy = False
        threading.Thread(target=work, daemon=True).start()
