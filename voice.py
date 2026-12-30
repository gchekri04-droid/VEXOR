"""VEXOR's voice.

Speaking: on Windows, uses the built-in Windows speech engine (System.Speech) in a separate PowerShell
process, so it can never block VEXOR's window. The process stays open between sentences, because starting it
takes a moment each time. Elsewhere, falls back to pyttsx3.
Listening: SpeechRecognition (Google's free web speech service, needs internet).

Both are optional: if they aren't installed, VEXOR still works by typing.
"""
import queue
import re
import subprocess
import sys
import threading

IS_WINDOWS = sys.platform.startswith("win")
NO_WINDOW = 0x08000000
STOP_LINE = "<<stop>>"  # sent to the speech process to silence it

SENTENCE_END = re.compile(r"(?<!\b[ei]\.[ge]\.)(?<=[.!?:])[\"')\]]*\s+|\n+")
MIN_SENTENCE = 12  # shorter pieces ("1.", "e.g.") are spoken together with what follows


def clean_for_speech(text):
    """Leave out what shouldn't be read aloud: code blocks, markdown signs, [1] citations, link addresses."""
    text = re.sub(r"```.*?(```|$)", " ", text, flags=re.S)
    text = re.sub(r"\[([^\]]+)\]\(https?://[^)]*\)", r"\1", text)
    text = re.sub(r"\[\d+\]", "", text)
    text = re.sub(r"^\s*(#+|[-*•])\s+", "", text, flags=re.M)
    text = re.sub(r"\*\*|__|`", "", text)
    return re.sub(r"\s+", " ", text).strip()


class Sentences:
    """Cuts an answer into sentences while it is still being written, so VEXOR can start talking early."""

    def __init__(self):
        self.text = ""

    def feed(self, piece):
        """Add new text; return the sentences that are now complete."""
        self.text += piece
        out = []
        if self.text.count("```") % 2:  # inside a code block: wait until it ends
            return out
        start = 0
        for m in SENTENCE_END.finditer(self.text):
            if m.end() - start < MIN_SENTENCE or m.end() == len(self.text) and "\n" not in m.group():
                continue
            out.append(self.text[start:m.end()])
            start = m.end()
        self.text = self.text[start:]
        return out

    def rest(self):
        last, self.text = self.text, ""
        return last


def speech_script(rate, setup=""):
    """PowerShell that speaks every line it is sent, until its input is closed."""
    return ("$ErrorActionPreference = 'Stop'; "
            "[Console]::InputEncoding = [Text.Encoding]::UTF8; "
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"$s.Rate = {rate}; {setup}"
            "while ($null -ne ($l = [Console]::In.ReadLine())) { "
            f"if ($l -eq '{STOP_LINE}') {{ $s.SpeakAsyncCancelAll() }} else {{ [void]$s.SpeakAsync($l) }} }}")


class Voice:
    def __init__(self, rate=185):
        self.rate = rate
        self._tts = None  # pyttsx3, loaded on first use (not needed on Windows)
        self.can_speak = True
        self.can_listen = False
        self.listen_error = "Still getting the microphone ready. Try again in a moment."
        self._sr = None
        self._proc = None
        self._lock = threading.Lock()
        self._q = queue.Queue()
        threading.Thread(target=self._speaker_loop, daemon=True).start()
        threading.Thread(target=self._find_microphone, daemon=True).start()

    def _find_microphone(self):
        """In the background: looking for audio devices can take seconds and would hold up the window."""
        try:
            import speech_recognition
        except Exception:
            self.listen_error = "SpeechRecognition not installed"
            return
        try:
            speech_recognition.Microphone.list_microphone_names()  # needs PyAudio
        except Exception as e:
            self.listen_error = f"Microphone unavailable ({e.__class__.__name__}). Is PyAudio installed?"
            return
        self._sr = speech_recognition
        self.can_listen = True

    # ---------- speaking ----------
    def warm_up(self):
        """Start the speech process now, so the first words aren't late."""
        if IS_WINDOWS:
            self._q.put("")

    def speak(self, text):
        text = clean_for_speech(text)
        if self.can_speak and text:
            self._q.put(text)

    def hush(self):
        """Stop talking now and forget what was still to be said."""
        try:
            while True:
                self._q.get_nowait()
        except queue.Empty:
            pass
        if IS_WINDOWS:
            with self._lock:
                if self._proc and self._proc.poll() is None:
                    self._send(STOP_LINE)

    def _speaker_loop(self):
        while True:
            text = self._q.get()
            try:
                if IS_WINDOWS:
                    self._speak_windows(text)
                elif text:
                    self._speak_elsewhere(text)
            except Exception:
                pass

    def _speak_elsewhere(self, text):
        import pyttsx3
        engine = pyttsx3.init()
        engine.setProperty("rate", self.rate)
        engine.say(text)
        engine.runAndWait()
        engine.stop()

    def _windows_rate(self):
        # Map words-per-minute to the Windows speech rate scale (-10 .. 10, 0 = normal).
        return max(-10, min(10, round((self.rate - 170) / 15)))

    def _send(self, line):
        self._proc.stdin.write((line + "\r\n").encode("utf-8"))
        self._proc.stdin.flush()

    def _speak_windows(self, text, setup=""):
        with self._lock:
            if self._proc is None or self._proc.poll() is not None:
                self._proc = subprocess.Popen(
                    ["powershell", "-NoProfile", "-NonInteractive", "-Command",
                     speech_script(self._windows_rate(), setup)],
                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=NO_WINDOW)
            if text:
                self._send(text)

    def close(self):
        """Close the speech process with VEXOR."""
        self.can_speak = False
        self.hush()
        with self._lock:
            if self._proc and self._proc.poll() is None:
                try:
                    self._proc.stdin.close()
                except OSError:
                    pass

    # ---------- listening ----------
    def listen(self, timeout=6, phrase_limit=15):
        """Record from the microphone and return (text, error)."""
        if not self.can_listen:
            return None, self.listen_error
        sr = self._sr
        r = sr.Recognizer()
        try:
            with sr.Microphone() as source:
                r.adjust_for_ambient_noise(source, duration=0.5)
                audio = r.listen(source, timeout=timeout, phrase_time_limit=phrase_limit)
            return r.recognize_google(audio), None
        except sr.WaitTimeoutError:
            return None, "I didn't hear anything."
        except sr.UnknownValueError:
            return None, "Sorry, I couldn't understand that."
        except sr.RequestError:
            return None, "Speech service unreachable — check your internet."
        except Exception as e:
            return None, f"Microphone error: {e}"
