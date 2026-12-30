"""VEXOR's window: a page shown by Microsoft Edge (already on every Windows 11 PC) without tabs or an address bar.

The page comes from a tiny web server inside VEXOR. It only answers this PC (127.0.0.1), and only to a page that has
the secret key made fresh at each start, so websites and other PCs can't reach it. Nothing goes over the internet.
"""
import heapq
import http.client
import http.server
import itertools
import json
import logging
import os
import queue
import secrets
import shutil
import socketserver
import subprocess
import sys
import threading
import time
import webbrowser
from urllib.parse import parse_qs, urlsplit

log = logging.getLogger("vexor")
IS_WINDOWS = sys.platform.startswith("win")
PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "page")
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
FILES = {"/": (PAGE, "index.html", "text/html; charset=utf-8"),
         "/look.css": (PAGE, "look.css", "text/css; charset=utf-8"),
         "/app.js": (PAGE, "app.js", "text/javascript; charset=utf-8"),
         "/orbit.js": (PAGE, "orbit.js", "text/javascript; charset=utf-8"),
         "/icon.png": (ASSETS, "vexor.png", "image/png"),
         **{f"/fonts/{n}": (os.path.join(PAGE, "fonts"), n, "font/woff2") for n in (
             "outfit-latin-wght-normal.woff2", "outfit-latin-ext-wght-normal.woff2",
             "unbounded-latin-wght-normal.woff2")}}
BIGGEST = 200_000  # letters in one message from the page


class Loop:
    """Runs everything VEXOR does in one thread, in order. Other threads hand it work with `after`."""

    def __init__(self):
        self.jobs, self.count, self.ready, self.running = [], itertools.count(), threading.Condition(), True

    def after(self, ms, fn, *args):
        with self.ready:
            heapq.heappush(self.jobs, (time.monotonic() + ms / 1000, next(self.count), fn, args))
            self.ready.notify()

    def step(self, wait=None):
        """Do the next job that is due. Waits for it, at most `wait` seconds. False if nothing was due."""
        with self.ready:
            until = None if wait is None else time.monotonic() + wait
            while self.running:
                now = time.monotonic()
                if self.jobs and self.jobs[0][0] <= now:
                    break
                if until is not None and now >= until:
                    return False
                self.ready.wait(min(x - now for x in (self.jobs[0][0] if self.jobs else None, until, now + 60)
                                    if x is not None))
            if not self.running:
                return False
            _, _, fn, args = heapq.heappop(self.jobs)
        try:
            fn(*args)
        except Exception:  # one bad job must not stop all the ones after it
            log.exception("window update failed")
        return True

    def run(self):
        while self.running:
            self.step()

    def stop(self):
        with self.ready:
            self.running = False
            self.ready.notify()


class _Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self):  # the normal one looks up this PC's name, which can take seconds
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def handle_error(self, request, client_address):  # the window was closed while we were writing to it
        log.debug("page connection ended", exc_info=True)


