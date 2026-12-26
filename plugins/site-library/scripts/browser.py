"""Runs a page's own JavaScript in an installed Chrome, for sites whose records only exist after it runs.

The browser has no network. Everything a page asks for is answered by the engine's Fetcher, so robots.txt, the
delay, the honest user agent and the stay-on-this-site rule hold here too. Only GET requests are answered;
images, fonts and styles are not loaded. No extra package: it speaks to Chrome over a pipe. macOS and Linux.
"""
from __future__ import annotations

import base64, ipaddress, json, os, select, shutil, signal, subprocess, tempfile, time, urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from scout import Blocked, HttpError, NetworkError, ScoutError, USER_AGENT

PLACES = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Chromium.app/Contents/MacOS/Chromium",
          "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge", "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser", "/opt/pw-browsers/chromium"]
NAMES = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "microsoft-edge", "brave-browser"]
SETTLE, LONGEST = 0.6, 60


def find():
    """Path of an installed Chrome, or None."""
    if os.name == "nt":
        return None
    said = os.environ.get("SCOUT_BROWSER")
    return next((p for p in [said, *PLACES, *map(shutil.which, NAMES)] if p and Path(p).is_file()), None)


class Browser:
    def __init__(self, fetcher):
        program = find()
        if not program:
            raise ScoutError("This page needs JavaScript and no Chrome was found. Install Chrome, or set SCOUT_BROWSER to its path")
        import fcntl
        self.fetcher, self.kept, self.asked, self.n, self.buffer = fetcher, {}, [], 0, b""
        self.home = tempfile.mkdtemp(prefix="scout-browser-")
        pipes = [*os.pipe(), *os.pipe()]
        high = [fcntl.fcntl(fd, fcntl.F_DUPFD_CLOEXEC, 20) for fd in pipes]
        for fd in pipes:
            os.close(fd)
        its_in, self.out, self.inn, its_out = high

        def wire():
            os.dup2(its_in, 3)
            os.dup2(its_out, 4)
        flags = ["--headless=new", "--remote-debugging-pipe", f"--user-data-dir={self.home}", f"--user-agent={USER_AGENT}", "--proxy-server=http://127.0.0.1:9", "--proxy-bypass-list=<-loopback>",
                 "--no-first-run", "--no-default-browser-check", "--disable-background-networking", "--disable-component-update", "--disable-sync", "--disable-extensions", "--mute-audio", "--disable-gpu"]
        if hasattr(os, "geteuid") and os.geteuid() == 0:  # Chrome does not start as root with its sandbox, as in containers
            flags.append("--no-sandbox")
        self.process = subprocess.Popen([program, *flags, "about:blank"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        preexec_fn=wire, pass_fds=(3, 4), start_new_session=True)
        os.close(its_in)
        os.close(its_out)
        self.events = []
        target = self.call("Target.createTarget", {"url": "about:blank"})["targetId"]
        self.session = self.call("Target.attachToTarget", {"targetId": target, "flatten": True})["sessionId"]
        for method, params in (("Page.enable", {}), ("Fetch.enable", {"patterns": [{"urlPattern": "*"}]}), ("Browser.setDownloadBehavior", {"behavior": "deny"})):
            self.call(method, params, session=method != "Browser.setDownloadBehavior")

    def close(self):
        for fd in (self.out, self.inn):
            try:
                os.close(fd)
            except OSError:
                pass
        try:
            os.killpg(self.process.pid, signal.SIGKILL)  # the group this class started
        except OSError:
            pass
        self.process.wait()
        shutil.rmtree(self.home, ignore_errors=True)

    def send(self, method, params, session=True):
        self.n += 1
        message = {"id": self.n, "method": method, "params": params, **({"sessionId": self.session} if session else {})}
        data = json.dumps(message).encode() + b"\0"
        while data:
            data = data[os.write(self.out, data):]
        return self.n

    def read(self, wait):
        """The next message, or None."""
        end = time.monotonic() + wait
        while b"\0" not in self.buffer:
            left = end - time.monotonic()
            if left <= 0 or not select.select([self.inn], [], [], left)[0]:
                return None
            data = os.read(self.inn, 1 << 20)
            if not data:
                raise ScoutError("The browser closed")
            self.buffer += data
        one, _, self.buffer = self.buffer.partition(b"\0")
        return json.loads(one)

    def call(self, method, params, session=False):
        n, end = self.send(method, params, session), time.monotonic() + 30
        while time.monotonic() < end:
            m = self.read(1)
            if m and m.get("id") == n:
                if "error" in m:
                    raise ScoutError(f"The browser refused {method}: {m['error'].get('message')}")
                return m["result"]
            if m and "method" in m:
                self.events.append(m)
        raise ScoutError(f"The browser did not answer {method}")

    def render(self, url):
        """(markup after the page's scripts ran, final address)"""
        text, final = self.fetcher._get(url)  # refusals of the page itself stop everything, as without a browser
        page, loaded, quiet, end = {url: text, final: text}, False, time.monotonic(), time.monotonic() + LONGEST
        self.send("Page.navigate", {"url": final})
        while time.monotonic() < end:
            m = self.events.pop(0) if self.events else self.read(.1)
            if m is None:
                if loaded and time.monotonic() - quiet > SETTLE:
                    break
                continue
            if m.get("method") == "Page.loadEventFired":
                loaded, quiet = True, time.monotonic()
            elif m.get("method") == "Page.javascriptDialogOpening":
                self.send("Page.handleJavaScriptDialog", {"accept": False})
            elif m.get("method") == "Fetch.requestPaused":
                self.answer(m["params"], page)
                quiet = time.monotonic()
        got = self.call("Runtime.evaluate", {"expression": "document.documentElement.outerHTML", "returnByValue": True}, session=True)
        return got["result"].get("value") or "", final

    def answer(self, p, page):
        request, kind = p["request"], p["resourceType"]
        url, body = request["url"].split("#")[0], None
        if request["method"] == "GET" and kind in ("Document", "Script", "XHR", "Fetch"):
            try:
                body = page[url] if url in page else self.kept[url] if url in self.kept else self.load(url, kind)
            except (HttpError, NetworkError, ValueError, OSError):
                pass
            except Blocked as e:
                if "429" in str(e) or "asks to wait" in str(e):
                    raise
        if body is None:
            self.send("Fetch.failRequest", {"requestId": p["requestId"], "errorReason": "BlockedByClient"})
            return
        if kind == "Script":
            self.kept[url] = body
        first = body.lstrip()[:1]
        if kind in ("XHR", "Fetch") and first in ("{", "[") and url not in self.asked:
            self.asked.append(url)
        mime = "text/javascript" if kind == "Script" else "application/json" if first in ("{", "[") else "text/html"
        origin = request.get("headers", {}).get("Origin") or "*"
        self.send("Fetch.fulfillRequest", {"requestId": p["requestId"], "responseCode": 200, "body": base64.b64encode(body.encode()).decode(),
                                           "responseHeaders": [{"name": "Content-Type", "value": mime + "; charset=utf-8"}, {"name": "Access-Control-Allow-Origin", "value": origin}]})

    def load(self, url, kind):
        try:
            return self.fetcher._get(url)[0]
        except Blocked as e:
            if kind != "Script" or "leave" not in str(e):
                raise
        # Many sites keep their own scripts at a content network. Only scripts, and never an address inside this network.
        host = urlsplit(url).hostname or ""
        if urlsplit(url).scheme != "https" or "." not in host or host.endswith((".local", ".internal", ".localhost")) or _is_ip(host):
            raise ValueError(url)
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": USER_AGENT}), timeout=20) as r:
            return r.read(8_000_000).decode("utf-8", "replace")


def _is_ip(host):
    try:
        return bool(ipaddress.ip_address(host.strip("[]")))
    except ValueError:
        return False
