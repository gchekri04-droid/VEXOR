"""How VEXOR looks: colours, fonts and sizes.

The idea comes from good control-room screens: everything normal is grey and quiet, and colour means something.
    accent (emerald)  something you can press to act, or that is switched on
    warn (amber)      needs your attention: a reminder is ringing, an answer was slow
    fault (red)       not working: the AI brain is offline
Two versions, named after shifts: "night" (dark) and "day" (light).
"""
import sys
import tkinter.font as tkfont

SHIFTS = {
    "night": dict(bg="#1a1f21", rail="#14181a", panel="#22282b", field="#262d30", line="#363e42", text="#e4e8e6",
                  muted="#97a3a5", accent="#3ddc97", on_accent="#06281a", warn="#f0b23e", fault="#ff7565"),
    "day": dict(bg="#dde0df", rail="#cfd4d3", panel="#eaeceb", field="#f6f7f6", line="#b2baba", text="#182022",
                muted="#526062", accent="#0a7048", on_accent="#ffffff", warn="#9a5b00", fault="#b0271c"),
}


def sharp_text():
    """Tell Windows this app draws at the screen's real resolution. Without it, text is stretched and blurry.
    Must run before the window is made. Also gives VEXOR its own taskbar icon instead of Python's."""
    if not sys.platform.startswith("win"):
        return
    import ctypes
    for call in (lambda: ctypes.windll.shcore.SetProcessDpiAwareness(1),
                 lambda: ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Zylen.VEXOR")):
        try:
            call()
        except (AttributeError, OSError):
            pass


class Theme:
    def __init__(self, root, shift="night"):
        self.scale = max(1.0, root.winfo_fpixels("1i") / 96)
        have = {f.lower() for f in tkfont.families(root)}

        def pick(*names):
            return next((n for n in names if n.lower() in have), names[0])
        self.sign = pick("Bahnschrift", "DIN Alternate", "Inter")  # labels and numbers: the lettering of road signs
        self.body = pick("Segoe UI", "Inter", "DejaVu Sans")
        self.mono = pick("Cascadia Mono", "Consolas", "JetBrains Mono", "DejaVu Sans Mono")
        self.use(shift)

    def use(self, shift):
        self.shift = shift if shift in SHIFTS else "night"
        self.__dict__.update(SHIFTS[self.shift])

    def px(self, n):
        """A size in pixels, adjusted to the screen's scaling (125%, 150%...)."""
        return round(n * self.scale)

    def font(self, kind, size, weight="normal"):
        return (getattr(self, kind), -self.px(size), weight)  # negative: Tk reads it as pixels


def blend(a, b, t):
    """Mix two #rrggbb colours; t=0 gives a, t=1 gives b."""
    pairs = [(int(a[i:i + 2], 16), int(b[i:i + 2], 16)) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in pairs)
