"""Run the real VEXOR with the real Edge and the real brain, as a person would."""
import ctypes, http.client, json, os, subprocess, sys, threading, time
from ctypes import wintypes
from PIL import ImageGrab
APP = os.path.abspath("app"); OUT = os.path.abspath("shots"); os.makedirs(OUT, exist_ok=True)
u = ctypes.WinDLL("user32"); u.FindWindowW.restype = wintypes.HWND; u.FindWindowW.argtypes = [wintypes.LPCWSTR]*2
u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
for f in (u.IsIconic, u.IsWindowVisible): f.argtypes = [wintypes.HWND]
u.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
json.dump({"your_name": "Sam", "speak_replies": True}, open(APP + "/config.json", "w"))
win = lambda: u.FindWindowW("Chrome_WidgetWin_1", "VEXOR")
box = lambda: u.FindWindowW("#32770", "VEXOR")
def until(f, s, what):
    t = time.time()
    while time.time() - t < s:
        r = f()
        if r: print(f"ok   {what} after {time.time()-t:.1f} s"); return r
        time.sleep(.05)
    print("FAIL", what); return None
def shot(n):
    try: ImageGrab.grab().save(f"{OUT}/{n}.png")
    except Exception as e: print("shot", e)
def launch(*a): return subprocess.Popen([sys.executable, "vexor.py", *a], cwd=APP)
def info():
    try: return json.load(open(APP + "/running.json"))
    except (OSError, ValueError): return None
def post(**m):
    r = info(); c = http.client.HTTPConnection("127.0.0.1", r["port"]); c.request("POST", "/do", json.dumps(m), {"X-Vexor": r["key"]}); return c.getresponse().status
class Watch(threading.Thread):
    def __init__(s):
        super().__init__(daemon=True); r = info(); s.c = http.client.HTTPConnection("127.0.0.1", r["port"]); s.c.connect(); s.k = s.c.sock; s.c.request("GET", "/events?k=" + r["key"]); s.r = s.c.getresponse(); s.got = []; s.start()
    def run(s):
        try:
            for l in s.r:
                if l.startswith(b"data:"): s.got.append((time.time(), json.loads(l[6:])))
        except Exception: pass
    def of(s, k, since=0): return [x for x in s.got if x[1]["t"] == k and x[0] >= since]
    def stop(s): s.k.shutdown(2)
p = launch(); until(info, 20, "server up"); until(win, 30, "Edge window"); 
w = Watch(); time.sleep(3); shot("w1-start")
st = lambda: {k: v for _, e in w.got for k, v in e.get("state", {}).items()}
until(lambda: st().get("brain", [""])[0] == "Ready", 90, "brain ready"); print(st().get("brain"))
print(subprocess.run(["powershell","-c","(Get-CimInstance Win32_Process -Filter \"name='msedge.exe'\").CommandLine | Where-Object { $_ -match 'app=' -and $_ -notmatch 'type=' } | ForEach-Object { $_ -replace 'k=\\S+','k=…' }"],capture_output=True,text=True).stdout)
# sleep: the page's line drops while the window stays
r = info(); import re
w.stop(); time.sleep(1)
eps = subprocess.run(["powershell","-c","Get-NetTCPConnection -RemotePort %d -State Established -EA 0 | Select -Expand OwningProcess -Unique" % r["port"]],capture_output=True,text=True).stdout.split(); print("page process", eps)
nt = ctypes.WinDLL("ntdll"); k = ctypes.WinDLL("kernel32"); k.OpenProcess.restype = wintypes.HANDLE
hs = [k.OpenProcess(0x1F0FFF, False, int(e)) for e in eps]
for h in hs: nt.NtSuspendProcess(wintypes.HANDLE(h))
time.sleep(15); print("alive while page frozen", p.poll() is None)
for h in hs: nt.NtTerminateProcess(wintypes.HANDLE(h), 1)
time.sleep(12); print("alive after the line broke", p.poll() is None, "window", bool(win())); shot("w2-after")
w = Watch(); time.sleep(1)
t = time.time(); p2 = launch(); until(lambda: p2.poll() is not None, 15, "second start hands over"); print("code", p2.returncode)
u.ShowWindow(win(), 6); time.sleep(1); print("minimised", bool(u.IsIconic(win())))
post(do="ask", text="timer 5 seconds"); until(lambda: w.of("ring"), 20, "reminder rings"); time.sleep(1.5); print("up again", not u.IsIconic(win())); shot("w4-ring")
post(do="ask", text="timer 40 seconds"); time.sleep(1); w.stop()
u.PostMessageW(win(), 0x10, 0, 0); until(box, 15, "question when closing"); time.sleep(.5); shot("w5-question")
b = box(); b and u.PostMessageW(b, 0x111, 6, 0); time.sleep(3); print("still running", p.poll() is None, "window", bool(win()))
until(win, 60, "window comes back for the reminder"); time.sleep(5); shot("w6-back")
u.PostMessageW(win(), 0x10, 0, 0); until(lambda: p.poll() is not None, 20, "VEXOR ends with its window"); print("left over", info())
q = launch("--minimized"); until(info, 20, "quiet start"); time.sleep(4); print("quiet: window", bool(win()))
p3 = launch(); until(win, 30, "opening it shows the window"); time.sleep(3); u.PostMessageW(win(), 0x10, 0, 0); until(lambda: q.poll() is not None, 20, "ends")
print("LOG"); print(open(APP + "/vexor.log").read()[-2500:])
