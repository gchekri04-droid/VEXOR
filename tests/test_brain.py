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
        if self.path == "/api/generate":
            time.sleep(0.2)  # pretend loading the model takes time
            self.wfile.write(json.dumps({"done": True}).encode() + b"\n")
        elif self.path == "/api/chat":
            for piece in ["Hello", " there"]:
                self.wfile.write(json.dumps({"message": {"content": piece}}).encode() + b"\n")
            self.wfile.write(json.dumps({"done": True}).encode() + b"\n")


def start_server():
    srv = HTTPServer(("127.0.0.1", 0), FakeOllama)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def test_warm_up_loads_model_with_keep_alive():
    SEEN.clear()
    srv, url = start_server()
    b = Brain("llama3.2", "sys", url=url, keep_alive="30m")
    secs = b.warm_up()
    srv.shutdown()
    path, body = SEEN[0]
    assert path == "/api/generate"
    assert body == {"model": "llama3.2", "prompt": "", "keep_alive": "30m"}
    assert secs >= 0.2


def test_chat_sends_keep_alive_and_measures_first_words():
    SEEN.clear()
    srv, url = start_server()
    b = Brain("llama3.2", "sys", url=url, keep_alive="30m")
    reply = "".join(b.chat_stream("What is OPC UA?"))
    srv.shutdown()
    path, body = SEEN[0]
    assert path == "/api/chat"
    assert body["keep_alive"] == "30m"
    assert reply == "Hello there"
    assert b.last_first_words is not None and b.last_first_words >= 0
    assert b.history[-1] == {"role": "assistant", "content": "Hello there"}
