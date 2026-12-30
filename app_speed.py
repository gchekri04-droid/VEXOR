"""Speed test inside the VEXOR window: how fast the AI brain is on this PC, and trying another model."""
import logging
import os
import platform
import re
import shutil
import subprocess
import threading

import commands
import selfsetup

log = logging.getLogger("vexor")
QUESTION = "In three sentences, explain what a pump does and why it can trip."


def processor():
    if commands.IS_WINDOWS:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                return re.sub(r"\s+", " ", winreg.QueryValueEx(k, "ProcessorNameString")[0]).strip()
        except OSError:
            pass
    return platform.processor() or platform.machine()


def memory_gb():
    """How much memory this PC has, or None if it can't be read."""
    if commands.IS_WINDOWS:
        import ctypes

        class Status(ctypes.Structure):
            _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + \
                       [(n, ctypes.c_ulonglong) for n in ("total", "free", "a", "b", "c", "d", "e")]
        s = Status(size=ctypes.sizeof(Status))
        return s.total / 2**30 if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s)) else None
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    except (ValueError, OSError, AttributeError):
        return None


def verdict(first_words, speed):
    """What the numbers mean. People read about 4 to 5 words a second, roughly 6 tokens."""
    if speed >= 40:
        text = "Very fast: there is room for a smarter model."
    elif speed >= 12:
        text = "Fast: it writes quicker than you can read."
    elif speed >= 5:
        text = "Fine: it writes at about reading speed."
    else:
        text = "Slow: it writes slower than you read. A smaller model would help."
    return text + (" The first words take long to come, though." if first_words > 3 else "")


def graphics_card():
    """Name and memory of an NVIDIA graphics card, or None. Other makes have no simple way to ask."""
    tool = shutil.which("nvidia-smi")
    if not tool:
        return None
    try:
        r = subprocess.run([tool, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"], timeout=10,
                           capture_output=True, text=True, creationflags=0x08000000 if commands.IS_WINDOWS else 0)
        name, mb = r.stdout.strip().splitlines()[0].rsplit(",", 1)
        return f"{name.strip()}, {float(mb) / 1024:.0f} GB"
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


class SpeedMixin:
    def _speed_test(self):
        if self.busy:
            return
        result = {}

        def stream():
            result["warm"] = self.brain.warm_up()
            yield from self.brain.ask_stream(QUESTION)

        def footer(_answer):
            first, speed = self.brain.last_first_words or 0, self.brain.last_speed or 0
            run, ram = self.brain.running(), memory_gb()
            lines = ["", "SPEED TEST", verdict(first, speed), f"Model: {self.brain.model}",
                     f"First words after {first:.1f} s, then {speed:.0f} tokens a second",
                     f"Processor: {processor()}, {os.cpu_count()} threads"]
            card = graphics_card()
            if card:
                lines.append(f"Graphics card: {card}")
            if ram:
                lines.append(f"Memory: {ram:.0f} GB")
            if run:
                lines.append(f"Model uses {run['size'] / 1e9:.1f} GB, {run['gpu']:.0%} of it on the graphics card")
            self._ui(self._copy, "\n".join(lines[1:]))
            return "\n".join(lines + ["Copied."])
        self._run_answer(stream, footer)

    def _use_model(self, model):
        """ "use model gemma4:e4b": download it if needed, then switch. Goes back if that doesn't work."""
        old = self.brain.model
        self.busy = True
        self._set_brain("Switching", model)

        def work():
            ok = False
            try:
                self.brain.model = model
                ok = self.brain.status()[0]
                if not ok and self.brain.installed_models() is not None:
                    self._ui(self._note, f"Downloading {model}, one time. This can take a while.")
                    ok = selfsetup.pull_model(self.brain.url, model, self._download_progress) and self.brain.status()[0]
                if not ok:
                    self.brain.model = old
            except Exception:
                log.exception("switching model failed")
                self.brain.model = old
            finally:
                self._ui(done, ok)
            self._warm_up()

        def done(ok):
            self.busy = False
            if ok:
                self.cfg["model"] = model
                self._save_settings()
                self._say(f"Now using {model}. Say \"speed test\" to see how fast it is, or \"use model {old}\" "
                          "to go back.", speak=False)
            else:
                self._say(f"I couldn't get {model}, so I'm still using {old}. Check the name on ollama.com.", "err", False)
        threading.Thread(target=work, daemon=True).start()
