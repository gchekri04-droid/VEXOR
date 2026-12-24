import json, sys, time, urllib.request, subprocess, os
sys.path.insert(0, ".")
import settings
SYS = settings.system_prompt({"assistant_name": "VEXOR", "your_name": "Sam"})
U = "http://127.0.0.1:11434"
OPT = {"num_ctx": 4096}
def post(path, body, base=U):
    r = urllib.request.Request(base + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    return urllib.request.urlopen(r, timeout=900)
def chat(model, msgs, opt=None, **kw):
    t = time.monotonic(); first = None; out = []
    b = {"model": model, "messages": msgs, "stream": True, "keep_alive": "30m", **kw}
    if opt: b["options"] = opt
    with post("/api/chat", b) as r:
        for line in r:
            c = json.loads(line)
            p = c.get("message", {}).get("content", "")
            if p:
                first = first or time.monotonic() - t; out.append(p)
            if c.get("done"): last = c
    return first or -1, "".join(out), last
def info(l):
    g = l.get("eval_count", 0) / max(1e-9, l.get("eval_duration", 1) / 1e9)
    return f"prompt={l.get('prompt_eval_count')} cached={l.get('prompt_eval_cached_count')} prompt_s={l.get('prompt_eval_duration',0)/1e9:.2f} load_s={l.get('load_duration',0)/1e9:.2f} tok/s={g:.1f} out={l.get('eval_count')}"
def unload(m): post("/api/generate", {"model": m, "keep_alive": 0}).read()
print("== localhost vs 127.0.0.1 (new connection each time)")
for base in ("http://localhost:11434", U):
    ts = []
    for _ in range(5):
        t = time.monotonic(); urllib.request.urlopen(base + "/api/tags").read(); ts.append(time.monotonic() - t)
    print(base, [f"{x:.3f}" for x in ts])
print("== speech start-up (PowerShell + System.Speech, no sound)")
for _ in range(3):
    t = time.monotonic()
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", "Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.SetOutputToNull(); $s.Speak('a')"])
    print(f"{time.monotonic()-t:.2f}s")
S = {"role": "system", "content": SYS}
def user(t): return {"role": "user", "content": t}
m = "llama3.2"
print("== first words after start: empty warm-up (today) vs warm-up with instructions")
for kind in ("empty", "instructions"):
    unload(m); time.sleep(3)
    t = time.monotonic()
    if kind == "empty": post("/api/generate", {"model": m, "prompt": "", "keep_alive": "30m"}).read()
    else: chat(m, [S, user("hi")], {"num_predict": 1})
    w = time.monotonic() - t
    f, a, l = chat(m, [S, user("What does a PLC do?")])
    print(f"{kind}: warm-up {w:.2f}s, first words {f:.2f}s", info(l))
print("== long chat: history that slides every turn (today) vs trimmed in blocks; notes in system prompt vs in question")
def convo(trim, notes_in_system):
    hist = []; res = []
    for i in range(14):
        q = f"Question {i}: in two sentences, tell me fact number {i} about water pumps."
        note = f"\n\nNotes:\n- note {i} about pumps\n- note {i+1} about valves\n- note {i+2} about motors"
        hist.append(user(q))
        if trim == "slide": hist = hist[-20:]
        elif len(hist) > 20: hist = hist[-11:]
        msgs = [dict(S)] + [dict(h) for h in hist]
        if notes_in_system: msgs[0]["content"] += note
        else: msgs[-1]["content"] = note + "\n\n" + q
        f, a, l = chat(m, msgs, {"num_predict": 60, "temperature": 0})
        hist.append({"role": "assistant", "content": a}); res.append(f)
    return res
for n, a in (("today", ("slide", True)), ("new", ("block", False))):
    r = convo(*a); print(n, [f"{x:.1f}" for x in r], f"avg {sum(r)/len(r):.2f}s")
print("== models")
QS = [("What is 17 * 23? Give just the number.", "391"), ("Convert 6 bar to psi, roughly. Just the number.", "87"),
      ("In alarm management, what is a chattering alarm? One sentence.", ""), ("What does ISA-18.2 cover? One sentence.", ""),
      ("If today is Thursday, what day is it in 10 days? One word.", "Sunday"),
      ("Write a Python one-liner that reverses a string s.", "[::-1]"),
      ("Reply with only JSON with keys name and minutes for: set a 10 minute timer called tea.", ""),
      ("Explain OPC UA to a beginner in 2 sentences.", ""), ("A pump runs 3 h on, 1 h off. How many hours does it run in 24 h? Just the number.", "18"),
      ("What did my manager say in yesterday's meeting?", "")]
for m in ("llama3.2", "qwen3.5:2b", "qwen3.5:4b", "gemma4:e2b"):
    try:
        kw = {} if m == "llama3.2" else {"think": False}
        t = time.monotonic(); chat(m, [S, user("hi")], {"num_ctx": 4096, "num_predict": 1}, **kw); w = time.monotonic() - t
        ps = json.load(urllib.request.urlopen(U + "/api/ps"))["models"]
        size = next((x["size"] for x in ps if x["name"].startswith(m)), 0)
        print(f"\n#### {m}: load {w:.1f}s, memory {size/1e9:.1f} GB"); fs = []; tot = 0; tk = 0; ok = 0; n = 0
        for q, want in QS:
            f, a, l = chat(m, [S, user(q)], {"num_ctx": 4096, "temperature": 0, "num_predict": 200}, **kw)
            fs.append(f); tk += l["eval_count"]; tot += l["eval_duration"] / 1e9
            if want: n += 1; ok += want in a
            print(f"- {q}\n    [{f:.1f}s] {a!r}")
        print(f"## {m}: first words avg {sum(fs)/len(fs):.2f}s, {tk/tot:.1f} tok/s, {ok}/{n} checkable right")
        unload(m); time.sleep(3)
    except Exception as e: print(m, "FAILED", repr(e), getattr(e, "read", lambda: b"")()[:300])
