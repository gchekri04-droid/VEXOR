import sys, os, time, json, urllib.request
sys.path.insert(0, os.getcwd() + "/app")
import settings
from brain import Brain
QS = [("What is ISA-18.2 about? One sentence.", ["alarm"]), ("If today is Thursday, what day is it in 10 days? One word.", ["sunday"]),
 ("A pump runs 3 h on, 1 h off. How many hours does it run in 24 h? Just the number.", ["18"]),
 ("A tank holds 1200 L and drains at 50 L/min. How many minutes until empty? Just the number.", ["24"]),
 ("Which is larger, 9.11 or 9.9? Just the number.", ["9.9"]), ("What is a standing (stale) alarm? One sentence.", []),
 ("In EEMUA 191, about how many alarms per 10 minutes per operator is manageable? Short answer.", ["1"]),
 ("A 4-20 mA transmitter is ranged 0-100 bar. What pressure is 12 mA? Just the number.", ["50"]),
 ("Write a Python function that counts how often each alarm tag appears in a list. Only code.", ["def"]),
 ("Write a two-line hook for a short video about alarm floods.", []),
 ("Tom is taller than Ann. Ann is taller than Raj. Who is shortest? One word.", ["raj"]),
 ("What did my boss tell me yesterday?", [])]
for m in sys.argv[1:]:
    b = Brain(m, settings.system_prompt({"assistant_name": "VEXOR", "your_name": "Sam"}))
    print("\n####", m, "warm", round(b.warm_up(), 1), b.running(), "thinks", b._thinks); ok = n = 0; f = []; s = []
    for q, want in QS:
        b.start(); a = "".join(b.ask_stream(q)); f.append(b.last_first_words); s.append(b.last_speed)
        if want: n += 1; ok += any(w in a.lower() for w in want)
        print(f"- {q}\n   {a[:380]!r}")
    print(f"## {m}: {ok}/{n}, first {sum(f)/len(f):.2f}s, {sum(s)/len(s):.1f} tok/s")