class Window:
    """Shows the page, sends it updates and passes on what the person does there.

    on_message(dict)  the person did something        first()   everything a freshly opened page needs to show
    on_closed()       the last page was closed        All three are called in the loop's thread.
    """

    def __init__(self, loop, name, on_message, first, on_closed, profile):
        self.loop, self.name, self.on_message, self.first, self.on_closed = loop, name, on_message, first, on_closed
        self.profile = profile  # where Edge keeps this window's own size and settings
        self.key = secrets.token_urlsafe(24)
        self.pages = []  # one queue for each open page
        self.browser, self.opening = None, 0.0
        window = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _allowed(self, key):
                return (self.headers.get("Host") == f"127.0.0.1:{window.port}"
                        and secrets.compare_digest((key or "").encode(), window.key.encode()))

            def _answer(self, code, kind="text/plain", body=b""):
                self.send_response(code)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Referrer-Policy", "no-referrer")
                self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                url = urlsplit(self.path)
                key = parse_qs(url.query).get("k", [""])[0]
                if url.path in ("/", "/events") and not self._allowed(key):
                    self._answer(403)
                elif url.path == "/events":
                    self._events()
                elif url.path in FILES:
                    folder, name, kind = FILES[url.path]
                    with open(os.path.join(folder, name), "rb") as f:
                        self._answer(200, kind, f.read())
                else:
                    self._answer(404)

            def _events(self):
                """The open line to the page. It stays open as long as the page does."""
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                mail = queue.Queue()
                window.loop.after(0, window._joined, mail)
                try:
                    while True:
                        try:
                            data = "data: " + mail.get(timeout=1) + "\n\n"
                        except queue.Empty:
                            data = ":\n\n"  # still there?
                        self.wfile.write(data.encode())
                        self.wfile.flush()
                except OSError:
                    pass
                finally:
                    window.loop.after(0, window._left, mail)

            def do_POST(self):
                try:
                    size = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    size = -1
                if self.path != "/do" or not self._allowed(self.headers.get("X-Vexor")):
                    self._answer(403)
                    return
                if not 0 < size <= BIGGEST:
                    self._answer(413)
                    return
                try:
                    message = json.loads(self.rfile.read(size))
                    assert isinstance(message, dict)
                except (ValueError, AssertionError):
                    self._answer(400)
                    return
                window.loop.after(0, window.on_message, message)
                self._answer(200)

        self.server = _Server(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}/?k={self.key}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    # ---------- pages ----------
    def _joined(self, mail):
        self.pages.append(mail)
        self.opening = 0.0
        mail.put(json.dumps(self.first()))

    def _left(self, mail):
        self.pages.remove(mail)
        if not self.pages:
            self.loop.after(2500, self._check_closed)  # a page that is only reloading comes straight back

    def _check_closed(self):
        if self.pages:
            return
        if self._handle():  # still there, but asleep with the PC or frozen by Edge: it comes back by itself
            self.loop.after(5000, self._check_closed)
            return
        log.info("the window was closed")
        self.on_closed()

    def send(self, **event):
        if self.pages:
            text = json.dumps(event)
            for mail in self.pages:
                mail.put(text)

    # ---------- the window itself ----------
    def open(self):
        """Open the window, or bring it to the front if it is already open."""
        if self.pages:
            self.to_front()
            return
        if time.monotonic() - self.opening < 20:  # already on its way
            return
        self.opening = time.monotonic()
        for exe in browsers():
            try:
                self.browser = subprocess.Popen(browser_command(exe, self.url, self.profile),
                                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self.loop.after(25000, self._check_opened)
                return
            except OSError:
                log.exception("could not open the window with %s", exe)
        webbrowser.open(self.url)

    def _check_opened(self):
        if self.opening and self.browser and self.browser.poll() is not None:  # it ended without showing the page
            log.warning("the window did not open (code %s), using the normal browser", self.browser.poll())
            self.browser = None
            webbrowser.open(self.url)

    def _handle(self):
        """The window as Windows knows it, or None."""
        if not IS_WINDOWS:
            return None
        import ctypes
        from ctypes import wintypes
        user = ctypes.WinDLL("user32")
        user.FindWindowW.restype = wintypes.HWND
        user.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
        return user.FindWindowW("Chrome_WidgetWin_1", self.name)

    def to_front(self):
        """Bring the window up so a reminder is seen, without keeping it on top."""
        if not IS_WINDOWS:
            return
        import ctypes
        from ctypes import wintypes
        user = ctypes.WinDLL("user32")
        user.IsIconic.argtypes = user.SetForegroundWindow.argtypes = [wintypes.HWND]
        user.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
        user.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT]
        w = self._handle()
        if not w:
            return
        if user.IsIconic(w):
            user.ShowWindow(w, 9)  # SW_RESTORE
        for place in (-1, -2):  # on top of everything, then normal again
            user.SetWindowPos(w, place, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010)  # same size, same place, keep the focus
        user.SetForegroundWindow(w)

    def close(self):
        self.server.shutdown()


def browsers(env=os.environ, exists=os.path.isfile, which=shutil.which):
    """Browsers that can show a window without tabs, best first."""
    found = []
    for name, sub in (("msedge", r"Microsoft\Edge\Application\msedge.exe"),
                      ("chrome", r"Google\Chrome\Application\chrome.exe")):
        for base in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
            if env.get(base):
                found.append(os.path.join(env[base], *sub.split("\\")))
        found.append(which(name))
    found += [which(n) for n in ("google-chrome", "chromium", "chromium-browser")]
    return [f for f in found if f and exists(f)]


def browser_command(exe, url, profile):
    args = [exe, f"--app={url}", f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
            "--disable-extensions", "--disable-sync"]  # your browser's add-ons have no business in VEXOR
    if not os.path.isdir(profile):
        args.append("--window-size=1240,740")  # after the first time, Edge remembers the size you gave it
    return args


# ---------- one VEXOR at a time ----------
def note_running(path, window):
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"port": window.port, "key": window.key}, f)


def show_running(path, message):
    """Send `message` to a VEXOR that is already running. False if there is none."""
    try:
        with open(path, encoding="utf-8") as f:
            r = json.load(f)
        c = http.client.HTTPConnection("127.0.0.1", int(r["port"]), timeout=2)
        c.request("POST", "/do", json.dumps(message), {"X-Vexor": r["key"]})
        return c.getresponse().status == 200
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
        return False


def ask_yes_no(title, text):
    """A normal Windows question box, on top of everything. None where there is no Windows."""
    if not IS_WINDOWS:
        return None
    import ctypes
    return ctypes.windll.user32.MessageBoxW(None, text, title, 0x4 | 0x20 | 0x10000 | 0x40000) == 6


def copy_text(text):
    """Put text on the Windows clipboard."""
    if IS_WINDOWS:
        subprocess.run(["clip"], input=text.encode("utf-16"), creationflags=0x08000000, timeout=10, check=False)
