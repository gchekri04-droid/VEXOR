"""VEXOR's brain: talks to a free local AI model through Ollama (https://ollama.com).

Ollama runs on your own PC, so there is no API key and no cost per message.

What keeps it fast:
- 127.0.0.1, not "localhost": Windows tries the IPv6 address of "localhost" first, where Ollama isn't listening.
- The instructions and the chat so far are sent unchanged each time. Ollama remembers text it has already read and
  only reads what is new, so anything that changes per question goes next to the question.
- The same context size on every request. A different one makes Ollama load the model again.
"""
import json
import threading
import time
import urllib.error
import urllib.request

OLLAMA_URL = "http://127.0.0.1:11434"
MAX_HISTORY = 20  # messages kept in memory so replies stay fast
KEEP_ALIVE = "30m"  # how long Ollama keeps the model in memory after the last request
CONTEXT = 4096  # tokens the model can see at once (Ollama's own default on most PCs)
ROOM_FOR_ANSWER = 1024  # tokens of CONTEXT kept free for the reply


def _tokens(text):
    return len(text) // 4 + 4  # rough: about 4 letters per token in English


class NoAnswer(Exception):
    """There is nothing to ask the model. The message is shown instead of an answer."""


class Brain:
    def __init__(self, model, system_prompt, url=OLLAMA_URL, keep_alive=KEEP_ALIVE, context=CONTEXT):
        self.model = model
        self.url = url.rstrip("/")
        self.system_prompt = system_prompt
        self.keep_alive = keep_alive
        self.context = context
        self.history = []
        self.last_first_words = None  # seconds until the first words of the last answer
        self.last_speed = None  # tokens per second of the last answer
        self.last_wait = ""  # what Ollama spent the wait on, for the log
        self._thinks = {}  # model name -> True if it is a "thinking" model
        self._stop = threading.Event()

    # ---------- speed ----------
    def warm_up(self):
        """Load the model and let it read VEXOR's instructions now, so the first question doesn't wait for either.

        Returns the seconds it took."""
        start = time.monotonic()
        # Two short questions that each write a few words: a graphics card also has first-time work to do for reading
        # on from text it already knows and for writing, not only for loading.
        for question in ("Hi", "Say hello in a few words."):
            body = self._body([{"role": "system", "content": self.system_prompt}, {"role": "user", "content": question}])
            body["stream"] = False
            body["options"]["num_predict"] = 4
            with self._post("/api/chat", body) as r:
                r.read()
        return time.monotonic() - start

    def start(self):
        """Call before a new question: forgets an earlier stop()."""
        self._stop.clear()

    def stop(self):
        """Stop the answer that is being written. What was written so far is kept."""
        self._stop.set()

    @property
    def stopped(self):
        return self._stop.is_set()

    def _is_thinking_model(self):
        """Models such as qwen3.5 think silently before they answer, which is slow. VEXOR turns that off."""
        if self.model not in self._thinks:
            try:
                with self._post("/api/show", {"model": self.model}, timeout=10) as r:
                    self._thinks[self.model] = "thinking" in json.load(r).get("capabilities", [])
            except (urllib.error.URLError, OSError, ValueError):
                return False  # ask again next time
        return self._thinks[self.model]

    def running(self):
        """How the model is loaded: {"size": bytes, "gpu": share on the graphics card, 0 to 1}, or None."""
        try:
            with urllib.request.urlopen(self.url + "/api/ps", timeout=3) as r:
                models = json.load(r).get("models", [])
        except (urllib.error.URLError, OSError, ValueError):
            return None
        for m in models:
            if m.get("name", "") in (self.model, self.model + ":latest") and m.get("size"):
                return {"size": m["size"], "gpu": m.get("size_vram", 0) / m["size"]}
        return None

    # ---------- status ----------
    def installed_models(self):
        """Return the list of model names Ollama has downloaded, or None if Ollama is not running."""
        try:
            with urllib.request.urlopen(self.url + "/api/tags", timeout=3) as r:
                data = json.load(r)
            return [m.get("name", "") for m in data.get("models", [])]
        except (urllib.error.URLError, OSError, ValueError):
            return None

    def status(self):
        """Returns (ok, message) describing whether the brain is ready."""
        models = self.installed_models()
        if models is None:
            return False, "Ollama is not running. Start the Ollama app, then click 'Reconnect'."
        want = self.model if ":" in self.model else self.model + ":latest"
        if want not in models:
            return False, f"Model '{self.model}' not downloaded. Run:  ollama pull {self.model}"
        return True, f"Brain online ({self.model})"

    # ---------- chat ----------
    def reset(self):
        self.history = []

    def _trim(self, extra=0):
        """Forget the oldest messages when the chat gets too long for the model.

        About half goes at once. Dropping one message per question would change the start of the chat every time,
        and the brain would have to read all of it again before each answer."""
        room = self.context - ROOM_FOR_ANSWER - _tokens(self.system_prompt) - extra
        if len(self.history) <= MAX_HISTORY and sum(_tokens(m["content"]) for m in self.history) <= room:
            return
        keep, used = [], 0
        for m in reversed(self.history):
            used += _tokens(m["content"])
            if keep and (len(keep) >= MAX_HISTORY // 2 or used > room // 2):
                break
            keep.append(m)
        keep.reverse()
        while len(keep) > 1 and keep[0]["role"] != "user":  # a chat starts with a question
            keep.pop(0)
        self.history = keep

    def chat_stream(self, user_text, notes=""):
        """Yield the reply piece by piece as the model writes it. `notes` is shown to the model with this
        question only and isn't kept in the chat."""
        self.history.append({"role": "user", "content": user_text})
        self._trim(_tokens(notes) if notes else 0)
        messages = [{"role": "system", "content": self.system_prompt}] + self.history
        if notes:
            messages[-1] = {"role": "user", "content": f"{user_text}\n\n({notes.strip()})"}
        reply = []
        for piece in self._timed(messages):
            reply.append(piece)
            yield piece
        if reply:
            self.history.append({"role": "assistant", "content": "".join(reply)})
        else:  # stopped before the first word
            self.history.pop()

    def ask_once(self, prompt):
        """One-off question that is not stored in the conversation history."""
        return "".join(self.ask_stream(prompt)).strip()

    def ask_stream(self, prompt):
        """Stream a one-off answer that is not stored in the conversation history."""
        yield from self._timed([{"role": "system", "content": self.system_prompt},
                                {"role": "user", "content": prompt}])

    def _timed(self, messages):
        start = time.monotonic()
        self.last_first_words = self.last_speed = None
        for piece in self._stream(messages):
            if self.last_first_words is None:
                self.last_first_words = time.monotonic() - start
            yield piece

    # ---------- talking to Ollama ----------
    def _post(self, path, body, timeout=300):
        req = urllib.request.Request(self.url + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        return urllib.request.urlopen(req, timeout=timeout)

    def _body(self, messages):
        body = {"model": self.model, "messages": messages, "stream": True, "keep_alive": self.keep_alive,
                "options": {"num_ctx": self.context}}
        if self._is_thinking_model():
            body["think"] = False
        return body

    def _stream(self, messages):
        if self._stop.is_set():
            return
        with self._post("/api/chat", self._body(messages)) as r:
            for line in r:
                if self._stop.is_set():
                    break  # closing the connection makes Ollama stop writing
                line = line.strip()
                if not line:
                    continue
                chunk = json.loads(line)
                if "error" in chunk:
                    raise RuntimeError(chunk["error"])
                piece = chunk.get("message", {}).get("content", "")
                if piece:
                    yield piece
                if chunk.get("done"):
                    self.last_wait = (f"loading {chunk.get('load_duration', 0) / 1e9:.1f} s, reading "
                                      f"{chunk.get('prompt_eval_count', 0)} tokens "
                                      f"{chunk.get('prompt_eval_duration', 0) / 1e9:.1f} s")
                    if chunk.get("eval_duration"):
                        self.last_speed = chunk.get("eval_count", 0) / (chunk["eval_duration"] / 1e9)
                    break
