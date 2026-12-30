"""Tests for brain.py speed features, using a tiny fake Ollama server (no real model needed)."""
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from brain import Brain  # noqa: E402

SEEN = []


class FakeOllama(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN.append((self.path, body))
        self.send_response(200)
        self.end_headers()
        if self.path == "/api/show":
            caps = ["completion"] + (["thinking"] if body["model"].startswith("qwen3.5") else [])
            self.wfile.write(json.dumps({"capabilities": caps}).encode())
        elif self.path == "/api/chat":
            if not body["stream"]:
                time.sleep(0.2)  # pretend loading the model takes time
            for piece in ["Hello", " there"]:
                self.wfile.write(json.dumps({"message": {"content": piece}}).encode() + b"\n")
            self.wfile.write(json.dumps({"done": True, "eval_count": 20, "eval_duration": 2e9}).encode() + b"\n")


def start_server():
    srv = HTTPServer(("127.0.0.1", 0), FakeOllama)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def chats():
    return [body for path, body in SEEN if path == "/api/chat"]


def test_warm_up_loads_the_model_and_the_instructions():
    SEEN.clear()
    srv, url = start_server()
    b = Brain("llama3.2", "sys", url=url, keep_alive="30m")
    secs = b.warm_up()
    "".join(b.chat_stream("What is OPC UA?"))
    srv.shutdown()
    warm, _, chat = chats()
    assert warm["messages"][0] == chat["messages"][0] == {"role": "system", "content": "sys"}
    assert warm["keep_alive"] == "30m" and warm["options"]["num_predict"] == 4
    assert warm["options"]["num_ctx"] == chat["options"]["num_ctx"]  # a different size would load the model twice
    assert secs >= 0.2


def test_chat_sends_keep_alive_and_measures_speed():
    SEEN.clear()
    srv, url = start_server()
    b = Brain("llama3.2", "sys", url=url, keep_alive="30m")
    reply = "".join(b.chat_stream("What is OPC UA?"))
    srv.shutdown()
    assert chats()[0]["keep_alive"] == "30m"
    assert "think" not in chats()[0]
    assert reply == "Hello there"
    assert b.last_first_words is not None and b.last_first_words >= 0
    assert b.last_speed == 10
    assert b.history[-1] == {"role": "assistant", "content": "Hello there"}


def test_thinking_is_switched_off_for_models_that_think():
    SEEN.clear()
    srv, url = start_server()
    "".join(Brain("qwen3.5:4b", "sys", url=url).chat_stream("hi"))
    srv.shutdown()
    assert chats()[0]["think"] is False


def test_notes_go_with_the_question_but_are_not_kept():
    SEEN.clear()
    srv, url = start_server()
    b = Brain("llama3.2", "sys", url=url)
    "".join(b.chat_stream("when is standup?", notes="- standup is at 9:30"))
    srv.shutdown()
    assert "9:30" in chats()[0]["messages"][-1]["content"]
    assert b.history[0] == {"role": "user", "content": "when is standup?"}


def test_the_start_of_the_chat_stays_the_same_between_most_questions():
    """Ollama only skips re-reading text that is the same from the start."""
    SEEN.clear()
    srv, url = start_server()
    b = Brain("llama3.2", "sys", url=url)
    for i in range(30):
        "".join(b.chat_stream(f"question {i}"))
    srv.shutdown()
    sent = [c["messages"] for c in chats()]
    changed = sum(b[:len(a)] != a for a, b in zip(sent, sent[1:]))
    assert changed <= 5
    assert all(m[1]["role"] == "user" and len(m) <= 22 for m in sent)


def test_long_chats_fit_the_context():
    b = Brain("llama3.2", "sys", context=4096)
    for i in range(6):
        b.history += [{"role": "user", "content": "x" * 3000}, {"role": "assistant", "content": "y" * 3000}]
    b.history.append({"role": "user", "content": "last"})
    b._trim()
    assert b.history[-1]["content"] == "last" and b.history[0]["role"] == "user"
    assert sum(len(m["content"]) for m in b.history) / 4 < 4096 - 1024


def test_stop_keeps_what_was_written():
    srv, url = start_server()
    b = Brain("llama3.2", "sys", url=url)
    out = []
    for piece in b.chat_stream("hi"):
        out.append(piece)
        b.stop()
    srv.shutdown()
    assert out == ["Hello"] and b.history[-1]["content"] == "Hello"


def test_status_wants_the_exact_model():
    b = Brain("llama3.2", "sys")
    b.installed_models = lambda: ["llama3.2:1b"]
    assert not b.status()[0]
    b.installed_models = lambda: ["llama3.2:latest"]
    assert b.status()[0]
