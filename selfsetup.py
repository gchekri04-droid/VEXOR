"""One-time setup that VEXOR does for itself, so nobody has to type commands.

On start, in the background:
1. If the PDF reader (pypdf) is missing, install it with pip, with no console window.
2. If Ollama is running but the small search model for "Ask my docs" is missing, download it.

Both are skipped when already there. Failures never stop VEXOR: "Ask my docs" still works
for .txt/.md files without pypdf, and falls back to keyword search without the model.
"""
import importlib
import importlib.util
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

NEEDED = {"pypdf": "pypdf"}  # import name -> pip package
CREATE_NO_WINDOW = 0x08000000  # Windows: run pip without flashing a console


def missing_packages(needed=NEEDED, find=importlib.util.find_spec, frozen=None):
    if getattr(sys, "frozen", False) if frozen is None else frozen:
        return []  # the installed app already has everything inside it, and has no pip
    return [pkg for mod, pkg in needed.items() if find(mod) is None]


def console_python(exe=None):
    """VEXOR runs under pythonw.exe (no console); pip is happier under python.exe from the same folder."""
    exe = exe or sys.executable
    if os.path.basename(exe).lower() == "pythonw.exe":
        alt = os.path.join(os.path.dirname(exe), "python.exe")
        if os.path.exists(alt):
            return alt
    return exe


def pip_install(packages, run=subprocess.run):
    """Install packages into VEXOR's own Python. Returns (ok, last lines of output)."""
    if not packages:
        return True, ""
    flags = CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        r = run([console_python(), "-m", "pip", "install", *packages],
                capture_output=True, text=True, timeout=600, creationflags=flags)
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    importlib.invalidate_caches()  # so the new package can be imported straight away
    tail = "\n".join(((r.stdout or "") + (r.stderr or "")).strip().splitlines()[-3:])
    return r.returncode == 0, tail


def has_model(url, model, opener=urllib.request.urlopen):
    """True/False if Ollama answers, None if Ollama isn't reachable."""
    try:
        with opener(url.rstrip("/") + "/api/tags", timeout=5) as r:
            names = [m.get("name", "") for m in json.load(r).get("models", [])]
    except (urllib.error.URLError, OSError, ValueError):
        return None
    return any(n == model or n.startswith(model + ":") for n in names)


def pull_model(url, model, progress=None, opener=urllib.request.urlopen):
    """Download a model through Ollama's API (can take a few minutes). Returns True on success.

    progress(done, total) is called with bytes of the biggest part, at most about once per percent."""
    body = json.dumps({"model": model, "stream": True}).encode()
    req = urllib.request.Request(url.rstrip("/") + "/api/pull", data=body,
                                 headers={"Content-Type": "application/json"})
    status, shown = None, None
    try:
        with opener(req, timeout=1800) as r:
            for line in r:
                if not line.strip():
                    continue
                step = json.loads(line)
                status = step.get("status")
                done, total = step.get("completed", 0), step.get("total", 0)
                if progress and total > 50_000_000 and (percent := int(done * 100 / total)) != shown:
                    shown = percent
                    progress(done, total)
        return status == "success"
    except (urllib.error.URLError, OSError, ValueError):
        return False
