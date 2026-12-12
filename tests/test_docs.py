"""Tests for 'Ask my documents' (docs.py), with a tiny fake Ollama embedding server."""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import docs  # noqa: E402

TOPICS = ["pump", "valve", "oven"]


def fake_vec(text):
    """Pretend embedding: how often each topic word appears."""
    t = text.lower()
    return [float(t.count(w)) + 0.01 for w in TOPICS]


class FakeEmbed(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"embeddings": [fake_vec(x) for x in body["input"]]}).encode())


def server():
    s = HTTPServer(("127.0.0.1", 0), FakeEmbed)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s, f"http://127.0.0.1:{s.server_address[1]}"


def write(folder, name, text):
    with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
        f.write(text)


def test_chunks_cover_text_with_overlap():
    text = ". ".join(f"Sentence number {i} about nothing much" for i in range(100))
    parts = docs.chunk_text(text, size=300, overlap=50)
    assert len(parts) > 5 and all(len(p) <= 300 for p in parts)
    assert "Sentence number 0" in parts[0] and "Sentence number 99" in parts[-1]


def test_keyword_search_without_embedding_model(tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    write(folder, "pump.txt", "The pump seal must be replaced every 2000 running hours.")
    write(folder, "oven.md", "Oven temperature setpoint is 72 degrees for the drying step.")
    lib = docs.DocLibrary(str(folder), str(tmp_path / "idx.json"), ollama_url="http://127.0.0.1:9")  # nothing there
    assert lib.refresh()[:2] == (2, 2)
    assert lib.mode == "keyword"
    hits = lib.search("How often do I replace the pump seal?")
    assert hits[0][1]["file"] == "pump.txt"
    assert lib.search("zebra giraffe") == []


def test_meaning_search_and_incremental_refresh(tmp_path):
    srv, url = server()
    folder = tmp_path / "docs"
    folder.mkdir()
    write(folder, "a.txt", "pump pump pump notes")
    write(folder, "b.txt", "valve valve valve notes")
    idx = str(tmp_path / "idx.json")
    lib = docs.DocLibrary(str(folder), idx, ollama_url=url)
    lib.refresh()
    assert lib.mode == "meaning"
    assert lib.search("tell me about the valve")[0][1]["file"] == "b.txt"
    # a second library reuses the saved index, and only re-reads changed files
    lib2 = docs.DocLibrary(str(folder), idx, ollama_url=url)
    assert lib2.refresh()[2] == 0
    os.remove(folder / "a.txt")
    write(folder, "c.txt", "oven oven notes")
    files, _, changed = lib2.refresh()
    assert files == 2 and changed == 2
    assert {c["file"] for c in lib2.chunks} == {"b.txt", "c.txt"}
    srv.shutdown()


def test_prompt_and_sources_name_files_and_pages():
    hits = [(0.9, {"file": "manual.pdf", "page": 3, "text": "Torque is 5 Nm."}),
            (0.5, {"file": "notes.txt", "page": None, "text": "Check daily."})]
    p = docs.build_prompt("What torque?", hits)
    assert "[1] (manual.pdf, page 3)" in p and "ONLY" in p and "What torque?" in p
    assert docs.sources_text(hits) == "Sources:\n[1] manual.pdf, page 3\n[2] notes.txt"
    assert docs.sources_text(hits, "Torque is 5 Nm [1].") == "Sources:\n[1] manual.pdf, page 3"


def test_unreadable_file_is_reported_not_fatal(tmp_path, monkeypatch):
    folder = tmp_path / "docs"
    folder.mkdir()
    write(folder, "ok.txt", "pump notes")
    write(folder, "bad.pdf", "not really a pdf")
    lib = docs.DocLibrary(str(folder), str(tmp_path / "i.json"), ollama_url="http://127.0.0.1:9")
    files, _, _ = lib.refresh()
    assert files == 1 and lib.problems and lib.problems[0][0] == "bad.pdf"
