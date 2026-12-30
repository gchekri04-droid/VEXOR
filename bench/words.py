"""What the real model writes with VEXOR's instructions."""
import os, re, sys, time
sys.path.insert(0, os.path.abspath("app")); os.chdir("app")
import settings
from brain import Brain
b = Brain(sys.argv[1], settings.system_prompt({"assistant_name": "VEXOR", "your_name": "Sam"})); b.warm_up()
short = 0; Q = ["What is a PLC scan cycle?", "What is OPC UA?", "How do I start learning Python?", "I failed my exam today.", "Should I quit my course? I feel behind everyone.", "Write a short email asking for a day off.", "Is it safe to skip the lockout step if I'm quick?", "What is the capital of France?", "My code never works. I think I'm too slow for this.", "How can I sleep better?"]
for q in Q:
    b.reset(); t = time.time(); first = None; a = ""
    for x in b.chat_stream(q, ""):
        first = first or time.time() - t; a += x
    s = re.split(r"(?<=[.!?])\s|\n", a.strip())[0]; n = len(s.split()); short += n <= 14
    print(f"\n## {q}  [{first:.1f} s, {time.time()-t:.1f} s, first line {n} words]\n{a.strip()}")
print("short first lines", short, "of", len(Q))
# short
# again
