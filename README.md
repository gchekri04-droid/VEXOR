# VEXOR — your personal desktop assistant

[![tests](https://github.com/gchekri04-droid/VEXOR/actions/workflows/tests.yml/badge.svg)](https://github.com/gchekri04-droid/VEXOR/actions/workflows/tests.yml)

VEXOR is a free assistant for Windows that
chats, talks back, controls your PC, and helps you learn GitHub.

## Install the app (new, easiest)
1. Go to **[Releases](https://github.com/gchekri04-droid/VEXOR/releases)** and download **VEXOR-Setup-x.y.z.exe**.
2. Run it. It installs for you only, no admin rights and no Python needed, and adds VEXOR to the Start menu and desktop.
3. Leave **Install Ollama** ticked if you don't have it yet: it's VEXOR's free AI brain.
4. Open VEXOR. The first time, it starts its brain by itself and downloads the AI model (about 2 GB, one time).
   If Ollama is missing, say **install ollama** and VEXOR installs it for you.

The app isn't code-signed yet, so Windows may say "Windows protected your PC" (click **More info → Run anyway** only
if you downloaded it from the Releases page). If Smart App Control blocks it, keep Smart App Control on and use the
from-source install below instead. Your notes, reminders and settings live in `%LOCALAPPDATA%\VEXOR`.

## Install from source (one time)
1. Unzip this folder somewhere permanent, e.g. `Documents\VEXOR`.
2. Double-click **Setup-VEXOR.bat**. If Windows shows "Windows protected your PC",
   click **More info → Run anyway** (it's a plain-text script; you can open it in Notepad to read it first).
3. If it installs Python or Ollama, it will ask you to **close the window and run Setup again** — do that.
4. Wait for the AI model download (about 2 GB). When it says **Done**, a **VEXOR** icon is on your desktop.

## Starter Kit (optional, recommended)
Double-click **Starter-Kit.bat** to install the best free beginner tools — Git, VS Code,
GitHub CLI, PowerToys, LocalSend — download a practice repo to `Documents\GitHub`,
and open the best learning pages. In VEXOR, type **learn** to see the learning path.

## Use
- Double-click **VEXOR** on your desktop. The first time, it asks your name.
- Type and press Enter, or press **Talk** (or Ctrl+Space) and speak. Shift+Enter makes a new line.
- **Menu** (or Ctrl+K, or `/` in the empty box) has everything else: type a few letters and press Enter.
- **Stop** (or Esc) stops an answer and the voice. The Up arrow brings back your last question.
- Sums and unit conversions are instant and exact: `17 * 23`, `15% of 80`, `6 bar in psi`, `80 C to F`.
- Say **help** to see instant commands: open apps/websites/folders, search, time, lock PC.
- **Commit message**: pick a repo folder and VEXOR writes a commit message from your changes
  and copies it — paste it into GitHub Desktop's Summary box.
- **Read answers aloud** in the menu switches the voice on or off.
- Say **brief** for today's date, reminders and latest notes.

The screen shows one question, one answer and one box. The first sentence of an answer is large, the details are below
it, and earlier answers are above: scroll up. Behind the words is a cloud of green and gold dust that behaves like the
four elements: air while VEXOR waits, water while it listens, all four in one ring while it thinks, and fire when a
reminder is due. **Moving background** in the menu stops it. On a PC without a graphics card it stands still by itself,
because the AI brain needs the processor.

**Breathe** in the menu (or type `breathe`) is one calm minute: in while the dust opens, out while it closes. It only
starts when you ask, Stop ends it, and it isn't medical help. If someone writes that they are in danger, VEXOR answers
with fixed words that point to real people and free helplines; that answer never comes from the AI model. It
recognises common phrases only, in English.

The window is a page shown by Microsoft Edge (or Chrome) without tabs or an address bar. VEXOR itself serves the page,
only to this PC and only with a secret key made at each start. The page loads nothing from the internet.

## Ask my documents
VEXOR can answer questions from your own files and show where each answer came from.
1. Press **Add documents** in the menu (it opens `Documents\VEXOR Docs`) and drop in PDFs, Word files (.docx) or notes (.txt, .md).
2. Press **Ask my documents** in the menu, then ask anything, e.g. *"What torque does the capper manual give?"*
3. VEXOR answers only from your files and lists the sources: *[1] capper-manual.pdf, page 2*.
   If the answer isn't in your files, it says so instead of guessing.

For a single question without switching modes, type `docs: your question`. Say `update docs` after changing files
(VEXOR also checks for changes before every docs question, and only re-reads files that changed).

How it works: VEXOR splits your files into short passages and uses a small local model
(`nomic-embed-text`, installed by Setup) to find the passages closest in *meaning* to your question.
Without that model it falls back to keyword search. Your files never leave your PC.

**Sets itself up:** the first time VEXOR starts, it installs the PDF reader and downloads the search model
in the background if they are missing, so you never need to type commands. (On PCs with Windows Smart App
Control, Word .docx reading may be blocked; PDFs, .txt and .md still work.)
Answers can still be wrong, so check the cited page for anything important.
Only add documents you're allowed to keep on this PC, and keep confidential work files out of it.

## Memory
VEXOR can remember facts you tell it and use them in later chats.
- `remember that my favourite language is Python` saves a note.
- `what do you remember` (or **My notes** in the menu) lists your notes with numbers.
- `forget 3` removes note 3; `forget python` removes notes that match those words.
- `forget everything` asks you to type `yes, forget everything` before it clears all notes.

Notes are saved only on your PC in `memory.json` (next to VEXOR, not uploaded to GitHub).
VEXOR refuses to store anything that looks like a password, PIN, token, card code or long number,
so keep secrets out of it. When you chat, only the notes related to your question are given to the model.

## Reminders and timers
- `timer 10 minutes` or `timer 25 min pomodoro` (a label is optional).
- `remind me in 20 minutes to stretch`, `remind me at 3:30 pm to call back`, `remind me tomorrow at 9 to check backups`.
  "At 5" means the next 5 o'clock, so in the afternoon it's 5 pm today. Up to 30 days ahead.
- `reminders` (or **Reminders** in the menu) lists what's waiting; `cancel reminder 2`; `cancel all reminders`.

When one is due, VEXOR beeps, pops its window to the front and shows (and speaks, if reading aloud is on) the reminder.
VEXOR has to be open for it to ring. Reminders are saved in `reminders.json` on your PC, so they survive a restart;
any that came due while VEXOR was closed are listed as missed when you open it again.

**So reminders ring even when you're not using VEXOR:**
- If you close VEXOR while reminders are waiting, it asks whether to keep running in the background. Choose **Yes** and VEXOR
  opens again when a reminder is due.
- Say `start with windows` and VEXOR starts quietly in the background each time you sign in to Windows.
  Open it from your desktop as usual.
  This only adds a small `VEXOR.vbs` file to your own Startup folder; say `don't start with windows` to remove it.

## Customise
Edit `config.json` in Notepad:
- `assistant_name` — rename your assistant
- `model` — a different Ollama model (download it first with `ollama pull <name>`)
- `voice_rate` — speaking speed
- `docs_folder` — the folder "Ask my docs" reads (default `Documents\VEXOR Docs`)
- `keep_alive` — how long the AI model stays loaded after your last question (default `30m`).
  VEXOR loads the model as soon as it starts, so your first answer is fast. Use `-1` to keep it loaded until Ollama closes.
- `context_size` — how much text the model can see at once (default `4096`). Bigger needs more memory and is slower

## Good to know
- The AI brain (Ollama) runs on your own PC: free, private, works offline. Answers can be
  wrong sometimes, and it's slower on older PCs.
- **Speed test** (in the menu) shows how fast the AI brain is on your PC and copies the result.
  `use model <name>` downloads and switches to another Ollama model, for example `use model gemma4:e4b`.
- With reading aloud on, VEXOR starts talking after the first sentence instead of waiting for the whole answer.
- Voice *listening* uses Google's free speech service, so it needs internet.
  Voice *speaking* works offline.

## About
Built by Chekri Gadhiraju as a first software project while learning Python, Git and local AI.
Portfolio: https://gchekri04-droid.github.io
