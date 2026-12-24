import os, sys, tempfile, time
sys.path.insert(0, os.getcwd())
import settings, docs
from brain import Brain
cfg = {"assistant_name": "VEXOR", "your_name": "Sam"}
b = Brain("llama3.2", settings.system_prompt(cfg))
print("status", b.status()); print("warm", round(b.warm_up(), 2)); print("running", b.running())
for q in ("What is ISA-18.2? One sentence.", "What did I just ask you about?"):
    b.start(); t = time.time(); a = "".join(b.chat_stream(q)); print(f"first {b.last_first_words:.2f} total {time.time()-t:.2f} speed {b.last_speed:.1f}: {a}")
b.start(); n = 0; t = time.time()
for p in b.chat_stream("Write a very long story about a pump."):
    n += 1
    if n == 10: b.stop()
print("stopped after", n, "pieces", round(time.time() - t, 2)); b.start(); t = time.time(); "".join(b.chat_stream("Say ok.")); print("next answer", round(time.time() - t, 2))
d = tempfile.mkdtemp(); open(d + "/pump.txt", "w").write("Pump P-101 trips when the bearing goes over 90 C.\n" * 3)
L = docs.DocLibrary(d, d + "/i.json"); print("docs", L.refresh(), L.mode)
for _ in range(2):
    t = time.time(); L.refresh(); h = L.search("how hot can the bearing get?"); print("search", round(time.time() - t, 3), h[0][0])
b.start(); print("".join(b.ask_stream(docs.build_prompt("how hot can the bearing get?", h))))
