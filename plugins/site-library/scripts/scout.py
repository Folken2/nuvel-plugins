#!/usr/bin/env python3
"""Site Library: robots-aware crawler with reusable site solutions. Standard library only, Python 3.9+."""
from __future__ import annotations

import argparse, csv, glob, gzip, hashlib, html, io, json, os, re, shutil, sqlite3, statistics, sys, time
import urllib.error, urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

AGENT = "SiteLibrary"
USER_AGENT = f"{AGENT}/0.1 (agent-initiated; read-only)"
MIN_DELAY = 1.0
MAX_WAIT = 120
MAX_BYTES = 15_000_000
MAX_CONSECUTIVE_FAILURES = 5
LISTS_TO_TEST = 12  # list pages a test reads; the crawl reads them all
PAGE_AGE = 3600  # seconds a page fetched while drafting is reused by the next test
REQUIRED = {"title": .95, "price": .95, "currency": .95, "image": .95,
            "category": .8, "colors": .8, "composition": .8, "style_ref": .8}
IF_SOLD = ("category", "colors", "composition", "style_ref")  # not every store has these: needed unless the pages show no sign of them


class Frozen(type):
    """For classes that parsers share with the engine: they cannot be changed, by any route."""

    def __setattr__(cls, name, value):
        raise TypeError(f"{cls.__name__} cannot be changed")

    def __delattr__(cls, name):
        raise TypeError(f"{cls.__name__} cannot be changed")


class ScoutError(Exception, metaclass=Frozen):
    """A condition the operator must see. Never worked around."""


class HttpError(ScoutError):
    def __init__(self, status, url):
        super().__init__(f"HTTP {status} for {url}")
        self.status = status


class NetworkError(ScoutError):
    """The site could not be reached. Says nothing about the parser."""


class Blocked(ScoutError):
    """The site refused us (robots.txt, 401/403, persistent 429). Stop, do not evade."""


class Closed(Blocked):
    """robots.txt closes this one address. It is never read, and the rest of the site still is."""


class OffSite(ScoutError):
    """An address on another site, which this run does not read. The site itself refused nothing."""


def _gone(error):
    """Whether a record is no longer on this site: its page was removed, or now leads to another site."""
    return isinstance(error, OffSite) or isinstance(error, HttpError) and error.status in (404, 410)


