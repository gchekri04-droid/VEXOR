"""Get VEXOR's AI brain (Ollama + the chat model) ready, so the installed app works without typing commands.

- If Ollama is installed but not running, start it quietly in the background.
- If the chat model is missing, download it (about 2 GB, one time).
- If Ollama is not installed, VEXOR says so, and "install ollama" installs it with winget, in a window
  you can see, only when you ask for it.
"""
import os
import shutil
import subprocess
import time
import webbrowser

CREATE_NO_WINDOW = 0x08000000
DETACHED_PROCESS = 0x00000008
DOWNLOAD_PAGE = "https://ollama.com/download"
INSTALL_WORDS = {"install ollama", "install my brain", "install the brain", "set up ollama", "setup ollama"}
WINGET_ARGS = ["install", "--id", "Ollama.Ollama", "-e", "--accept-package-agreements",
               "--accept-source-agreements"]


def find_ollama(which=shutil.which, env=os.environ, exists=os.path.isfile):
    """Path to ollama(.exe), or None if it isn't installed."""
    found = which("ollama")
    if found:
        return found
    local = env.get("LOCALAPPDATA")
    if local:
        guess = os.path.join(local, "Programs", "Ollama", "ollama.exe")  # Ollama's usual Windows install
        if exists(guess):
            return guess
    return None


def start_ollama(exe, popen=subprocess.Popen):
    """Start "ollama serve" in the background with no window. Returns True if it could be started."""
    flags = (CREATE_NO_WINDOW | DETACHED_PROCESS) if os.name == "nt" else 0
    try:
        popen([exe, "serve"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
              stderr=subprocess.DEVNULL, creationflags=flags)
        return True
    except OSError:
        return False


def wait_until_up(is_up, seconds=20, sleep=time.sleep):
    """Ask is_up() about once a second until it says yes or the time runs out."""
    for _ in range(max(1, int(seconds))):
        if is_up():
            return True
        sleep(1)
    return is_up()


def wants_install(text):
    return text.lower().strip(" .!?") in INSTALL_WORDS


def install_ollama(which=shutil.which, popen=subprocess.Popen):
    """Open a visible window that installs Ollama with winget. Returns a message for the user."""
    winget = which("winget")
    if not winget:
        return ("I can't find winget on this PC. Get Ollama for free from ollama.com, "
                "install it, then click Reconnect.")
    try:
        # A normal console window, so you can see what is being installed and say yes if Windows asks.
        popen([winget, *WINGET_ARGS], creationflags=0x00000010 if os.name == "nt" else 0)  # CREATE_NEW_CONSOLE
    except OSError as e:
        return f"I couldn't start the installer ({e}). Get Ollama from ollama.com instead."
    return ("Installing Ollama in a new window. When it says it's done, click Reconnect and I'll download "
            "my AI brain (about 2 GB, one time).")


def open_ollama_page(opener=webbrowser.open):
    """Microsoft Store version: Ollama is installed from its own website, not by VEXOR."""
    opener(DOWNLOAD_PAGE)
    return ("I've opened Ollama's download page. Install it, then click Reconnect and I'll download "
            "my AI brain (about 2 GB, one time).")


NOT_INSTALLED = ("I need the free Ollama app as my AI brain, and it isn't installed yet. "
                 "Say \"install ollama\" and I'll help you get it, or get it from ollama.com. "
                 "My instant commands work in the meantime.")
