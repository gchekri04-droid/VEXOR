"""Start VEXOR when you sign in to Windows, so reminders can ring even if you forgot to open it.

"start with windows"  -> puts a small VEXOR.vbs in your Startup folder that runs Start-VEXOR.bat
                         (or VEXOR.exe in the installed app)
                         hidden, with --minimized (VEXOR opens in the taskbar, quietly).
"don't start with windows" -> removes that file.

Nothing is installed and no settings outside your own Startup folder are touched.

The Microsoft Store version can't write to the Startup folder, so there both commands open Windows'
own Startup apps page, where VEXOR has an on/off switch.
"""
import ntpath
import os
import re

FILE_NAME = "VEXOR.vbs"
TURN_ON = {"start with windows", "start vexor with windows", "open at startup", "start at login",
           "start on startup", "autostart on", "run at startup", "launch at startup"}
TURN_OFF = {"don't start with windows", "do not start with windows", "stop starting with windows",
            "autostart off", "don't open at startup", "do not open at startup", "remove from startup"}

STATUS = {"do you start with windows", "autostart", "startup status"}


def startup_dir():
    """The current user's Startup folder (Windows), or None if there isn't one."""
    appdata = os.environ.get("APPDATA")
    if not appdata:
        return None
    return os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs", "Startup")


def file_path():
    d = startup_dir()
    return os.path.join(d, FILE_NAME) if d else None


def is_enabled():
    p = file_path()
    return bool(p and os.path.isfile(p))


def script_for(vexor_dir, exe=None):
    """exe: the installed VEXOR.exe; without it, the Start-VEXOR.bat next to the code is used."""
    bat = exe or ntpath.join(vexor_dir, "Start-VEXOR.bat")  # always a Windows path
    # In VBScript a quote inside a string is written twice: """C:\path\Start-VEXOR.bat"" --minimized"
    # Run(..., 0, False): 0 = hidden window, False = don't wait.
    return ('Set shell = CreateObject("WScript.Shell")\r\n'
            f'shell.Run """{bat}"" --minimized", 0, False\r\n')


def enable(vexor_dir, exe=None):
    p = file_path()
    if not p:
        return "Start with Windows only works on Windows."
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as f:  # keep the \r\n exactly as written
        f.write(script_for(vexor_dir, exe))
    return ("Done. VEXOR will open quietly in the taskbar when you sign in to Windows, so reminders can ring. "
            "Say \"don't start with windows\" to undo.")


def disable():
    p = file_path()
    if p and os.path.isfile(p):
        os.remove(p)
        return "OK, VEXOR won't start with Windows any more."
    return "VEXOR isn't set to start with Windows."


def open_startup_settings(opener=None):
    (opener or os.startfile)("ms-settings:startupapps")
    return ("I've opened Windows' Startup apps page. Find VEXOR there and switch it on to start with Windows, "
            "or off to stop.")


def handle(text, vexor_dir, exe=None, store=False, opener=None):
    low = re.sub(r"\s+", " ", text.lower().replace("’", "'")).strip(" .!?")
    if store and low in TURN_ON | TURN_OFF | STATUS:
        return open_startup_settings(opener)
    if low in TURN_ON:
        return enable(vexor_dir, exe)
    if low in TURN_OFF:
        return disable()
    if low in STATUS:
        return "Yes, VEXOR starts with Windows." if is_enabled() else \
            'No. Say "start with windows" to turn it on.'
    return None
