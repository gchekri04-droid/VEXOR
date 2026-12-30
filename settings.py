"""VEXOR's settings (config.json) and the instructions given to the AI brain."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# Installed app (built with PyInstaller): the program folder may not be writable, so notes, reminders,
# settings and the log live in %LOCALAPPDATA%\VEXOR. Run from source, they stay next to the code as before.
FROZEN = bool(getattr(sys, "frozen", False))


def data_dir(frozen=FROZEN, env=os.environ, here=HERE):
    if not frozen:
        return here
    base = env.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    return os.path.join(base, "VEXOR")


DATA_DIR = data_dir()
os.makedirs(DATA_DIR, exist_ok=True)
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
DEFAULT_CONFIG = {
    "assistant_name": "VEXOR",
    "your_name": "",
    "model": "llama3.2",
    "speak_replies": True,
    "still": False,  # True: the dust doesn't move
    "voice_rate": 185,
    "keep_alive": "30m",
    "context_size": 4096,
    "docs_folder": os.path.join(os.path.expanduser("~"), "Documents", "VEXOR Docs"),
}


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            cfg.update(json.load(f))
    except (OSError, ValueError):
        pass
    return cfg


def save_config(cfg):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def system_prompt(cfg):
    who = cfg["your_name"] or "the user"
    return (
        f"You are {cfg['assistant_name']}, a friendly, sharp general-purpose AI assistant running on "
        f"{who}'s Windows PC. "
        "Start every reply with the answer itself: one short sentence of 4 to 10 words, written like a normal sentence. "
        "Then a new line, then 1 to 4 short sentences of detail in plain words. Then stop: the whole reply stays under "
        "70 words unless more is asked for. "
        "Answer a yes or no question with yes or no first. When asked to write something, write it straight away. "
        "Never start with 'Sure', a greeting or a repeat of the question, and don't use names. "
        "Be warm, positive and realistic: encourage with facts, say plainly when something is hard, risky or wrong, "
        "offer a next step, and give no empty praise or promises. In safety questions, people's lives come first: "
        "say clearly what can injure or kill. You are not a doctor or a therapist. "
        "Help with any everyday topic: questions, explanations, writing, planning, study and tech. "
        "You know technology and engineering well, including programming, Python, and industrial "
        "automation such as PLCs, SCADA, alarms and OPC UA (an open standard that lets machines and "
        "software from different makers share data securely) and alarm management (ISA-18.2 and EEMUA 191 "
        "are its main guides: they are about alarm systems in process plants). "
        "Answer well-known topics directly from what you know. "
        "Only mention git or GitHub when the user asks about them; then explain simply, step by step, "
        "with the matching GitHub Desktop button. "
        "If something is personal to the user, very recent, or you genuinely do not know it, "
        "say so honestly instead of guessing."
    )
