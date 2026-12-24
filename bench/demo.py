"""Run the new screen with a fake brain and take pictures. args: outdir"""
import sys, os, time, tempfile
sys.path.insert(0, os.getcwd())
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
import settings, tkinter as tk
tmp = tempfile.mkdtemp(); settings.DATA_DIR = tmp; settings.CONFIG_PATH = os.path.join(tmp, "config.json")
docsdir = os.path.join(tmp, "docs"); os.makedirs(docsdir)
open(os.path.join(docsdir, "pump-manual.txt"), "w").write("The pump trips when the bearing goes over 90 C.")
import vexor, theme
from PIL import ImageGrab
vexor.DATA_DIR = tmp
vexor.load_config = lambda: {**settings.DEFAULT_CONFIG, "your_name": "Chekri", "docs_folder": docsdir, "speak_replies": False}
A = vexor.VexorApp
A._self_setup = lambda s: None
def cb(s): s._set_brain("Ready", "llama3.2 on the processor")
A._check_brain = cb
theme.sharp_text(); r = tk.Tk(); a = A(r); r.geometry("+0+0")
ANS = "A PLC repeats the same **scan cycle** many times a second:\n\n- **Read** the inputs, such as sensors and buttons\n- **Run** your program from top to bottom\n- **Write** the outputs, such as valves and motors\n\nOne pass often takes a few milliseconds. In ladder logic, `XIC Start` checks whether the start button is on."
def fake(text, notes=""):
    time.sleep(1.3)
    a.brain.last_first_words, a.brain.last_speed = None, None
    for w in ANS.split(" "):
        if a.brain.last_first_words is None: a.brain.last_first_words = 1.3
        yield w + " "; time.sleep(.02)
    a.brain.last_speed = 14
a.brain.chat_stream = fake
errs = []; r.report_callback_exception = lambda *e: errs.append(e) or __import__("traceback").print_exception(*e)
def shot(n):
    r.update(); x, y = r.winfo_rootx(), r.winfo_rooty()
    kw = {} if sys.platform == "win32" else {"xdisplay": os.environ["DISPLAY"]}
    ImageGrab.grab(bbox=(x, y, x + r.winfo_width(), y + r.winfo_height()), **kw).convert("RGB").save(f"{out}/{n}.png")
def wait(s):
    t = time.time() + s
    while time.time() < t: r.update(); time.sleep(.01)
r.lift(); r.attributes("-topmost", True)
wait(1.5); shot("1-start")
a._submit("remind me in 20 minutes to check the backup"); a._submit("remember that my favourite language is Python")
a._submit("6 bar in psi"); a.waits = [1.9, 1.4, 1.2, 4.1, 1.6, 1.1, 1.3]
a._submit("Explain a PLC scan cycle in simple words"); wait(.8); shot("2-thinking"); wait(4.5); shot("3-chat")
a._open_palette(); wait(.4); shot("4-tools"); a.palette.entry.insert(0, "rem"); a.palette._typed(); wait(.3); shot("5-tools-typed"); a.palette.close()
a._alert("⏰ Reminder: Check the backup"); wait(.5); shot("6-alarm")
a._change_shift(); wait(.7); shot("7-day")
a._new_chat(); wait(.4); shot("8-day-start")
r.geometry("640x560"); wait(.6); shot("9-small")
print("errors:", len(errs)); r.destroy()
