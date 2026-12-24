"""Reminders & timers inside the VEXOR window: the once-a-second check, alerts and missed reminders."""
import logging
import tkinter as tk
from tkinter import messagebox

import commands
import reminders


class RemindersMixin:
    def _tick_reminders(self):
        try:
            if not self.busy:  # never interrupt an answer that is still being written
                for it in self.reminders.due():
                    self._alert(reminders.Reminders.announce(it))
        except Exception:
            logging.exception("reminder tick failed")
        self.root.after(1000, self._tick_reminders)

    def _alert(self, text):
        self._write(f"{self.name}: ", "bot")
        self._write(text + "\n\n", "alarm")
        self._beep()
        try:  # bring the window to the front for a moment so the reminder is seen
            self.root.deiconify()
            self.root.lift()
            self.root.attributes("-topmost", True)
            self.root.after(1500, lambda: self.root.attributes("-topmost", False))
        except tk.TclError:
            pass
        if self.speak_var.get():
            self.voice.speak(text.replace("⏰", "").strip())

    def _beep(self):
        if commands.IS_WINDOWS:
            try:
                import winsound
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
                return
            except (ImportError, RuntimeError):
                pass
        self.root.bell()

    def _announce_missed(self):
        missed = self.reminders.missed
        self.reminders.missed = []
        lines = [f"• {reminders.Reminders.announce(it).replace('⏰ ', '')} (was due "
                 f"{it['due'].strftime('%a %d %b %I:%M %p').replace(' 0', ' ')})" for it in missed]
        self._alert("⏰ While I was closed, these came due:\n" + "\n".join(lines))

    def _on_close(self):
        """Closing with reminders waiting: offer to keep running in the taskbar so they still ring."""
        waiting = len(self.reminders.items)
        if waiting:
            nxt = self.reminders.items[0]
            when = reminders.clock_text(nxt["due"], self.reminders.now())
            keep = messagebox.askyesnocancel(
                self.name,
                f"You have {waiting} reminder{'s' if waiting != 1 else ''} waiting (next: {when}).\n\n"
                f"Keep {self.name} running in the taskbar so {'they' if waiting != 1 else 'it'} can ring?\n\n"
                "Yes = minimize    No = quit anyway",
                parent=self.root)
            if keep is None:  # Cancel: do nothing
                return
            if keep:
                self.root.iconify()
                return
        self.voice.close()
        self.root.destroy()
