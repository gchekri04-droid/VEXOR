"""Reminders & timers inside the VEXOR window: the once-a-second check, alerts and missed reminders."""
import logging
import threading

import commands
import reminders
import window


class RemindersMixin:
    def _tick_reminders(self):
        try:
            self._show_numbers()
            if not self.busy:  # never interrupt an answer that is still being written
                for it in self.reminders.due():
                    self._alert(reminders.Reminders.announce(it))
        except Exception:
            logging.exception("reminder tick failed")
        self.loop.after(1000, self._tick_reminders)

    def _alert(self, text):
        self._add("bot", text, "alarm")
        self._beep()
        self.window.open()  # to the front, or opened again if it was closed
        self.window.send(t="ring")
        if self.cfg["speak_replies"]:
            self.voice.speak(text.replace("⏰", "").strip())

    def _beep(self):
        if commands.IS_WINDOWS:
            try:
                import winsound
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
                return
            except (ImportError, RuntimeError):
                pass

    def _announce_missed(self):
        missed = self.reminders.missed
        self.reminders.missed = []
        lines = [f"• {reminders.Reminders.announce(it).replace('⏰ ', '')} (was due "
                 f"{it['due'].strftime('%a %d %b %I:%M %p').replace(' 0', ' ')})" for it in missed]
        self._alert("⏰ While I was closed, these came due:\n" + "\n".join(lines))

    def _on_close(self):
        """The window was closed. With reminders waiting, offer to stay in the background so they still ring."""
        waiting = len(self.reminders.items)
        if not waiting:
            self._quit()
            return
        when = reminders.clock_text(self.reminders.items[0]["due"], self.reminders.now())
        them = "they" if waiting != 1 else "it"
        question = (f"You have {waiting} reminder{'s' if waiting != 1 else ''} waiting (next: {when}).\n\n"
                    f"Keep {self.name} running in the background so {them} can ring?\n\n"
                    f"Yes: {self.name} opens again when it is time.\nNo: {self.name} closes.")

        def ask():
            keep = window.ask_yes_no(self.name, question)
            self._ui(answered, keep)

        def answered(keep):
            if not keep and not self.window.pages:  # opened again in the meantime: stay
                self._quit()
        threading.Thread(target=ask, daemon=True).start()

    def _quit(self):
        self.voice.close()
        self.loop.stop()
