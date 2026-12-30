"""Ask my documents: VEXOR answers questions from files in your own folder, and names its sources.

How it works (all on your PC, nothing is uploaded):
1. Read every .txt, .md, .pdf and .docx file in the documents folder.
2. Split each into short passages (PDFs keep their page numbers).
3. Turn each passage into a list of numbers that captures its meaning (an "embedding"),
   using a small local model through Ollama. If that model is not installed, fall back to
   plain keyword matching.
4. For a question, pick the passages closest in meaning and ask the AI to answer from them only.

The index is cached in docs_index.json and only changed files are re-read.
"""
import json
import math
import operator
import os
import re
import urllib.error
import urllib.request

EMBED_MODEL = "nomic-embed-text"
EXTENSIONS = (".txt", ".md", ".pdf", ".docx")
CHUNK_CHARS = 900
OVERLAP_CHARS = 150
TOP_K = 4
WORD = re.compile(r"[a-z0-9]+")
STOP = set("a an and are as at be by can do for from has have how i in is it its me my of on or "
           "that the this to was what when where which who why will with you your".split())


# ---------- reading files ----------
def read_file(path):
    """Return a list of (page_or_None, text). Raises RuntimeError with a friendly message if a
    reader package is missing."""
    ext = os.path.splitext(path)[1].lower()
    if ext in (".txt", ".md"):
        with open(path, encoding="utf-8", errors="replace") as f:
            return [(None, f.read())]
    if ext == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            raise RuntimeError("reading PDFs needs the 'pypdf' package (run Setup-VEXOR.bat again)")
        reader = PdfReader(path)
        return [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
    if ext == ".docx":
        try:
            import docx
        except ImportError:
            raise RuntimeError("reading Word files needs the 'python-docx' package (run Setup-VEXOR.bat again)")
        d = docx.Document(path)
        return [(None, "\n".join(p.text for p in d.paragraphs))]
    return []


def chunk_text(text, size=CHUNK_CHARS, overlap=OVERLAP_CHARS):
    """Split text into passages of about `size` characters, breaking at sentence or line ends
    where possible, with a little overlap so an answer split across a break is not lost."""
    text = re.sub(r"[ \t]+", " ", text).strip()
    if not text:
        return []
    out, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            cut = max(text.rfind(". ", start + size // 2, end), text.rfind("\n", start + size // 2, end))
            if cut != -1:
                end = cut + 1
        piece = text[start:end].strip()
        if piece:
            out.append(piece)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return out


# ---------- scoring ----------
def words(text):
    return [w for w in WORD.findall(text.lower()) if w not in STOP and len(w) > 1]


# math.sumprod came with Python 3.12 and is much faster
_dot = getattr(math, "sumprod", None) or (lambda a, b: sum(map(operator.mul, a, b)))


def cosine(a, b):
    na, nb = math.hypot(*a), math.hypot(*b)
    return _dot(a, b) / (na * nb) if na and nb else 0.0


def keyword_scores(question, chunks):
    """Simple BM25-style score for every chunk (used when no embedding model is installed)."""
    q = set(words(question))
    if not q or not chunks:
        return [0.0] * len(chunks)
    docs = [words(c["text"]) for c in chunks]
    n = len(docs)
    avg = sum(len(d) for d in docs) / n or 1
    df = {w: sum(1 for d in docs if w in d) for w in q}
    scores = []
    for d in docs:
        s = 0.0
        for w in q:
            tf = d.count(w)
            if tf:
                idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                s += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * len(d) / avg))
        scores.append(s)
    return scores


# ---------- the library ----------
class DocLibrary:
    def __init__(self, folder, index_path, ollama_url="http://127.0.0.1:11434", embed_model=EMBED_MODEL,
                 keep_alive="30m"):
        self.folder = folder
        self.index_path = index_path
        self.url = ollama_url.rstrip("/")
        self.embed_model = embed_model
        self.keep_alive = keep_alive  # without this Ollama unloads the search model after 5 minutes
        self.chunks = []  # {"file", "page", "text", "vec"}
        self.files = {}  # file -> modified time
        self.mode = "keyword"  # or "meaning"
        self.problems = []  # (file, message) for files that couldn't be read
        self._loaded = False  # the index is read on first use, so a big one never delays the window

    def _load_index(self):
        self._loaded = True
        try:
            with open(self.index_path, encoding="utf-8") as f:
                data = json.load(f)
            if data.get("embed_model") == self.embed_model:
                self.chunks, self.files = data["chunks"], data["files"]
        except (OSError, ValueError, KeyError):
            pass

    def _save_index(self):
        with open(self.index_path, "w", encoding="utf-8") as f:
            json.dump({"embed_model": self.embed_model, "files": self.files, "chunks": self.chunks}, f)

    def embed(self, texts):
        """Embeddings from Ollama, or None if the embedding model isn't available."""
        body = json.dumps({"model": self.embed_model, "input": texts,
                           "keep_alive": self.keep_alive}).encode()
        req = urllib.request.Request(self.url + "/api/embed", data=body,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.load(r)
            vecs = data.get("embeddings")
            return vecs if vecs and len(vecs) == len(texts) else None
        except (urllib.error.URLError, OSError, ValueError):
            return None

    def list_files(self):
        if not os.path.isdir(self.folder):
            return []
        found = []
        for root, _, names in os.walk(self.folder):
            for n in names:
                if n.lower().endswith(EXTENSIONS) and not n.startswith("~$"):
                    found.append(os.path.join(root, n))
        return sorted(found)

    def refresh(self):
        """Re-read new or changed files, drop deleted ones. Returns (files, passages, changed)."""
        if not self._loaded:
            self._load_index()
        os.makedirs(self.folder, exist_ok=True)
        current = {os.path.relpath(p, self.folder): os.path.getmtime(p) for p in self.list_files()}
        changed = [f for f, m in current.items() if self.files.get(f) != m]
        gone = [f for f in self.files if f not in current]
        self.problems = []
        if changed or gone:
            drop = set(changed) | set(gone)
            self.chunks = [c for c in self.chunks if c["file"] not in drop]
            for f in gone:
                self.files.pop(f, None)
            new = []
            for f in changed:
                try:
                    for page, text in read_file(os.path.join(self.folder, f)):
                        new += [{"file": f, "page": page, "text": t, "vec": None} for t in chunk_text(text)]
                    self.files[f] = current[f]
                except Exception as e:  # a broken file shouldn't stop the others
                    self.problems.append((f, str(e)))
                    self.files.pop(f, None)
            self.chunks += new
        # embed any passages that don't have a vector yet (new ones, or after the model was installed)
        todo = [c for c in self.chunks if c["vec"] is None]
        embedded = False
        for i in range(0, len(todo), 32):
            batch = todo[i:i + 32]
            vecs = self.embed([c["text"] for c in batch])
            if vecs is None:
                break
            embedded = True
            for c, v in zip(batch, vecs):
                c["vec"] = v
        self.mode = "meaning" if self.chunks and all(c["vec"] is not None for c in self.chunks) else "keyword"
        if changed or gone or embedded:  # writing a big index before every question is slow
            self._save_index()
        return len(self.files), len(self.chunks), len(changed) + len(gone)

    def search(self, question, k=TOP_K):
        """Best passages for the question, as a list of (score, chunk)."""
        if not self.chunks:
            return []
        scores = None
        if self.mode == "meaning":
            q = self.embed([question])
            if q:
                scores = [cosine(q[0], c["vec"]) for c in self.chunks]
                min_score = 0.3  # below this the passage is unlikely to be about the question
        if scores is None:
            scores = keyword_scores(question, self.chunks)
            min_score = 0.01
        ranked = sorted(zip(scores, range(len(self.chunks))), reverse=True)
        return [(s, self.chunks[i]) for s, i in ranked[:k] if s >= min_score]


def source_label(chunk):
    return chunk["file"] + (f", page {chunk['page']}" if chunk.get("page") else "")


def build_prompt(question, hits):
    """The question plus the numbered passages, with strict instructions to stay inside them."""
    blocks = "\n\n".join(f"[{i}] ({source_label(c)})\n{c['text']}" for i, (_, c) in enumerate(hits, 1))
    return ("Answer the question using ONLY the numbered passages from the user's documents below. "
            "After each fact, cite the passage like [1] or [2]. If the passages don't contain the answer, "
            "say \"I couldn't find that in your documents.\" and nothing else. Do not use outside knowledge. "
            "Start with the answer itself in one short sentence, then add only the details that matter.\n\n"
            f"PASSAGES:\n{blocks}\n\nQUESTION: {question}")


def sources_text(hits, answer=None):
    """List the passages' files and pages. With the answer given, list only the ones it cited
    (or all of them if it cited none)."""
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", answer or "")}
    lines = [f"[{i}] {source_label(c)}" for i, (_, c) in enumerate(hits, 1) if not cited or i in cited]
    return "Sources:\n" + "\n".join(lines)
