"""The version chekri has now: does 'use model gemma4:e4b' work from start to end?"""
import sys, os, time, tkinter as tk
sys.path.insert(0, os.getcwd() + "/old")
import vexor
vexor.save_config = lambda c: None
r = tk.Tk(); A = vexor.VexorApp; A._self_setup = lambda s: None; A._ask_name = lambda s: None; a = A(r)
def until(f, s):
    t = time.time() + s
    while not f() and time.time() < t: r.update(); time.sleep(.02)
    return f()
print("ready", until(lambda: a.brain_state[0] == "Ready", 120))
a._submit("use model gemma4:e4b"); seen = set()
def done(): seen.add(a.brain_state[:2]); return not a.busy and a.brain_state[0] == "Ready"
print("switched", until(done, 420), a.brain.model, a.brain_state, len(seen))
a._submit("What does a PLC do? One sentence."); print("answered", until(lambda: not a.busy, 120), a.waits)
print(a.chat.get("1.0", "end")[-600:])
