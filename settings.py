"""VEXOR's settings (config.json) and the instructions given to the AI brain."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(HERE, "config.json")
DEFAULT_CONFIG = {
    "assistant_name": "VEXOR",
    "your_name": "",
    "model": "llama3.2",
    "speak_replies": True,
    "voice_rate": 185,
    "keep_alive": "30m",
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
        f"You are {cfg['assistant_name']}, a friendly, sharp personal AI assistant running on "
        f"{who}'s Windows PC. Address them as {who}. Keep answers short and clear (2-5 sentences) "
        "unless asked for detail, because replies may be read aloud. "
        f"{who} is new to GitHub and coding: explain git and GitHub simply, step by step, "
        "mentioning the matching GitHub Desktop button when relevant. "
        "If you are not sure of something, say so honestly instead of guessing."
    )