def site_key(url):
    host = (urlsplit(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# robots.txt (RFC 9309: wildcards, longest match wins, Allow wins ties). The standard
# library parser does not implement these rules reliably across supported versions.
class Robots:
    def __init__(self, text):
        groups, agents, in_rules = defaultdict(list), [], False
        self.delays, self.sitemaps, self.signals = {}, [], []
        for line in text.splitlines():
            line = line.split("#", 1)[0].strip()
            if ":" not in line:
                continue
            key, value = (x.strip() for x in line.split(":", 1))
            key = key.lower()
            if key == "user-agent":
                if in_rules:
                    agents, in_rules = [], False
                agents.append(value.lower())
                groups[value.lower()]
            elif key in ("allow", "disallow"):
                in_rules = True
                if value:
                    for a in agents:
                        groups[a].append((key == "allow", value))
            elif key == "crawl-delay":
                in_rules = True
                try:
                    for a in agents:
                        self.delays[a] = float(value)
                except ValueError:
                    pass
            elif key == "sitemap":
                self.sitemaps.append(value)
            elif key == "content-signal":
                self.signals.append(value)
        me = AGENT.lower()
        self.group = me if me in groups else "*"
        self.rules = groups.get(self.group, [])
        self.delay = self.delays.get(self.group, 0.0)

    def allowed(self, url):
        p = urlsplit(url)
        path = (p.path or "/") + (f"?{p.query}" if p.query else "")
        best = (0, True)
        for allow, pattern in self.rules:
            end = pattern.endswith("$")
            rx = ".*".join(re.escape(x) for x in pattern.rstrip("$").split("*")) + ("$" if end else "")
            if re.match(rx, path):
                best = max(best, (len(pattern), allow))
        return best[1]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


class Fetcher:
    """The only way out to the network. Parsers receive this and nothing else.

    `cache` is a folder: pages fetched while a parser is being written are read from it for an hour, so
    trying a parser again does not ask the site again. Checks and crawls never use it."""

    def __init__(self, start_url, cache=None, key=None):
        if urlsplit(start_url).scheme not in ("http", "https") or not site_key(start_url):
            raise ScoutError(f"Not a web address: {start_url}")
        self.host = site_key(start_url)
        self.key = key or self.host  # which saved solution this is for
        self._opener = urllib.request.build_opener(_NoRedirect)
        self._last, self._delay, self.requests = 0.0, MIN_DELAY, 0
        self._robots, self._others, self.cache, self.pages, self.browser = None, {}, cache, {}, None
        p = urlsplit(start_url)
        try:
            self.robots_text = self._get(f"{p.scheme}://{p.netloc}/robots.txt")[0]
        except HttpError as e:
            if e.status >= 500:
                raise Blocked(f"robots.txt unavailable (HTTP {e.status}); crawling is not allowed until it answers")
            self.robots_text = ""
        except Blocked as e:
            if not re.match(r"HTTP 40[13] ", str(e)):
                raise
            self.robots_text = ""  # RFC 9309: a robots.txt nobody may read sets no rules. If the site refuses us, its pages say so
        self._robots = Robots(self.robots_text)
        self._delay = max(MIN_DELAY, self._robots.delay)

    @property
    def robots(self):
        return self._robots

    def get(self, url):
        return self._get(url)[0]

    def get_bytes(self, url):
        return self._get(url, binary=True)[0]

    def resolve(self, url):
        """Fetch, returning (text, final_url)."""
        return self._get(url)

    def render(self, url):
        """Fetch and run the page's JavaScript, returning (markup, final_url)."""
        kept = self.cache / (hashlib.sha256(b"render " + url.encode()).hexdigest()[:24] + ".json") if self.cache else None
        if kept and kept.exists() and time.time() - kept.stat().st_mtime < PAGE_AGE:
            text, final = json.loads(kept.read_text(encoding="utf-8"))
        else:
            if self.browser is None:
                import atexit, browser
                self.browser = browser.Browser(self)
                atexit.register(self.browser.close)
            text, final = self.browser.render(url)
            if kept:
                kept.write_text(json.dumps([text, final]), encoding="utf-8")
        self.pages[url] = text
        return text, final

    def ours(self, url):
        """Whether an address is on this site or a subdomain of it."""
        host = site_key(url)
        return (host == self.host or host.endswith("." + self.host)) and urlsplit(url).scheme in ("http", "https")

    def closed(self, url):
        """Whether a robots.txt already read closes this address."""
        rules = self._robots if site_key(url) == self.host else self._others.get(site_key(url))
        return bool(rules) and not rules.allowed(url)

    def _get(self, url, binary=False):
        asked, kept = url, None
        for _ in range(6):
            if not self.ours(url):
                raise OffSite(f"{url} is on another site{f', where {asked} sends its visitors' if url != asked else ''}. Only {self.host} is read here, and it refused nothing")
            if self._robots is not None and not self._rules(url).allowed(url):
                raise Closed(f"robots.txt disallows {url}")
            if self.cache and not binary and self._robots is not None:
                kept = self.cache / (hashlib.sha256(url.encode()).hexdigest()[:24] + ".json")
                if kept.exists() and time.time() - kept.stat().st_mtime < PAGE_AGE:
                    text, final = json.loads(kept.read_text(encoding="utf-8"))
                    self.pages[asked] = text
                    return text, final
            body, charset, location = self._once(url)
            if location is None:
                if binary:
                    return body, url
                text = _decode(body, charset)
                if self.cache and kept:
                    self.cache.mkdir(parents=True, exist_ok=True)
                    kept.write_text(json.dumps([text, url]), encoding="utf-8")
                    self.pages[asked] = text
                return text, url
            url = urljoin(url, location)
        raise ScoutError(f"Too many redirects: {url}")

    def _rules(self, url):
        """robots.txt of the site, or of the subdomain (such as api.site.com) the address is on."""
        host = site_key(url)
        if host == self.host:
            return self._robots
        if host not in self._others:
            p = urlsplit(url)
            try:
                body, _, location = self._once(f"{p.scheme}://{p.netloc}/robots.txt")
                self._others[host] = Robots("" if location else body.decode("utf-8", "replace"))
            except HttpError as e:
                if e.status >= 500:
                    raise Closed(f"robots.txt of {host} unavailable (HTTP {e.status})")
                self._others[host] = Robots("")
            except Blocked as e:
                if not re.match(r"HTTP 40[13] ", str(e)):
                    raise
                self._others[host] = Robots("")
            self._delay = max(self._delay, self._others[host].delay)
        return self._others[host]

    def _once(self, url):
        for attempt in range(3):
            time.sleep(max(0, self._last + self._delay - time.monotonic()))
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"})
            self.requests += 1
            try:
                with self._opener.open(req, timeout=45) as r:
                    raw = r.read(MAX_BYTES + 1)
                    if r.headers.get("Content-Encoding") == "gzip" and len(raw) <= MAX_BYTES:
                        raw = gzip.GzipFile(fileobj=io.BytesIO(raw)).read(MAX_BYTES + 1)
                    if raw[:2] == b"\x1f\x8b" and len(raw) <= MAX_BYTES:  # a .xml.gz sitemap
                        raw = gzip.GzipFile(fileobj=io.BytesIO(raw)).read(MAX_BYTES + 1)
                    if len(raw) > MAX_BYTES:
                        raise ScoutError(f"Response over {MAX_BYTES} bytes: {url}")
                    return raw, r.headers.get_content_charset(), None
            except urllib.error.HTTPError as e:
                if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
                    return b"", "", e.headers["Location"]
                if e.code in (401, 403):
                    raise Blocked(f"HTTP {e.code} for {url}")
                if e.code != 429 and e.code < 500:
                    raise HttpError(e.code, url)
                if attempt == 2:
                    raise (Blocked(f"Still rate limited (429) after retries: {url}") if e.code == 429 else HttpError(e.code, url))
                try:
                    wait = float(e.headers.get("Retry-After") or 10 * 2 ** attempt)
                except ValueError:
                    wait = 60
                if wait > MAX_WAIT:
                    raise Blocked(f"Site asks to wait {wait:.0f}s: {url}")
                time.sleep(wait)
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                if attempt == 2:
                    raise NetworkError(f"Network error for {url}: {e}")
                time.sleep(5 * 2 ** attempt)
            finally:
                self._last = time.monotonic()


def _decode(body, charset):
    if not charset:
        named = re.search(rb"""<meta[^>]+charset=["']?([\w-]+)""", body[:4000], re.I)
        charset = named.group(1).decode() if named else "utf-8"
    try:
        return body.decode(charset, "replace")
    except LookupError:
        return body.decode("utf-8", "replace")


# HTML helpers for parsers
def visible_lines(markup):
    markup = re.sub(r"<(script|style|template|noscript)\b[\s\S]*?</\1>", "", markup)
    text = html.unescape(re.sub(r"<[^>]+>", "\n", markup))
    return [x for x in (re.sub(r"\s+", " ", l).strip() for l in text.split("\n")) if x]


LABELS = re.compile(r"\b(?:tejidos?|exterior|interior|principal|secundario|desmontable|forro|relleno|cuerpo|mangas?|outer|shell|lining|main|body|fabric|material|composition|upper|"
                    r"tissu|matière|doublure|tecido|forro|yttertyg|foder|podszewka|wierzch|materiał|aussenmaterial|außenmaterial|innenfutter|buitenkant|voering|tessuto|fodera|tomaia|imbottitura|obermaterial|futter|stoff|sohle)\b", re.I)
NOT_FIBRE = re.compile(r"\b(?:el|la|los|las|le|les|the|of|off|der|die|das|il|gli|your|our|discount|descuento)\b", re.I)


def fibres(raw):
    """Outer fabric as {fibre: percent}. Accepts '83% Viscosa' and 'Viscosa 83%'. Empty unless it totals 100."""
    # Drop labels such as 'FORRO:'. One word, or a run of capitals: a longer match would eat the fibre before it.
    raw = re.sub(r"(?:^|(?<=[:;|\n])|(?<=\s[-–])|(?<=[%.]\s))\s*[^\W\d]+(?: [^\W\d]+){1,2}\s*:(?=\s*%)", " . ", raw or "")  # "Dış kumaş: %100 Pamuk"
    raw = re.sub(r"(?:[A-ZÀ-Ý]+ )*[A-ZÀ-Ý]+\s*:|[^\W\d]+\s*:", " ", raw or "")
    raw = LABELS.sub(" . ", raw)
    if re.search(r"(?:^|[^\d\s])\s*%\s?\d", raw):  # "%70 Pamuk %30 Akrilik"
        raw = re.sub(r"%\s?(\d{1,3}(?:[.,]\d+)?)", r"\1%", raw)
    num, word = r"(\d{1,3}(?:[.,]\d+)?)\s*%", r"([^\W\d]+(?: [^\W\d]+)*)"
    lead = re.search(r"[^\W_]", raw)
    ways = [re.findall(num + r"\s*(?:de )?" + word, raw), [(n, w) for w, n in re.findall(word + r"\s*" + num, raw)]]
    for pairs in ways if lead and lead.group().isdigit() else ways[::-1]:
        out, total = defaultdict(float), 0.0
        for n, w in pairs:
            out[w.lower()] += float(n.replace(",", "."))
            total += float(n.replace(",", "."))
            if total >= 99.5:
                break
        if abs(total - 100) <= .5 and not any(NOT_FIBRE.search(w) for w in out):
            return dict(out)
    return {}


# A site skill is a folder: parser.py, checks.json (known-good products) and SKILL.md (notes).
# A draft in workdir/parsers wins over it while being written or repaired; `save` turns the draft into the skill.
# The user's folder wins over the bundled one, which updates replace.
def draft_path(key, workdir):
    return workdir / "parsers" / f"{key}.py"


def library():
    """Solved sites, shared by every folder and agent on this computer. SCOUT_LIBRARY moves it, such as to a team folder."""
    return Path(os.environ.get("SCOUT_LIBRARY") or Path.home() / ".agents" / "site-library").expanduser()


def saved_at(folder):
    history = read_checks(folder).get("history") or [{}]
    return history[-1].get("at", "")


def site_dir(key, workdir):
    """The most recently saved of this folder's copy and the library's, else the bundled one."""
    mine = [f for f in (workdir / "sites" / key, library() / key) if (f / "parser.py").exists()]
    if mine:
        return max(mine, key=saved_at)
    return ROOT / "sites" / key if (ROOT / "sites" / key / "parser.py").exists() else None


def share(folder):
    """Copy a site just saved here into the library. Returns where, or None when this agent may not write there."""
    target = library() / folder.name
    try:
        shutil.copytree(folder, target, dirs_exist_ok=True)
        return target
    except OSError:
        return None


def own_key(url):
    """The name of a second solution for a site: example.com~jobs."""
    p = urlsplit(url)
    tag = re.sub(r"[^a-z0-9]+", "-", f"{p.path} {p.query}".lower()).strip("-")
    if len(tag) > 40:
        tag = tag[:32] + "-" + hashlib.sha256(tag.encode()).hexdigest()[:6]
    return f"{site_key(url)}~{tag or 'home'}"


def solution(url, workdir):
    """Which solution an address belongs to. A site has one, named after it, unless it lists different things in different places."""
    host = site_key(url)
    names = {f.parent.name for base in (workdir / "sites", library()) if base.is_dir() for f in base.glob(f"{glob.escape(host)}*/parser.py")}
    names = [host, *sorted(n for n in names if n.startswith(host + "~"))]
    for name in names:
        checks = read_checks(site_dir(name, workdir))
        if url in checks.get("start_urls", {}) or url in checks.get("products", {}):
            return name
    own = own_key(url)
    if draft_path(own, workdir).exists():
        return own
    if len(names) > 1 and (workdir / "scout.db").exists():  # a record's address, as a crawl wrote it
        with open_db(workdir) as db:
            row = db.execute("SELECT run.site FROM item JOIN run ON run.id=item.run_id WHERE item.url=? ORDER BY run.id DESC", (url,)).fetchone()
        if row:
            return row[0]
    return host


def page_cache(key, workdir):
    return workdir / "samples" / key / "pages"


def forget_pages(key, workdir):
    shutil.rmtree(page_cache(key, workdir), ignore_errors=True)


def read_checks(folder):
    f = folder / "checks.json" if folder else None
    return json.loads(f.read_text(encoding="utf-8")) if f and f.exists() else {}


def write_checks(folder, checks):
    (folder / "checks.json").write_text(json.dumps(checks, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def load_parser(key, workdir):
    import sandbox
    path, folder = draft_path(key, workdir), site_dir(key, workdir)
    if not path.exists():
        if not folder:
            raise ScoutError(f"No parser for {key}. Write {path} first.")
        path = folder / "parser.py"
    digest = hashlib.sha256(path.read_bytes())
    for shared in ("shopify.py", "scout.py", "sandbox.py", "general.py", "pages.py", "dom.py", "browser.py", "gallery.py"):
        digest.update((ROOT / "scripts" / shared).read_bytes())
    try:
        cls = sandbox.load(path)
    except sandbox.UnsafeParser as e:
        raise ScoutError(f"Parser refused. {e}")
    return (lambda fetcher: cls(sandbox.SiteFetch(fetcher))), digest.hexdigest(), path


def open_db(workdir):
    workdir.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(workdir / "scout.db")
    db.executescript("""
      CREATE TABLE IF NOT EXISTS test_pass(start_url TEXT, parser_sha TEXT, at TEXT, PRIMARY KEY(start_url, parser_sha));
      CREATE TABLE IF NOT EXISTS run(id INTEGER PRIMARY KEY, site TEXT, start_url TEXT, parser_sha TEXT, started TEXT, finished TEXT);
      CREATE TABLE IF NOT EXISTS item(run_id INTEGER, url TEXT, status TEXT DEFAULT 'pending', error TEXT, data TEXT, PRIMARY KEY(run_id, url));
      CREATE TABLE IF NOT EXISTS banner(run_id INTEGER, data TEXT);
    """)
    if "changed" not in [c[1] for c in db.execute("PRAGMA table_info(item)")]:
        db.execute("ALTER TABLE item ADD COLUMN changed TEXT")
    return db


def discover(parser, url, robots=None):
    """[{"url", and "record" when the list already had all of it, and "changed" when the site dates it}]"""
    found = {}
    for x in parser.discover(url):
        x = {"url": x} if isinstance(x, str) else dict(x)
        found.setdefault(x["url"], x)
    lists = getattr(parser, "closed_lists", [])
    if not found and lists:
        raise Blocked(f"robots.txt disallows the lists of records, such as {lists[0]}")
    if not found:
        raise ScoutError(f"No records found from {url}")
    if lists:
        print(f"Left out: {len(lists)} list pages that robots.txt closes, such as {lists[0]}. Records that only they name are missing. Tell the user.")
    closed = [u for u, x in found.items() if robots and x.get("record") is None and not robots.allowed(u)]
    if len(closed) == len(found):
        raise Blocked(f"robots.txt disallows the records, such as {closed[0]}")
    if closed:
        print(f"Left out: {len(closed)} records that robots.txt closes, such as {closed[0]}. Tell the user.")
    return [x for u, x in found.items() if u not in closed]


def banners_of(parser, url):
    try:
        return parser.banners(url)
    except Closed:  # the campaigns are an extra: the records do not wait for them
        return []


def is_store(fields):
    """Whether these columns are what the store reader gives anyway. "title, price" of a store read as plain columns would lose the rest."""
    from pages import key, names_for
    of = lambda f, *known: any(key(f) == k or key(f) in names_for(k) for k in known)
    return any(of(f, "price", "price_original") and key(f) not in ("rent", "cost") for f in fields) and all(
        key(f) in ("title", "name", "product", "url", "image", "photo", "currency", "available", "availability", "stock", "in_stock", "sale_price", "old_price", "description", "brand")
        or of(f, "price", "price_original", "category", "colors", "sizes", "style_ref", "composition") for f in fields)


def columns_of(parser):
    """{column: share of records that need it}, or {} for a store."""
    return {str(k): float(v) for k, v in dict(getattr(parser, "FIELDS", None) or {}).items()}


def finish(p, url, columns):
    p["url"] = url
    if columns:
        return p
    for k in ("colors", "sizes"):
        if isinstance(p.get(k), str):  # a parser's own code may return the text as it stands
            from pages import Page
            p[k] = Page.several(p[k])
    p["fibres"] = fibres(p.get("composition"))
    original = p.get("price_original")
    if not original or not p.get("price") or original <= p["price"]:
        p["price_original"] = None
    p["discount_pct"] = round(100 * (1 - p["price"] / p["price_original"]), 1) if p["price_original"] else 0
    return p


def read_record(parser, item):
    record = dict(item["record"]) if item.get("record") is not None else parser.parse(item["url"])
    return finish(record, item["url"], columns_of(parser))


def cmd_inspect(a, workdir):
    f = Fetcher(a.url, key=a.key)
    out = {"site": f.key, "robots": {"group_applied": f.robots.group, "crawl_delay": f.robots.delay,
           "sitemaps": f.robots.sitemaps, "content_signals": f.robots.signals, "rules": len(f.robots.rules),
           "start_url_allowed": f.robots.allowed(a.url)}}
    sample = workdir / "samples" / f.key
    sample.mkdir(parents=True, exist_ok=True)
    (sample / "robots.txt").write_text(f.robots_text, encoding="utf-8")
    try:
        text, final = f.resolve(a.url)
        page = sample / "start.html"
        page.write_text(text, encoding="utf-8")
        low = text.lower()
        out.update(final_url=final, saved=str(page), platform=[n for n in ("shopify", "woocommerce", "prestashop", "magento", "vtex", "demandware") if n in low],
                   json_ld="application/ld+json" in low)
    except ScoutError as e:
        out["error"] = str(e)
    folder, draft = site_dir(f.key, workdir), draft_path(f.key, workdir)
    out["site_skill"] = str(folder) if folder else None
    out["draft_parser"] = str(draft) if draft.exists() else None
    checks = read_checks(folder)
    if checks:
        out["saved_start_urls"] = checks["start_urls"]
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 1 if "error" in out else 0


def spread(items, n=20):
    step = max(1, len(items) / n)
    return [items[int(i * step)] for i in range(min(n, len(items)))]


def brief(v, n=60):
    v = "" if v in (None, [], {}) else ", ".join(map(str, v)) if isinstance(v, list) else str(v)
    return v if len(v) <= n else v[:n - 1] + "…"


def doubts(products, pages, columns):
    """{field: [(address, what the page seems to say)]} where the shared reader sees something the parser left empty or read differently."""
    from general import product
    from pages import Page
    out = defaultdict(list)
    for p in products:
        text = pages.get(p["url"])
        if not text or text[:1] in "{[":
            continue
        page = Page(text, p["url"])
        if columns:
            for c in columns:
                if p.get(c) in (None, "", []):
                    value = page.find(c)[0]
                    if value not in (None, "", []):
                        out[c].append((p["url"], brief(value)))
            continue
        read = finish(product(page), p["url"], {})
        for k in ("title", "category", "price", "image", "colors", "sizes", "currency"):
            if p.get(k) in (None, "", []) and read.get(k) not in (None, "", []):
                out[k].append((p["url"], brief(read[k])))
        if read["fibres"] and read["fibres"] != p["fibres"]:
            out["composition"].append((p["url"], brief(read["composition"])))
        if read["price_original"] and not p["price_original"]:
            out["price_original"].append((p["url"], read["price_original"]))
        if page.schema.get("offers") and read["price"] and p.get("price") and abs(read["price"] - p["price"]) > .01:
            out["price"].append((p["url"], read["price"]))
    return out


def cmd_test(a, workdir):
    f = Fetcher(a.url, cache=page_cache(a.key, workdir), key=a.key)
    return run_test(f, a, workdir)


def linked_elsewhere(parser, items, sample, texts):
    """Records that the sampled pages link to and no list gave, whatever the language: proof that a list was missed."""
    from general import LIST_PAGE
    from pages import dom
    rx = getattr(parser, "LINKS", None)
    if not rx:
        return []
    path = lambda u: urlsplit(u).path.rstrip("/")
    known, seen, pages = {path(x["url"]) for x in items}, Counter(), 0
    for x in sample:
        if texts.get(x["url"], "").lstrip()[:1] != "<":
            continue
        pages += 1
        links = {urljoin(x["url"], n.get("href")).split("#")[0] for n in dom(texts[x["url"]]).select("a[href]")}
        seen.update({u for u in links if urlsplit(u).netloc == urlsplit(x["url"]).netloc and path(u) not in known
                     and re.fullmatch(rx, urlsplit(u).path + (f"?{urlsplit(u).query}" if urlsplit(u).query else "")) and not LIST_PAGE.search(urlsplit(u).path)})
    return [u for u, n in seen.most_common() if n <= max(2, pages / 3)]  # a link on most pages is a menu


def other_lists(f, parser, url):
    """Pages in the menu that hold the same kind of rows and were not read, such as the other regions of a list."""
    from general import path_of
    from pages import Page
    rows, read = getattr(parser, "ROWS", None), {u.rstrip("/") for u in getattr(parser, "read_lists", [])}
    if url not in f.pages or getattr(parser, "RENDER", False):
        return []
    if not rows:  # /people/botany and /people/music were read, and the same page links to /people/fine-art
        lists = [path_of(u).split("?")[0].strip("/") for u in getattr(parser, "LISTS", None) or [] if "?" not in u]
        ups = {u.rpartition("/")[0] for u in lists}
        links = getattr(parser, "LINKS", None)
        if len(lists) < 3 or len(ups) != 1 or not links or not ("/" in lists[0] and urlsplit(url).path.strip("/") == lists[0].rpartition("/")[0]):
            return []
        left = [u for u in dict.fromkeys(urljoin(url, n.get("href")).split("#")[0].split("?")[0].rstrip("/") for n in Page(f.pages[url], url).dom.select("a[href]"))
                if urlsplit(u).netloc == urlsplit(url).netloc and urlsplit(u).path.strip("/").rpartition("/")[0] in ups and urlsplit(u).path.strip("/") not in lists and u not in read
                and not re.fullmatch(links, path_of(u)) and (not f.robots or f.robots.allowed(u))]
        out = []
        for u in left[:8]:  # it is a list when it links to three pages below itself, as the ones that were read do
            try:
                below = {x for x in (urljoin(u, n.get("href")).split("#")[0].split("?")[0] for n in Page(f.get(u), u).dom.select("a[href]")) if x.startswith(u + "/")}
            except Blocked as e:
                if not isinstance(e, Closed):
                    raise
                continue
            except (HttpError, ScoutError):
                continue
            if len(below - set(f.pages)) >= 3:
                out.append(u)
        return out
    here, out, tried = Page(f.pages[url], url), [], 0
    names, build = {n.text for n in here.dom.select(rows)}, lambda n: {(x.tag, x.get("class") or "") for x in n.walk()}
    usual = Counter(p for n in here.dom.select(rows) for p in build(n))
    usual = {p for p, n in usual.items() if n >= .5 * max(1, len(here.dom.select(rows)))}
    for u in dict.fromkeys(urljoin(url, n.get("href")).split("#")[0] for n in here.dom.select("a[href]")):
        same = urlsplit(u).netloc == urlsplit(url).netloc
        if not same or u.rstrip("/") in read or re.search(r"\.(?:pdf|zip|csv|jpe?g|png|xml)$|log-?in|sign-?(?:in|up)|cart|basket|privacy|about|contact|[?&](?:sort|order|dir|lang|print)", path_of(u), re.I) or f.robots and not f.robots.allowed(u):
            continue
        tried += 1
        if tried > 8:
            break
        try:
            found = {n.text for n in Page(f.get(u), u).dom.select(rows) if len(build(n) & usual) >= .7 * len(usual)}
        except Blocked as e:
            if not isinstance(e, Closed):
                raise
            continue
        except (HttpError, ScoutError):
            continue
        if len(found) > 2 and len(found - names) > .5 * len(found):
            out.append(u)
            names |= found
    return out


def cut_short(products, pages, columns):
    """{field: (how many, value, the whole text, address)} for values that end before the text on the page does: "1 h" of "1 h 15"."""
    from pages import Page
    out = {}
    for p in products:
        if pages.get(p["url"], "").lstrip()[:1] != "<":
            continue
        page = Page(pages[p["url"]], p["url"])
        parts = [" ".join(c.split()) for n in page.nodes() for c in n.children if isinstance(c, str) and c.strip()]
        for c in columns or ("title", "category", "style_ref"):
            v = p.get(c)
            if not isinstance(v, str) or len(v) < 2 or v in parts or any(x.endswith((v, v + ".")) for x in parts):
                continue
            whole = next((x for x in parts if re.search(rf"(?<!\w){re.escape(v)} ?[\w.,/-]{{1,12}}$", x) and x != p.get("title") and len(x) < len(v) + 40), None)
            if whole:
                n, *first = out.get(c, (0, v, whole, p["url"]))
                out[c] = (n + 1, *first)
    return out


def stated(page, rows=None):
    """[(number, line)] of what a list page says about how much it holds, outside its records and their names."""
    from pages import group, money
    skip = " ".join(n.text for n in page.dom.select(f"a, h2, h3, h4, {rows}" if rows and "," not in rows else "a, h2, h3, h4")) + " ".join(group(n).text for n in (page.dom.select(rows) if rows else []))
    out = []
    for l in page.lines:
        m = re.search(r"(?<![\d.,])(\d{1,3}(?:[.,]\d{3})+|\d{2,6})\s+[^\W\d]{3,}", l)
        m = max(re.finditer(r"(?<![\d.,])\d{1,6}(?![\d.,]*\d)", l), key=lambda x: int(x.group()), default=None) if m and re.search(r"\d\D{1,8}\d|\d\D{1,30}\s(?:of|de|sur|von|av|af|van|di|su|z|out of|από|из|з)\s+\d", l) and not re.search(r"\d[.,]\d{3}", l) else m
        if m and len(l) < 60 and l not in skip and not money(l) and not re.search(r"[%()]|\b(?:19|20)\d\d\b|\d:\d|\d{4}-\d\d", l):
            out.append((int(re.sub(r"\D", "", m.group())), l))
    return out[:6]


def run_test(f, a, workdir, total=None):
    from pages import MATERIALS, Page, group, key, names_for
    cls, sha, path = load_parser(f.key, workdir)
    parser = cls(f)
    columns = columns_of(parser)
    if hasattr(parser, "peek"):
        parser.peek = LISTS_TO_TEST
    items = discover(parser, a.url, f.robots)
    partial = getattr(parser, "partial", False)
    sample = spread(items)
    products, errors, closed = [], [], []
    for x in sample:
        try:
            products.append(read_record(parser, x))
        except Closed as e:  # a record that needs, or now leads to, a closed address
            closed.append((x, e))
        except Blocked:
            raise
        except Exception as e:
            errors.append(f"{x['url']}: {type(e).__name__}: {e}")
    if closed:
        if len(closed) == len(sample):
            raise closed[0][1]
        sample = [x for x in sample if all(x is not c for c, _ in closed)]
        print(f"Left out: {len(closed)} records of the sample ({closed[0][1]}). Tell the user.")
    banners = [] if columns else banners_of(parser, a.url)
    before = read_checks(site_dir(f.key, workdir))
    waived = sorted({*a.allow_missing, *before.get("waived", [])})
    unknown = set(waived) - set(columns or REQUIRED)
    if unknown:
        raise ScoutError(f"No such field: {', '.join(unknown)}")
    seen, failures, fields, absent = doubts(products, f.pages, columns), [], {}, []
    notes = []
    readable = sum(1 for p in products if (f.pages.get(p["url"]) or "{").lstrip()[:1] not in "{[")
    for name, need in (columns or REQUIRED).items():
        missing = [p["url"] for p in products if p.get(name) in (None, "", [])]
        share_ = 1 - (len(missing) + len(errors)) / len(sample)
        fields[name] = f"{share_:.0%}"
        if not columns and name in IF_SOLD and share_ < need and name not in waived and name not in seen and readable > .8 * len(sample) and len(errors) <= 1:
            absent.append(name)
        elif columns and .3 <= share_ < need and name not in waived and not errors and any(getattr(parser, k, None) for k in ("LINKS",)) and not any(
                key(k) in names_for(name) for u in missing[:8] if u in f.pages for k in Page(f.pages[u], u).facts):
            notes.append(f"CHECK: {name} is blank on {len(missing)} of {len(sample)}, whose pages have no such label, as on {missing[0]}. Right?")
        elif share_ < need and name not in waived:
            failures.append(f"{name}: only {share_:.0%} have it, {need:.0%} needed. Missing on {missing[0] if missing else 'pages that failed'}")
    sure = a.sure or before.get("sure")
    if columns and is_store(list(columns)):
        failures.append("the FIELDS are those of a store: remove FIELDS from the parser, and the store reader gives price, currency, stock, colors, sizes and fabric in their own columns")
    names_ = list(columns or ())
    for i, one in enumerate(names_):  # a label that belongs to another column, such as "Case number" read as the case's name
        for two in names_[i + 1:]:
            both = [p for p in products if p.get(one) not in (None, "", []) and p.get(two) not in (None, "", [])]
            if len(both) >= 5 and all(str(p[one]) == str(p[two]) for p in both) and len({str(p[one]) for p in both}) > 2 and not sure:
                failures.append(f"{one} and {two} hold the same on every record, such as {brief(str(both[0][one]))!r}. One of them is read from the wrong place" + (f": the name of a record is usually its heading, SELECT = {{{json.dumps(one)}: \"h1\"}}" if i == 0 else ""))
    for name, found in seen.items():
        if len(found) > .1 * len(sample) and not sure:
            failures.append(f"{name}: on {len(found)} pages the parser {'waives' if name in waived else 'misses'} what the page seems to have, such as {found[0][1]!r} on {found[0][0]}")
    same_ = {}
    for name in (columns or [*REQUIRED, "available"]):
        values = {json.dumps(p.get(name), ensure_ascii=False) for p in products if p.get(name) not in (None, "", [])}
        if len(values) == 1 and sum(p.get(name) not in (None, "", []) for p in products) >= 6 and name not in ("currency", "available"):
            if not columns and name == "title" or columns and name == next(iter(columns)):
                if not sure:
                    failures.append(f"{name}: the same on every record, {brief(json.loads(values.pop()))!r}. That is the site's, not the record's")
            else:
                same_[name] = brief(json.loads(values.pop()))
    if columns and not sure:
        first = next(iter(columns))
        for name in list(columns)[1:]:
            both = [(str(p[first]), str(p[name])) for p in products if p.get(first) and p.get(name)]
            if both and not re.search(r"desc|text|summary|body|content|abstract|url|link|address", name) and sum(len(t) > 3 and len(v) > len(t) and v.startswith(t) for t, v in both) > len(both) / 2:
                failures.append(f"{name}: holds the {first} and more, {brief(both[0][1])!r}. Point SELECT at the {name} alone")
    unread = [p["composition"] for p in products if not columns and "%" in (p.get("composition") or "") and not p["fibres"]]
    if len(unread) > .2 * len(sample):
        failures.append(f"composition: {len(unread)} texts do not add up to 100%, such as {brief(unread[0], 120)!r}")
    if total and not partial and not sure and total - len(items) > .15 * total:
        failures.append(f"the site says {total} records, {len(items)} were found. Find the address of the second page (`look {a.url} --html a`) or the other lists, and put them in LISTS")
    unopened = getattr(parser, "unopened", [])
    if unopened and not partial and not sure:
        failures.append(f"{len(unopened)} numbered list pages were not opened, such as {unopened[0]}. Put them in LISTS")
    if not partial and not sure:
        told = linked_elsewhere(parser, items, sample, f.pages)
        if len(told) >= 2 and len(told) > .05 * len(items):
            failures.append(f"the sampled records link to {len(told)} records that the lists did not give, such as {told[0]}. Some lists or their next pages were not read: find them (`look {a.url} --html a`) and put them in LISTS. "
                            "Only if the user asked for one part of the site: `--sure \"other parts of the site\"`")
    if not partial and not sure:
        others = other_lists(f, parser, a.url)
        if others:
            failures.append(f"{len(others)} other pages hold rows of the same kind that were not read: {', '.join(urlsplit(u).path + ('?' + urlsplit(u).query if urlsplit(u).query else '') for u in others)}. Put them in LISTS, and see that LINKS matches their records too. Only if the user asked for this page alone: `--sure \"only this page\"`")
    if not total and not partial:
        counts = [(n, l) for u in getattr(parser, "read_lists", [a.url])[:40] if u in f.pages for n, l in stated(Page(f.pages[u], u), getattr(parser, "ROWS", None))] if not getattr(parser, "TABLE", None) else []
        if not any(abs(n - len(items)) <= .02 * n for n, _ in counts):
            more = [l for n, l in counts if len(items) * 1.1 < n <= 20 * len(items) and not 1900 <= n <= 2100][:1]
            if more and not sure:
                failures.append(f"a list page says {more[0]!r}, and {len(items)} records were found. Find the other lists or the second page (`look {a.url} --html a`) and put them in LISTS. If it counts something else: `--sure \"what it counts\"`")
    if not columns:
        double = [(p["url"], t) for p in products if not p.get("price_original") and f.pages.get(p["url"], "").lstrip()[:1] == "<" for t in [Page(f.pages[p["url"]], p["url"]).second_price] if t]
        if double:
            notes.append(f"CHECK: price_original is blank on {len(double)} pages that show a second amount by the price, such as {brief(double[0][1], 140)!r} on {double[0][0]}. Is it the old price?")
    if not columns and len(products) > 4 and all(p.get("available") for p in products):  # sold out may be said in words nobody foresaw
        says = defaultdict(Counter)
        for p in products:
            if f.pages.get(p["url"], "").lstrip()[:1] == "<":
                for k, v in Page(f.pages[p["url"]], p["url"]).facts.items():
                    if len(v) < 40 and not re.search(r"\d", v):
                        says[k][v] += 1
        used = {str(x).lower() for p in products for v in p.values() for x in (v if isinstance(v, list) else [v])}
        two = [(k, c) for k, c in says.items() if len(c) == 2 and sum(c.values()) == len(products) and not {v.lower() for v in c} & used]
        notes += [f"CHECK: available is true on every record, and {k!r} says " + " or ".join(f"{v!r} ({n})" for v, n in c.most_common()) + ". Does one mean sold out?" for k, c in two[:2]]
    for c, (n, value, line, u) in cut_short(products, f.pages, columns).items():
        notes.append(f"CHECK: {c} looks cut short on {n} of {len(products)}: {value!r} where {u} says {line!r}")
    extra = {} if columns else next((x for x in (Page(f.pages[p["url"]], p["url"]).unread(p) for p in products[:5] if p["url"] in f.pages) if x), {})
    notice = ""
    if absent or failures or not before:  # what one page says that the parser did not read: the reader can't know every wording
        shown_ = [p for p in products if (f.pages.get(p["url"]) or "{").lstrip()[:1] not in "{["]
        lacking = [p for p in shown_ if any(p.get(n) in (None, "", []) for n in absent)]
        p = max((lacking or shown_)[:6], key=lambda x: len(f.pages[x["url"]]), default=None)
        rest = Page(f.pages[p["url"]], p["url"]).left_over(p) if p else []
        if rest:
            notice = f"Not read, on {p['url']} (menus and small print are fine): " + brief(" | ".join(rest[:40]), 1100)
        rows = getattr(parser, "ROWS", None)
        if rows and failures and a.url in f.pages:
            row = Page(f.pages[a.url], a.url).dom.one(rows)
            above = [n for n in row.parent.parent.walk() if re.fullmatch("h[1-6]", n.tag)][:4] if row and row.parent and row.parent.parent else []
            if row:
                notice = "One row, as elements: " + brief(" ".join(f"<{n.tag}" + (f'.{n.get("class")}' if n.get("class") else "") + "> " + " ".join(" ".join(c for c in n.children if isinstance(c, str)).split()) for n in group(row).walk()), 900)
                notice += "".join(f"\nHeading near the rows: {n.tag}.{n.get('class') or ''} {brief(n.text)}" for n in above if n not in row.walk())
        some = [n for n in absent if any(p.get(n) not in (None, "", []) for p in products)]
        for n in some:  # read on some pages: the others lack it, unless one of them has its label or a fabric
            blank_ = [p for p in lacking if p.get(n) in (None, "", [])]
            pages_ = [Page(f.pages[p["url"]], p["url"]) for p in blank_[:8]]
            hint = next((l for g in pages_ for l in g.lines if key(l.split(":")[0]) in names_for(n) or n == "composition" and MATERIALS.search(l) and "%" in l), None)
            if not hint:
                absent.remove(n)
                waived = sorted({*waived, n})
                notes.append(f"CHECK: {n} is blank on {len(blank_)} of {len(products)}, such as {blank_[0]['url']}. Its text is below: is it there?")
        if not columns and (rest or extra) and products and not any(p.get("sizes") for p in products) and not before:
            notes.append("CHECK: sizes is blank on every record. Right?")
        if absent and (rest or extra):
            failures.append(f"{', '.join(absent)}: not found. If the text below or a CHECK line has it, add a SELECT; if the site really does not publish it, `test URL --allow-missing {' '.join(absent)}`")
        elif absent:
            waived = sorted({*waived, *absent})
    ok = not failures and len(errors) <= 1
    import witness
    last = workdir / "tests" / f"{f.key}.json"
    asked = [w["url"] for w in json.loads(last.read_text(encoding="utf-8")).get("witnesses") or []] if last.exists() else []
    witnesses = witness.choose(products, f.pages, parser, items, columns, asked) if ok and not getattr(a, "known", False) else []
    held = {w["url"] for w in witnesses}
    if ok:
        with open_db(workdir) as db:
            db.execute("INSERT OR REPLACE INTO test_pass VALUES(?,?,?)", (a.url, sha, now()))
    kept = workdir / "tests"
    kept.mkdir(parents=True, exist_ok=True)
    (kept / f"{f.key}.json").write_text(json.dumps({"url": a.url, "sha": sha, "passed": ok, "discovered": len(items), "waived": waived, "sure": sure, "columns": columns,
                                                    "products": products, "banners": banners, "witnesses": witnesses}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{'PASSED' if ok else 'NOT PASSED'}: {len(items)}{f' records in the first {LISTS_TO_TEST} list pages; the crawl reads the rest' if partial else ' records found'}, {len(products)} of {len(sample)} sampled ones read. Parser: {path}")
    if total and partial:
        print(f"The site says {total} records.")
    elif total and total - len(items) > .02 * total and not (total - len(items) > .15 * total and not sure):
        print(f"CHECK: the site says {total} records, {len(items)} were found.")
    if len(items) < 10 and not partial:
        print(f"CHECK: only {len(items)} records. If the site has more, put the pages that list them in LISTS.")
    for k, v in same_.items():
        print(f"CHECK: {k} is {v!r} on every record. Right?")
    for x in failures:
        print(f"FIX {x}")
    for x in errors[:3]:
        print(f"ERROR {x}")
    costs = {p.get("price") for p in products}
    if not columns and len(products) >= 10 and len(costs) == 1 and None not in costs:
        notes.append(f"CHECK: all {len(products)} sampled records cost {costs.pop()}. Is that the price, or a shipping fee that every page names?")
    for n in notes:
        print(n)
    if notice:
        print(notice)
    raw = next((t for u, t in reversed(f.pages.items()) if t.lstrip()[:1] == "{"), None) if failures else None
    if raw:  # a site read through its JSON: show what else is there
        from pages import walk
        plain = [f"{k}: {brief(v, 50)}" for k, v in walk(json.loads(raw)) if not isinstance(v, (dict, list)) and v not in (None, "")]
        print("One record's JSON, for SELECT such as {\"category\": \"json: path\"}:\n  " + "\n  ".join(plain[:40]))
    if not raw and not columns:
        if extra:
            print("CHECK: the page's JSON also has " + " | ".join(f"{k}: {brief(v, 40)}" for k, v in list(extra.items())[:14]) + '. If one is a field above, SELECT = {"category": "json: name"}.')
    if seen and sure:
        print(f"Accepted differences ({sure}): {', '.join(seen)}")
    print("Filled:", ", ".join(f"{k} {v}" for k, v in fields.items()))
    blank = {k: next((p["url"] for p in products if p.get(k) in (None, "", [])), None) for k in columns or ()}
    blank = {k: u for k, u in blank.items() if u and any(p.get(k) not in (None, "", []) for p in products)}
    if blank:
        print("Blank on some, fine if the page has none: " + ", ".join(f"{k} on {u}" for k, u in blank.items()))
    shown = list(columns) if columns else ["title", "category", "price", "price_original", "currency", "available", "colors", "sizes", "style_ref", "composition", "image"]
    print("Sample, to compare with the pages:")
    free = [p for p in products if p["url"] not in held] or products[:0 if held else None]
    odd = [p for p in free if not columns and p["price_original"]][:1]
    for p in list({id(p): p for p in [*odd, *(spread(free, 3 if held else 4) if free else [])]}.values()):
        print(f"- {p['url']}\n  " + " | ".join(f"{k}: {brief(p.get(k), 90)}" for k in shown))
    if not columns:
        print(f"On sale: {sum(1 for p in products if p['price_original'])} of {len(products)}. Banners: {len(banners)}. All sampled records: {kept / (f.key + '.json')}")
    if len(items) > 60:
        left = sum(1 for x in items if x.get("record") is None) * (max(1, (total or 0) / len(items)) if partial else 1)
        import photos
        pictures = sum(1 for p in products if photos.address(p)) / max(1, len(products)) * len(items) * (max(1, (total or 0) / len(items)) if partial else 1)
        minutes = lambda n: max(1, round(n * (f._delay + .4) / 60))
        print(f"A full crawl takes about {minutes(left)} min" + (f", and the photos {minutes(pictures)} more the first time." if pictures else "."))
        each = sum(len(photos.addresses(p, True)) for p in products) / max(1, len(products))
        if pictures and each > 1.2:
            print(f"The records have about {each:.0f} photos each: all of them, with --gallery, take about {minutes(each * pictures)} min.")
    if witnesses:
        witness.ask(witnesses, columns)
    return 0 if ok else 1


def cmd_draft(a, workdir):
    """Look at the site, write a parser for it, and test it."""
    import draft
    key = a.key
    path, folder = draft_path(key, workdir), site_dir(key, workdir)
    if folder and a.url in read_checks(folder).get("start_urls", {}) and not a.again:
        print(f"Already solved: {folder}. Run `crawl {a.url}`; its notes are in SKILL.md there.")
        return 0
    fields = [x.strip() for x in (a.fields or "").split(",") if x.strip()]
    if fields and is_store(fields):
        print("These are fields of a store, which is read in full: title, category, prices, currency, stock, colors, sizes, style, fabric and picture. --fields is for other sites.")
        fields, a.fields = [], None
    known = bool(folder) and a.url in read_checks(folder).get("start_urls", {})
    if folder and not known:  # solved for another address: the same parser may read this one, or this is another list
        from pages import key as name_of
        columns = read_checks(folder).get("columns") or []
        if not a.again and [name_of(x) for x in fields] == list(columns):
            f = Fetcher(a.url, cache=page_cache(key, workdir), key=key)
            print(f"This site has a parser ({folder}); testing it on the new address.")
            a.allow_missing, a.sure = read_checks(folder).get("waived", []), read_checks(folder).get("sure")
            try:
                if run_test(f, a, workdir) == 0:
                    return 0
            except Blocked:
                raise
            except ScoutError as e:
                print(e)
            print("It does not read this address.\n")
            a.allow_missing, a.sure = [], None
        key = a.key = own_key(a.url)
        path = draft_path(key, workdir)
        print(f"Drafting another one for this address, saved as {key}. The one already saved stays as it is.")
    f = Fetcher(a.url, cache=page_cache(key, workdir), key=key)
    if f.robots.signals:
        print("Tell the user before a full crawl. The site's content signals:", "; ".join(f.robots.signals))
    source, info = draft.draft(f, f.robots, a.url, fields, a.data)
    closed = [x for x in info.get("addresses", []) if f.closed(urljoin(info["url"], x))]
    if not source:
        print("Could not tell where the records are.")
        if info.get("empty"):
            print("The page is empty without JavaScript, and running it in Chrome did not show the records." if info.get("rendered") else "No Chrome was found to run its JavaScript.")
            print("Addresses named in its scripts:" if info["addresses"] else "Its scripts name no data address.")
        for x in info.get("addresses", []):
            print("  data", x + (" (closed by robots.txt: leave it)" if x in closed else ""))
        for rx, n, first in info.get("links", []):
            print(f"  {n} links like {first}")
        print("Next: `look URL` on one record's page, then `draft URL --data ADDRESS` or write the parser.")
        return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")
    print(source.rstrip() + "\n")
    if closed:
        print(f"CHECK: robots.txt closes {', '.join(closed[:5])}, named in the site's scripts. Left out: if the records are there, tell the user; don't read them another way.")
    a.allow_missing, a.sure = a.allow_missing or [], a.sure
    return run_test(f, a, workdir, info.get("total"))


def cmd_repair(a, workdir):
    """A saved site changed: write a new parser and keep it only if every known record and correction still reads right."""
    folder, checks = saved_site(a.url, workdir)
    if a.url not in checks["start_urls"]:
        raise ScoutError(f"Saved for {', '.join(checks['start_urls'])}, not for this address.")
    a.fields, a.data, a.again, a.sure, a.allow_missing = ",".join(checks.get("columns") or []), None, True, checks.get("sure"), checks.get("waived", [])
    a.known = True  # its known records judge the new parser
    if cmd_draft(a, workdir):
        print(f"The new parser is not right yet. Correct {draft_path(folder.name, workdir)}, then `test` and `save`. The one that broke is {folder / 'parser.py'}.")
        return 1
    a.accept_changes, a.seen, a.notes = False, None, "The site was redesigned; the parser was written again and passed every known record."
    code = cmd_save(a, workdir)
    print("Repaired. Run `crawl` now." if code == 0 else f"The new parser reads some known records differently. Compare with {folder / 'parser.py'}, correct {draft_path(folder.name, workdir)}, then `test` and `save`.")
    return code


def json_behind(f, url, workdir):
    """For a page that is empty without JavaScript on a site read through its JSON: that record's JSON."""
    try:
        make, _, _ = load_parser(f.key, workdir)
        make(f).parse(url)
    except Exception:
        return None
    return next((t for t in reversed(f.pages.values()) if t.lstrip()[:1] == "{"), None)


def cmd_look(a, workdir):
    """What a page holds, in a few lines; with words, where each of them is."""
    from general import next_page, page_links, path_of
    from draft import patterns
    from pages import Page, walk
    f = Fetcher(a.url, cache=page_cache(a.key, workdir), key=a.key)
    text, final = f.resolve(a.url)
    if text.lstrip()[:1] not in "{[" and not Page(text, final).title:
        behind = json_behind(f, a.url, workdir)
        if behind or len(" ".join(Page(text, final).lines)) < 200:
            print("This page is empty without JavaScript." + (" The JSON its parser reads:" if behind else ""))
        text = behind or text
    if text.lstrip()[:1] in "{[":
        for p, v in list(walk(json.loads(text)))[:4000]:
            if not isinstance(v, (dict, list)) and (not a.words or any(w.lower() in str(v).lower() for w in a.words)):
                print(f"{p}: {brief(v, 100)}")
                a.limit -= 1
                if not a.limit:
                    break
        return 0
    page = Page(text, final)
    if a.html:  # the markup itself, for what the summary does not explain
        found = page.dom.select(a.html)
        print(f"{len(found)} match {a.html}")
        for n in found[-a.limit:]:  # paging links come last
            print("  " + brief(f"<{n.tag} " + " ".join(f'{k}="{v}"' for k, v in n.attrs.items()) + f"> {n.text}", 260))
        return 0
    if a.words:
        for w in a.words:
            hits = []
            for n in page.dom.walk():
                own = " ".join(" ".join(c for c in n.children if isinstance(c, str)).split())
                if w.lower() in own.lower() and n.tag not in ("script", "style"):
                    up = " > ".join(x.tag + "".join("." + c for c in (x.get("class") or "").split()[:2]) for x in reversed([n, *list(n.ancestors)[:2]]) if x.tag != "#root")
                    hits.append(f"  {up}: {brief(own, 120)}")
                hits += [f"  {n.tag}@{k}: {brief(v, 120)}" for k, v in n.attrs.items() if v and len(v) < 500 and w.lower() in v.lower()]
            for name, blob in (("json", page.data), ("schema", page.schema)):
                hits += [f"  {name}: {p} = {brief(v, 100)}" for p, v in walk(blob) if not isinstance(v, (dict, list)) and w.lower() in str(v).lower()]
            print(f"{w}: {len(hits)} places\n" + "\n".join(hits[:12]))
        return 0
    print(f"{final}\ntitle: {page.title}\ncrumbs: {page.crumbs}")
    for name, blob in (("schema", page.schema), ("json", page.data)):
        plain = [f"{p}: {brief(v, 70)}" for p, v in walk(blob) if not isinstance(v, (dict, list)) and v not in (None, "")]
        if plain:
            print(f"{name} ({len(plain)} values)\n  " + "\n  ".join(plain[:a.limit]))
    if page.facts:
        print("labels\n  " + "\n  ".join(f"{k}: {brief(v, 100)}" for k, v in list(page.facts.items())[:a.limit]))
    links = patterns(page_links(page))[:5]
    if links:
        print("links\n  " + "\n  ".join(f"{len(u)} x {rx}  such as {path_of(u[0])}" for rx, u in links))
    print("next page:", next_page(page, set()))
    print("text\n  " + "\n  ".join(brief(l, 160) for l in page.lines[:a.limit]))
    return 0


# Health checks on a saved site. Prices and stock may move; a field going empty, or the same field changing on
# most products at once, means the site changed under the parser.
STABLE = ("title", "currency", "category", "style_ref", "colors", "composition")
FILLED = STABLE + ("price", "image")
CORRECTABLE = ("title", "category", "style_ref", "colors", "composition", "origin", "currency")
MOVES = re.compile(r"price|cost|stock|status|availab|rating|score|review|count|views|updated|rank|position|salary", re.I)  # columns that change by themselves


def run_checks(f, parser, checks, start_urls, workdir, strict=False):
    """`strict` is for a parser about to replace another: there the pages are the same, so readings should be too.
    Returns (problems, notes, {start_url: product urls}). Raises when the site refuses or is down: not the parser's fault."""
    problems, notes, found = [], [], {}
    columns = columns_of(parser)
    stable = tuple(c for c in columns if not MOVES.search(c)) or STABLE + (("sizes",) if strict else ())
    filled = tuple(columns) or FILLED

    def attempt(work):
        try:
            return work(), None
        except Closed as e:
            return None, e
        except (Blocked, NetworkError):
            raise
        except HttpError as e:
            if e.status >= 500:
                raise
            return None, e
        except Exception as e:
            return None, e

    for u in start_urls:
        urls, err = attempt(lambda: discover(parser, u, f.robots))
        if isinstance(err, (OffSite, Closed)):
            raise err
        was = checks["start_urls"][u]
        if err:
            problems.append(f"Finding records from {u}: {err}")
        elif len(urls) < was / 2:
            problems.append(f"{u} lists {len(urls)} records, was {was}")
        if urls:
            found[u] = urls
    shut = []
    lost, changed, errors, ratios, alive, look = Counter(), Counter(), [], [], 0, []
    listed = {x["url"]: x for items in found.values() for x in items if x.get("record") is not None}

    def read(url):
        if listed and url not in listed:  # records that live in a list have no page to ask for
            raise HttpError(404, url)
        return read_record(parser, listed.get(url, {"url": url}))
    for url, was in checks["products"].items():
        p, err = attempt(lambda: read(url))
        if _gone(err):
            notes.append(f"No longer sold: {url}")
            continue
        if isinstance(err, Closed):
            notes.append(f"Not checked: {err}")
            shut.append(err)
            continue
        alive += 1
        if err:
            errors.append(f"{url}: {type(err).__name__}: {err}")
            look.append(url)
            continue
        gone = [k for k in filled if was.get(k) and not p.get(k)]
        diff_ = [k for k in stable if was.get(k) and p.get(k) and p[k] != was[k]]
        lost.update(gone)
        changed.update(diff_)
        if gone or diff_:
            look.append(url)
        if not columns and was.get("price") and p.get("price"):
            ratios.append(p["price"] / was["price"])
    if shut and not alive:
        raise shut[0]
    if alive < min(3, len(checks["products"]) - len(shut)):
        problems.append(f"Only {alive} of the known records still exist. Run test and save to pick new ones.")
    if len(errors) > .2 * alive:
        problems.append(f"{len(errors)} of {alive} known records cannot be read, such as {errors[0]}")
    problems += [f"{k} is empty on {n} of {alive} known records" for k, n in lost.items() if n > .2 * alive]
    problems += [f"{k} reads differently on {n} of {alive} known records" for k, n in changed.items() if n > (.2 if strict and k != "sizes" else .5) * alive]
    if ratios and not .25 < statistics.median(ratios) < 4:
        problems.append(f"Prices are {statistics.median(ratios):.2g} times what they were")
    for c in checks.get("corrections", []):
        p, err = attempt(lambda: read(c["url"]))
        if _gone(err):
            notes.append(f"Correction can no longer be tested, product gone: {c['url']}")
        elif isinstance(err, Closed):
            notes.append(f"Correction not checked: {err}")
        elif err or p.get(c["field"]) != c["value"]:
            problems.append(f"Correction broken ({c['why']}): {c['field']} of {c['url']} should be {c['value']!r}, got {str(err) if err else repr(p.get(c['field']))}")
            look.append(c["url"])
    if problems:
        sample = workdir / "samples" / f.key
        sample.mkdir(parents=True, exist_ok=True)
        for i, u in enumerate(dict.fromkeys(look)):
            if i == 3:
                break
            page, _ = attempt(lambda: f.get(u.split("#")[0]))
            if page:
                (sample / f"broken-{i + 1}.html").write_text(page, encoding="utf-8")
                notes.append(f"Saved {u} as {sample / f'broken-{i + 1}.html'}")
    return problems, notes, found


def saved_site(url, workdir):
    folder = site_dir(solution(url, workdir), workdir)
    checks = read_checks(folder)
    if not checks:
        raise ScoutError(f"No site skill saved for {site_key(url)}.")
    return folder, checks


def cmd_check(a, workdir):
    _, checks = saved_site(a.url, workdir)
    f = Fetcher(a.url, key=a.key)
    forget_pages(f.key, workdir)
    make, _, path = load_parser(f.key, workdir)
    starts = [a.url] if a.url in checks["start_urls"] else list(checks["start_urls"])
    problems, notes, found = run_checks(f, make(f), checks, starts, workdir)
    print(json.dumps({"status": "broken" if problems else "healthy", "parser": str(path), "problems": problems, "notes": notes,
                      "listed": {u: len(v) for u, v in found.items()}}, indent=2, ensure_ascii=False))
    return 1 if problems else 0


SITE_NOTES = """---
name: site-{slug}
description: How to crawl {key}. Use when scraping, refreshing or comparing {key}.
---

# {key}

Run by the scrape-site skill. `parser.py` reads the site, `checks.json` proves it still works.

## How this site works

{notes}

## What went wrong before

(One line per correction or repair: what was wrong, and what fixed it.)
"""


def cmd_save(a, workdir):
    """Turn a tested parser into the site skill. For a site already saved, it must also pass that site's checks."""
    key = a.key
    make, sha, path = load_parser(key, workdir)
    kept = workdir / "tests" / f"{key}.json"
    tested = json.loads(kept.read_text(encoding="utf-8")) if kept.exists() else {}
    if tested.get("sha") != sha or tested.get("url") != a.url or not tested.get("passed"):
        raise ScoutError("This parser has not passed `test` for this address. Run test first.")
    if tested.get("witnesses") and not getattr(a, "known", False):
        import witness
        if not a.seen:
            raise ScoutError("Not saved: pass --seen with your own reading of the records the test showed at its end.")
        apart = witness.differences(tested["witnesses"], witness.told(a.seen))
        hidden = witness.unseen(tested["witnesses"], witness.told(a.seen))
        for x in hidden:
            print(f"Note: {x}")
        if apart:
            print("Not saved. Your reading and the parser's differ:")
            for x in apart:
                print(f"- {x}")
            print("Look at the page (`look RECORD_URL WORD`). If the parser is wrong, correct it, `test`, and check the other records for the same mistake; if you were, save again with the right value.")
            return 1
    old_dir = site_dir(key, workdir)
    old = read_checks(old_dir)
    if old and not a.accept_changes:
        f = Fetcher(a.url, key=a.key)
        problems, _, _ = run_checks(f, make(f), old, list(old["start_urls"]), workdir, strict=True)
        if problems:
            print(json.dumps({"saved": False, "problems": problems}, indent=2, ensure_ascii=False))
            return 1
    elif old:  # new baseline, but what the user corrected stays true
        f = Fetcher(a.url, key=a.key)
        problems = run_checks(f, make(f), {**old, "products": {}}, [], workdir)[0]
        problems = [p for p in problems if p.startswith("Correction")]
        if problems:
            print(json.dumps({"saved": False, "problems": problems}, indent=2, ensure_ascii=False))
            return 1
    folder = workdir / "sites" / key
    source = path.read_bytes()
    if old_dir and old_dir != folder:
        shutil.copytree(old_dir, folder, dirs_exist_ok=True)
    folder.mkdir(parents=True, exist_ok=True)
    current = folder / "parser.py"
    if current.exists() and current.read_bytes() != source:
        shutil.copy(current, folder / "parser.previous.py")
    current.write_bytes(source)
    filled = tuple(tested["columns"]) or FILLED
    baseline = {p["url"]: {k: p[k] for k in (*filled, *(() if tested["columns"] else ("sizes",))) if p.get(k)} for p in tested["products"][::max(1, len(tested["products"]) // 10)][:10]}
    write_checks(folder, {"start_urls": {**old.get("start_urls", {}), a.url: tested["discovered"]}, "waived": tested["waived"], **({"sure": tested["sure"]} if tested.get("sure") else {}),
                          "columns": list(tested["columns"]), "products": baseline, "corrections": old.get("corrections", []),
                          "history": old.get("history", []) + [{"at": now(), "what": "saved again" if old else "saved"}]})
    notes = folder / "SKILL.md"
    if not notes.exists():
        notes.write_text(SITE_NOTES.format(key=key, slug=re.sub(r"[^a-z0-9]+", "-", key), notes=a.notes or "(Write here what is particular to this site.)"), encoding="utf-8")
    elif a.notes:
        notes.write_text(notes.read_text(encoding="utf-8").rstrip() + f"\n- {now()[:10]}: {a.notes}\n", encoding="utf-8")
    draft_path(key, workdir).unlink(missing_ok=True)
    forget_pages(key, workdir)
    shared = share(folder)
    print(f"Saved {folder} with {len(baseline)} known records and {len(old.get('corrections', []))} corrections.")
    print(f"To correct it later, copy its parser.py to {draft_path(key, workdir)}, change it there, then `test` and `save`.")
    print(f"In the library, so any folder or agent on this computer can reuse it: {shared}" if shared else f"The library {library()} is not writable here: only this folder has it.")
    if "(Write here what is particular" in notes.read_text(encoding="utf-8"):
        print(f"Write its notes in {notes}, or pass --notes.")
    return 0


def cmd_correct(a, workdir):
    """Record what the right value is, so every later check and repair must reproduce it."""
    folder, checks = saved_site(a.url, workdir)
    try:
        value = json.loads(a.value) if a.field == "colors" else a.value
    except ValueError:
        raise ScoutError('colors needs a JSON list, such as ["Azul"]')
    if not checks.get("columns") and a.field not in CORRECTABLE or checks.get("columns") and a.field not in checks["columns"]:
        raise ScoutError(f"--field must be one of {', '.join(checks.get('columns') or CORRECTABLE)}")
    mine = workdir / "sites" / folder.name
    if folder != mine:
        shutil.copytree(folder, mine, dirs_exist_ok=True)
    others = [c for c in checks.get("corrections", []) if (c["url"], c["field"]) != (a.url, a.field)]
    checks["corrections"] = others + [{"url": a.url, "field": a.field, "value": value, "why": a.why}]
    checks["history"] = checks.get("history", []) + [{"at": now(), "what": "corrected"}]
    write_checks(mine, checks)
    share(mine)
    print(f"Recorded. {folder.name} now has {len(checks['corrections'])} correction(s) to pass.")
    return 0


def cmd_crawl(a, workdir):
    f = Fetcher(a.url, key=a.key)
    forget_pages(f.key, workdir)
    cls, sha, _ = load_parser(f.key, workdir)
    db = open_db(workdir)
    parser, listed = cls(f), None
    checks = {} if draft_path(f.key, workdir).exists() else read_checks(site_dir(f.key, workdir))
    if a.url in checks.get("start_urls", {}):
        problems, _, found = run_checks(f, parser, checks, [a.url], workdir)
        if problems:
            raise ScoutError("The site changed and its parser needs repair:\n- " + "\n- ".join(problems) + f"\nRun `repair {a.url}`.")
        listed = found[a.url]
        print("Site check passed", flush=True)
    elif not db.execute("SELECT 1 FROM test_pass WHERE start_url=? AND parser_sha=?", (a.url, sha)).fetchone():
        raise ScoutError("This parser has not passed `test` for this address. Run test first.")
    recent = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat(timespec="seconds")
    row = db.execute("SELECT id FROM run WHERE start_url=? AND parser_sha=? AND finished IS NULL AND started>? ORDER BY id DESC",
                     (a.url, sha, recent)).fetchone()
    if row:
        run = row[0]
        db.execute("UPDATE item SET status='pending' WHERE run_id=? AND status='failed'", (run,))
        db.commit()
        print(f"Resuming run {run}", flush=True)
    else:
        items, banners = listed or discover(parser, a.url, f.robots), [] if columns_of(parser) else banners_of(parser, a.url)
        before = db.execute("SELECT id FROM run WHERE start_url=? AND parser_sha=? AND finished IS NOT NULL ORDER BY id DESC", (a.url, sha)).fetchone()
        same = {(u, c): d for u, c, d in db.execute("SELECT url,changed,data FROM item WHERE run_id=? AND status='ok' AND changed IS NOT NULL", before)} if before else {}
        with db:
            run = db.execute("INSERT INTO run(site,start_url,parser_sha,started) VALUES(?,?,?,?)", (f.key, a.url, sha, now())).lastrowid
            for x in items:  # what the list already told us, and what has not changed since the last crawl, needs no request
                data = json.dumps(read_record(parser, x), ensure_ascii=False) if x.get("record") is not None else same.get((x["url"], x.get("changed")))
                db.execute("INSERT INTO item(run_id,url,changed,status,data) VALUES(?,?,?,?,?)", (run, x["url"], x.get("changed"), "ok" if data else "pending", data))
            db.executemany("INSERT INTO banner VALUES(?,?)", [(run, json.dumps(b, ensure_ascii=False)) for b in banners])
    todo = [r[0] for r in db.execute("SELECT url FROM item WHERE run_id=? AND status='pending'", (run,))]
    streak = 0
    for i, u in enumerate(todo, 1):
        try:
            data, status, error = json.dumps(read_record(parser, {"url": u}), ensure_ascii=False), "ok", None
            streak = 0
        except Closed as e:  # this record only: the others are still open
            data, status, error, streak = None, "closed", str(e), 0
        except Blocked:
            raise
        except Exception as e:
            gone = _gone(e)
            data, status, error = None, "gone" if gone else "failed", f"{type(e).__name__}: {e}"
            streak = 0 if gone else streak + 1
        with db:
            db.execute("UPDATE item SET status=?,error=?,data=? WHERE run_id=? AND url=?", (status, error, data, run, u))
        if streak >= MAX_CONSECUTIVE_FAILURES:
            raise ScoutError(f"{streak} failures in a row, last: {error}. Run crawl again to resume.")
        if i % 25 == 0:
            print(f"{i}/{len(todo)}", flush=True)
    counts = dict(db.execute("SELECT status,count(*) FROM item WHERE run_id=? GROUP BY status", (run,)))
    if counts.get("closed"):
        why = db.execute("SELECT error FROM item WHERE run_id=? AND status='closed'", (run,)).fetchone()[0]
        if not counts.get("ok"):
            raise Blocked(why)
        print(f"Left out: {counts['closed']} records ({why}). Tell the user.")
    complete = counts.get("failed", 0) <= .02 * sum(counts.values())
    if complete:
        with db:
            db.execute("UPDATE run SET finished=? WHERE id=?", (now(), run))
    failed = db.execute("SELECT url,error FROM item WHERE run_id=? AND status='failed'", (run,)).fetchall()
    print(json.dumps({"run": run, "complete": complete, "counts": counts, "requests": f.requests, "failures": failed[:20]}, indent=2))
    if complete and a.url in checks.get("start_urls", {}) and sum(counts.values()) > checks["start_urls"][a.url]:
        home = site_dir(f.key, workdir)
        if ROOT not in home.parents:  # the test saw only the first lists: from now on a check knows the full number
            checks["start_urls"][a.url] = sum(counts.values())
            write_checks(home, checks)
    if complete:
        previous = db.execute("SELECT id FROM run WHERE start_url=? AND id<? AND finished IS NOT NULL ORDER BY id DESC", (a.url, run)).fetchone()
        items, columns = run_items(db, run), columns_of(parser)
        print(f"{len(items)} records in {write_records(items, columns, a.url, f.key, workdir)}", flush=True)
        if previous:
            d = diff(db, run, previous[0])
            print(f"Since the last crawl: {len(d['new'])} new, {len(d['removed'])} removed, {len(d['changes'] if columns else d['price_changes'])} changed", flush=True)
        if not a.no_photos:
            write_records(items, columns, a.url, f.key, workdir, download=True, gallery=a.gallery)
    return 0 if complete else 1


def write_records(items, columns, url, key, workdir, download=False, gallery=False, xlsx=False):
    """The CSV of a crawl. `download` first gets the photos that are not here yet: the main one of each record, or with `gallery` all."""
    import photos
    album, file = photos.Photos(url, workdir, key), workdir / "reports" / f"{key}.csv"
    records = [{"site": key, **r} for r in items.values()]
    try:
        if download:
            album.collect(records, f"scout.py photos {url}" + (" --gallery" if gallery else ""), gallery)
    finally:  # stopped halfway, the table still names the photos that are here
        album.label(records)
        seen = any(photos.address(r) for r in records)
        more = ["image_files"] if any(len(r["image_files"]) > 1 for r in records) else []
        cols = [*columns, *(["image_file"] if seen else []), *more, "url"] if columns else ["site", *PRODUCT_COLUMNS, *more]
        if xlsx:
            from table import write_xlsx
            file = file.with_suffix(".xlsx")
            file.parent.mkdir(parents=True, exist_ok=True)
            write_xlsx(file, records, [c for c in cols if any(r.get(c) not in (None, "", []) for r in records)])
        else:
            write_rows(file, records, cols)
    return file


def cmd_photos(a, workdir):
    """Download the photos of the last crawl that are not here yet."""
    _, items, columns = last_crawl(a, workdir)
    import photos
    if not any(photos.address(r) for r in items.values()):
        raise ScoutError("These records have no image column. To add one: `draft URL --again --fields ...,image`.")
    write_records(items, columns, a.url, a.key, workdir, download=True, gallery=a.gallery)
    return 0


def cell(v):
    v = json.dumps(v, ensure_ascii=False) if isinstance(v, dict) else "; ".join(map(str, v)) if isinstance(v, list) else v
    # Site text is untrusted: keep a spreadsheet from running it as a formula.
    return "'" + v if isinstance(v, str) and v[:1] in tuple("=+-@\t\r") and v else v


def write_rows(file, rows, cols):
    file.parent.mkdir(parents=True, exist_ok=True)
    with open(file, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        w.writerows({c: cell(r.get(c)) for c in cols} for r in rows)


PRODUCT_COLUMNS = ["title", "style_ref", "category", "category_group", "price", "price_original", "discount_pct", "currency", "available",
                   "colors", "color_groups", "sizes", "sizes_available", "composition", "fibres", "origin", "published_at", "tags", "url", "image", "image_file"]


def run_items(db, run):
    out = {u: json.loads(d) for u, d in db.execute("SELECT url,data FROM item WHERE run_id=? AND status='ok'", (run,))}
    for p in (p for p in out.values() if "composition" in p and "discount_pct" in p):  # derived again here so a better reader improves past crawls
        p["fibres"] = fibres(p.get("composition"))
    return out


def diff(db, run, previous):
    new, old = run_items(db, run), run_items(db, previous)
    known = {u for (u,) in db.execute("SELECT url FROM item WHERE run_id=?", (run,))}
    before = {u for (u,) in db.execute("SELECT url FROM item WHERE run_id=?", (previous,))}
    return {"new": [u for u in new if u not in before], "removed": [u for u in old if u not in known],
            "price_changes": [{"url": u, "from": old[u]["price"], "to": p["price"]} for u, p in new.items() if u in old and "discount_pct" in p and old[u].get("price") != p["price"]],
            "changes": [{"url": u, "field": k, "from": old[u].get(k), "to": v} for u, p in new.items() if u in old and "discount_pct" not in p for k, v in p.items() if old[u].get(k) != v]}


def cmd_report(a, workdir):
    db, out_dir = open_db(workdir), workdir / "reports"
    out_dir.mkdir(exist_ok=True)
    mapping = json.loads(Path(a.mapping).read_text(encoding="utf-8")) if a.mapping else {}
    runs = defaultdict(list)
    for rid, site, start, done in db.execute("SELECT id,site,start_url,finished FROM run WHERE finished IS NOT NULL ORDER BY id DESC"):
        runs[(site, start)].append((rid, done))
    if not runs:
        raise ScoutError("No finished crawl yet.")
    result, rows, unmapped = {}, [], {"category": Counter(), "color": Counter()}

    def label(kind, value):
        table = mapping.get(kind, {})
        if value not in table:
            unmapped[kind][value] += 1
        return table.get(value, value)

    import photos
    for (site, start), history in runs.items():
        items = run_items(db, history[0][0])
        products = list(items.values())
        photos.Photos(start, workdir, site).label(products)
        if products and "discount_pct" not in products[0]:
            result[start] = {"start_url": start, "crawled": history[0][1], "records": len(products), "rows": str(out_dir / f"{site}.csv")}
            if len(history) > 1:
                result[start]["since_last_crawl"] = {"previous": history[1][1], **diff(db, history[0][0], history[1][0])}
            continue
        cats, colors, fabric, with_fabric = defaultdict(list), Counter(), Counter(), 0
        for p in products:
            p["category_group"] = label("category", p.get("category") or "(none)") or "(excluded)"
            p["color_groups"] = sorted({g for g in (label("color", c) for c in p.get("colors") or []) if g})
            cats[p["category_group"]].append(p)
            colors.update(p["color_groups"])
            if p["fibres"]:
                with_fabric += 1
                fabric.update(p["fibres"].keys())
            rows.append({"site": site, **p})
        sale = [p for p in products if p["discount_pct"]]

        def prices(ps):
            v = sorted(p["price"] for p in ps)
            return {"products": len(ps), "styles": len({p.get("style_ref") or p["url"] for p in ps}),
                    "min": v[0], "median": round(statistics.median(v), 2), "max": v[-1],
                    "on_sale": sum(1 for p in ps if p["discount_pct"])}

        entry = {"start_url": start, "crawled": history[0][1], "currencies": sorted({p["currency"] for p in products}),
                 "all": prices(products), "by_category": {k: prices(v) for k, v in sorted(cats.items(), key=lambda x: -len(x[1]))},
                 "sale": {"products": len(sale), "share": round(len(sale) / len(products), 3),
                          "median_discount_pct": statistics.median(p["discount_pct"] for p in sale) if sale else 0,
                          "depths": dict(sorted(Counter(f"{int(p['discount_pct'] // 10) * 10}s%" for p in sale).items()))},
                 "fully_sold_out": sum(1 for p in products if not p["available"]),
                 "published_by_month": dict(sorted(Counter((p.get("published_at") or "unknown")[:7] for p in products).items())[-12:]),
                 "colors": colors.most_common(25),
                 "fibres": {"products_with_parsed_fabric": with_fabric, "products_containing": fabric.most_common(20)},
                 "origins": Counter(p["origin"] for p in products if p.get("origin")).most_common(10),
                 "banners": [json.loads(d) for (d,) in db.execute("SELECT data FROM banner WHERE run_id=?", (history[0][0],))]}
        if len(history) > 1:
            entry["since_last_crawl"] = {"previous": history[1][1], **diff(db, history[0][0], history[1][0])}
        result[start] = entry
    write_rows(out_dir / "products.csv", rows, ["site", *PRODUCT_COLUMNS])
    payload = json.dumps({"sites": result, "unmapped": {k: v.most_common() for k, v in unmapped.items()}}, indent=2, ensure_ascii=False)
    (out_dir / "report.json").write_text(payload, encoding="utf-8")
    print(f"Wrote {out_dir / 'report.json'} and {out_dir / 'products.csv'} ({len(rows)} products)")
    return 0


def cmd_library(a, workdir):
    """The sites already solved, here and in the library."""
    seen = {}
    for base in (workdir / "sites", library(), ROOT / "sites"):
        for f in sorted(base.glob("*/parser.py")) if base.is_dir() else []:
            seen.setdefault(f.parent.name, site_dir(f.parent.name, workdir))
    for name, folder in sorted(seen.items()):
        c = read_checks(folder)
        print(f"{name}: {', '.join(c.get('columns') or ['store products'])}. {', '.join(f'{u} ({n})' for u, n in c.get('start_urls', {}).items())}. Saved {saved_at(folder)[:10]}. {folder}")
    print(f"{len(seen)} solved. Library: {library()}")
    return 0


def last_crawl(a, workdir):
    """The records of the last finished crawl of this address, and its columns if it is no store."""
    db = open_db(workdir)
    row = db.execute("SELECT id FROM run WHERE site=? AND start_url=? AND finished IS NOT NULL ORDER BY id DESC", (a.key, a.url)).fetchone()
    if not row:
        raise ScoutError("No finished crawl of this address yet.")
    make, _, _ = load_parser(a.key, workdir)
    return db, run_items(db, row[0]), columns_of(make(None))


def cmd_export(a, workdir):
    """The last crawl as a CSV or an Excel file."""
    _, items, columns = last_crawl(a, workdir)
    file = write_records(items, columns, a.url, a.key, workdir, xlsx=a.format == "xlsx")
    print(f"{len(items)} records in {file}")
    return 0


def cmd_dashboard(a, workdir):
    """Build the visual page of the last crawl of one site."""
    import page
    db, items, columns = last_crawl(a, workdir)
    if not items:
        raise ScoutError("The last crawl read no records.")
    read = lambda f: json.loads(Path(f).read_text(encoding="utf-8")) if f else {}
    result = page.build(db, workdir, a.key, None, read(a.mapping), read(a.findings), read(a.brand), a.lang, columns=list(columns or []), url=a.url,
                        out=workdir / "dashboards" / a.key, log=lambda *x, **k: print(*x, file=sys.stderr, **k))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def cmd_page(a, workdir):
    import page
    read = lambda f: json.loads(Path(f).read_text(encoding="utf-8"))
    result = page.build(open_db(workdir), workdir, a.own, a.rival, read(a.mapping), read(a.findings), read(a.brand) if a.brand else {}, a.lang,
                        log=lambda *x, **k: print(*x, file=sys.stderr, **k))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="scout", description=__doc__)
    ap.add_argument("--workdir", type=Path, default=Path("scout-data"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("draft", cmd_draft), ("look", cmd_look), ("inspect", cmd_inspect), ("test", cmd_test), ("check", cmd_check), ("save", cmd_save),
                     ("correct", cmd_correct), ("repair", cmd_repair), ("crawl", cmd_crawl), ("photos", cmd_photos), ("export", cmd_export), ("dashboard", cmd_dashboard)):
        s = sub.add_parser(name, help=(fn.__doc__ or "").split("\n")[0] or None)
        s.add_argument("url")
        s.set_defaults(fn=fn)
        if name in ("test", "draft"):
            s.add_argument("--allow-missing", nargs="*", default=[], metavar="FIELD", help="fields the site really does not publish")
            s.add_argument("--sure", metavar="WHY", help="accept what the test says the parser misses, after looking at the pages; the reason is kept")
        if name == "draft":
            s.add_argument("--fields", help="for a site that isn't a store: the columns to read, such as title,company,location; the first names the record")
            s.add_argument("--data", help="JSON address that lists the records, such as /api/items?page={page}")
            s.add_argument("--again", action="store_true", help="write a new parser for a site that has one")
        elif name == "look":
            s.add_argument("words", nargs="*", help="show only where these texts are")
            s.add_argument("--limit", type=int, default=30)
            s.add_argument("--html", metavar="CSS", help="print the elements that match, with their attributes")
        elif name == "save":
            s.add_argument("--allow-missing", nargs="*", help=argparse.SUPPRESS)  # kept from the test already
            s.add_argument("--notes", help="what is particular to this site, in your own words")
            s.add_argument("--seen", metavar="JSON", help="your own reading of the records the test showed: a JSON list, or a file with one")
            s.add_argument("--accept-changes", action="store_true", help="replace the known records; only after the user agrees")
        elif name == "crawl":
            s.add_argument("--no-photos", action="store_true", help="leave out the photos; `photos URL` gets them later")
        if name in ("crawl", "photos"):
            s.add_argument("--gallery", action="store_true", help="every photo of each record, not only the main one")
        elif name == "export":
            s.add_argument("--format", choices=["csv", "xlsx"], default="csv")
        elif name == "dashboard":
            s.add_argument("--mapping", help="JSON: {category: {raw: group}, color: {raw: group}, color_css: {group: color}}")
            s.add_argument("--findings", help="JSON: names, title, lead, figures, points, method")
            s.add_argument("--brand", help="JSON with the site's logo, fonts and colors")
            s.add_argument("--lang", choices=["es", "en"], default="es")
        elif name == "correct":
            s.add_argument("--field", required=True)
            s.add_argument("--value", required=True)
            s.add_argument("--why", required=True)
    sub.add_parser("library", help="the sites already solved").set_defaults(fn=cmd_library)
    s = sub.add_parser("report")
    s.add_argument("--mapping", help="JSON: {category: {raw: group}, color: {raw: group}}")
    s.set_defaults(fn=cmd_report)
    s = sub.add_parser("page", help="build the comparison page")
    s.add_argument("--own", required=True, help="the user's own site, such as mystore.com")
    s.add_argument("--rival", required=True)
    s.add_argument("--mapping", required=True)
    s.add_argument("--findings", required=True)
    s.add_argument("--brand", help="JSON with the own store's logo, fonts and colors")
    s.add_argument("--lang", choices=["es", "en"], default="es")
    s.set_defaults(fn=cmd_page)
    a = ap.parse_args(argv)
    try:
        if getattr(a, "url", None):
            a.key = solution(a.url, a.workdir)
        return a.fn(a, a.workdir)
    except ScoutError as e:
        print(f"STOPPED ({'Blocked' if isinstance(e, Blocked) else type(e).__name__}): {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    # Parsers import `scout`: make that this module, so exception classes match.
    sys.modules["scout"] = sys.modules["__main__"]
    sys.exit(main())
