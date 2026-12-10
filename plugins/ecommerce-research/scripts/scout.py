#!/usr/bin/env python3
"""Ecommerce Research: robots-aware store crawler. Standard library only, Python 3.9+."""
from __future__ import annotations

import argparse, csv, gzip, hashlib, html, io, json, re, shutil, sqlite3, statistics, sys, time
import urllib.error, urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

AGENT = "EcommerceResearch"
USER_AGENT = f"{AGENT}/0.1 (agent-initiated; read-only catalog research)"
MIN_DELAY = 1.0
MAX_WAIT = 120
MAX_BYTES = 15_000_000
MAX_CONSECUTIVE_FAILURES = 5
REQUIRED = {"title": .95, "price": .95, "currency": .95, "image": .95,
            "category": .8, "colors": .8, "composition": .8, "style_ref": .8}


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
    """The only way out to the network. Parsers receive this and nothing else."""

    def __init__(self, start_url):
        if urlsplit(start_url).scheme not in ("http", "https") or not site_key(start_url):
            raise ScoutError(f"Not a web address: {start_url}")
        self.key = site_key(start_url)
        self._opener = urllib.request.build_opener(_NoRedirect)
        self._last, self._delay, self.requests = 0.0, MIN_DELAY, 0
        self._robots = None
        p = urlsplit(start_url)
        try:
            self.robots_text = self._get(f"{p.scheme}://{p.netloc}/robots.txt")[0]
        except HttpError as e:
            if e.status >= 500:
                raise Blocked(f"robots.txt unavailable (HTTP {e.status}); crawling is not allowed until it answers")
            self.robots_text = ""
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

    def _get(self, url, binary=False):
        for _ in range(6):
            if site_key(url) != self.key or urlsplit(url).scheme not in ("http", "https"):
                raise Blocked(f"Refusing to leave {self.key}: {url}")
            if self._robots is not None and not self._robots.allowed(url):
                raise Blocked(f"robots.txt disallows {url}")
            body, charset, location = self._once(url)
            if location is None:
                return (body if binary else body.decode(charset, "replace")), url
            url = urljoin(url, location)
        raise ScoutError(f"Too many redirects: {url}")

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
                    if len(raw) > MAX_BYTES:
                        raise ScoutError(f"Response over {MAX_BYTES} bytes: {url}")
                    return raw, r.headers.get_content_charset() or "utf-8", None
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


# HTML helpers for parsers
def visible_lines(markup):
    markup = re.sub(r"<(script|style|template|noscript)\b[\s\S]*?</\1>", "", markup)
    text = html.unescape(re.sub(r"<[^>]+>", "\n", markup))
    return [x for x in (re.sub(r"\s+", " ", l).strip() for l in text.split("\n")) if x]


LABELS = re.compile(r"\b(?:tejidos?|exterior|interior|principal|secundario|desmontable|forro|relleno|cuerpo|mangas?|outer|shell|lining)\b", re.I)


def fibres(raw):
    """Outer fabric as {fibre: percent}. Accepts '83% Viscosa' and 'Viscosa 83%'. Empty unless it totals 100."""
    # Drop labels such as 'FORRO:'. One word, or a run of capitals: a longer match would eat the fibre before it.
    raw = re.sub(r"(?:[A-ZÀ-Ý]+ )*[A-ZÀ-Ý]+\s*:|[^\W\d]+\s*:", " ", raw or "")
    raw = LABELS.sub(" . ", raw)
    num, word = r"(\d{1,3}(?:[.,]\d+)?)\s*%", r"([^\W\d]+(?: [^\W\d]+)*)"
    lead = re.search(r"[^\W_]", raw)
    if lead and lead.group().isdigit():
        pairs = re.findall(num + r"\s*(?:de )?" + word, raw)
    else:
        pairs = [(n, w) for w, n in re.findall(word + r"\s*" + num, raw)]
    out, total = defaultdict(float), 0.0
    for n, w in pairs:
        out[w.lower()] += float(n.replace(",", "."))
        total += float(n.replace(",", "."))
        if total >= 99.5:
            break
    return dict(out) if abs(total - 100) <= .5 else {}


# A site skill is a folder: parser.py, checks.json (known-good products) and SKILL.md (notes).
# A draft in workdir/parsers wins over it while being written or repaired; `save` turns the draft into the skill.
# The user's folder wins over the bundled one, which updates replace.
def draft_path(key, workdir):
    return workdir / "parsers" / f"{key}.py"


def site_dir(key, workdir):
    for folder in (workdir / "sites" / key, ROOT / "sites" / key):
        if (folder / "parser.py").exists():
            return folder
    return None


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
    for shared in ("shopify.py", "scout.py", "sandbox.py"):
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
    return db


def discover(parser, url):
    urls = list(dict.fromkeys(parser.discover(url)))
    if not urls:
        raise ScoutError(f"No products found from {url}")
    return urls


def read_product(parser, url):
    p = parser.parse(url)
    p["url"] = url
    p["fibres"] = fibres(p.get("composition"))
    original = p.get("price_original")
    if not original or not p.get("price") or original <= p["price"]:
        p["price_original"] = None
    p["discount_pct"] = round(100 * (1 - p["price"] / p["price_original"]), 1) if p["price_original"] else 0
    return p


def cmd_inspect(a, workdir):
    f = Fetcher(a.url)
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


def cmd_test(a, workdir):
    f = Fetcher(a.url)
    cls, sha, path = load_parser(f.key, workdir)
    parser = cls(f)
    urls = discover(parser, a.url)
    step = max(1, len(urls) / 20)
    sample = [urls[int(i * step)] for i in range(min(20, len(urls)))]
    products, errors = [], []
    for u in sample:
        try:
            products.append(read_product(parser, u))
        except Blocked:
            raise
        except Exception as e:
            errors.append(f"{u}: {type(e).__name__}: {e}")
    banners = parser.banners(a.url)
    waived = sorted({*a.allow_missing, *read_checks(site_dir(f.key, workdir)).get("waived", [])})
    fields, failures = {}, []
    for name, need in REQUIRED.items():
        missing = [p["url"] for p in products if not p.get(name)]
        share = 1 - (len(missing) + len(errors)) / len(sample)
        fields[name] = {"filled": f"{share:.0%}", "needed": f"{need:.0%}", "missing": missing}
        if share < need and name not in waived:
            failures.append(name)
    unread = [p["composition"] for p in products if "%" in (p.get("composition") or "") and not p["fibres"]]
    if len(unread) > .2 * len(sample):
        failures.append("fibres")
    ok = not failures and len(errors) <= 1
    if ok:
        with open_db(workdir) as db:
            db.execute("INSERT OR REPLACE INTO test_pass VALUES(?,?,?)", (a.url, sha, now()))
        kept = workdir / "tests"
        kept.mkdir(exist_ok=True)
        (kept / f"{f.key}.json").write_text(json.dumps({"url": a.url, "sha": sha, "discovered": len(urls), "waived": waived,
                                                        "products": products}, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"passed": ok, "failing_fields": failures, "errors": errors, "parser": str(path),
                      "discovered": len(urls), "tested": len(sample), "fields": fields, "unread_fabrics": unread,
                      "banners": banners, "products": products}, indent=2, ensure_ascii=False))
    return 0 if ok else 1


# Health checks on a saved site. Prices and stock may move; a field going empty, or the same field changing on
# most products at once, means the site changed under the parser.
STABLE = ("title", "currency", "category", "style_ref", "colors", "composition")
FILLED = STABLE + ("price", "image")
CORRECTABLE = ("title", "category", "style_ref", "colors", "composition", "origin", "currency")


def run_checks(f, parser, checks, start_urls, workdir):
    """Returns (problems, notes, {start_url: product urls}). Raises when the site refuses or is down: not the parser's fault."""
    problems, notes, found = [], [], {}

    def attempt(work):
        try:
            return work(), None
        except (Blocked, NetworkError):
            raise
        except HttpError as e:
            if e.status >= 500:
                raise
            return None, e
        except Exception as e:
            return None, e

    for u in start_urls:
        urls, err = attempt(lambda: discover(parser, u))
        was = checks["start_urls"][u]
        if err:
            problems.append(f"Finding products from {u}: {err}")
        elif len(urls) < was / 2:
            problems.append(f"{u} lists {len(urls)} products, was {was}")
        if urls:
            found[u] = urls
    lost, changed, errors, ratios, alive, look = Counter(), Counter(), [], [], 0, []
    for url, was in checks["products"].items():
        p, err = attempt(lambda: read_product(parser, url))
        if isinstance(err, HttpError) and err.status in (404, 410):
            notes.append(f"No longer sold: {url}")
            continue
        alive += 1
        if err:
            errors.append(f"{url}: {type(err).__name__}: {err}")
            look.append(url)
            continue
        gone = [k for k in FILLED if was.get(k) and not p.get(k)]
        diff_ = [k for k in STABLE if was.get(k) and p.get(k) and p[k] != was[k]]
        lost.update(gone)
        changed.update(diff_)
        if gone or diff_:
            look.append(url)
        if was.get("price") and p.get("price"):
            ratios.append(p["price"] / was["price"])
    if alive < 3:
        problems.append(f"Only {alive} of the known products still exist. Run test and save to pick new ones.")
    if len(errors) > .2 * alive:
        problems.append(f"{len(errors)} of {alive} known products cannot be read, such as {errors[0]}")
    problems += [f"{k} is empty on {n} of {alive} known products" for k, n in lost.items() if n > .2 * alive]
    problems += [f"{k} reads differently on {n} of {alive} known products" for k, n in changed.items() if n > .5 * alive]
    if ratios and not .25 < statistics.median(ratios) < 4:
        problems.append(f"Prices are {statistics.median(ratios):.2g} times what they were")
    for c in checks.get("corrections", []):
        p, err = attempt(lambda: read_product(parser, c["url"]))
        if isinstance(err, HttpError) and err.status in (404, 410):
            notes.append(f"Correction can no longer be tested, product gone: {c['url']}")
        elif err or p.get(c["field"]) != c["value"]:
            problems.append(f"Correction broken ({c['why']}): {c['field']} of {c['url']} should be {c['value']!r}, got {str(err) if err else repr(p.get(c['field']))}")
            look.append(c["url"])
    if problems:
        sample = workdir / "samples" / f.key
        sample.mkdir(parents=True, exist_ok=True)
        for i, u in enumerate(dict.fromkeys(look)):
            if i == 3:
                break
            page, _ = attempt(lambda: f.get(u))
            if page:
                (sample / f"broken-{i + 1}.html").write_text(page, encoding="utf-8")
                notes.append(f"Saved {u} as {sample / f'broken-{i + 1}.html'}")
    return problems, notes, found


def saved_site(url, workdir):
    folder = site_dir(site_key(url), workdir)
    checks = read_checks(folder)
    if not checks:
        raise ScoutError(f"No site skill saved for {site_key(url)}.")
    return folder, checks


def cmd_check(a, workdir):
    _, checks = saved_site(a.url, workdir)
    f = Fetcher(a.url)
    make, _, path = load_parser(f.key, workdir)
    starts = [a.url] if a.url in checks["start_urls"] else list(checks["start_urls"])
    problems, notes, found = run_checks(f, make(f), checks, starts, workdir)
    print(json.dumps({"status": "broken" if problems else "healthy", "parser": str(path), "problems": problems, "notes": notes,
                      "listed": {u: len(v) for u, v in found.items()}}, indent=2, ensure_ascii=False))
    return 1 if problems else 0


SITE_NOTES = """---
name: store-{slug}
description: How to crawl {key}. Use when scraping, refreshing or comparing {key}.
---

# {key}

Run by the scrape-store skill. `parser.py` reads the site, `checks.json` proves it still works.

## How this site works

(Write here what is particular to this store.)

## What went wrong before

(One line per correction or repair: what was wrong, and what fixed it.)
"""


def cmd_save(a, workdir):
    """Turn a tested parser into the site skill. For a site already saved, it must also pass that site's checks."""
    key = site_key(a.url)
    make, sha, path = load_parser(key, workdir)
    kept = workdir / "tests" / f"{key}.json"
    tested = json.loads(kept.read_text(encoding="utf-8")) if kept.exists() else {}
    if tested.get("sha") != sha or tested.get("url") != a.url:
        raise ScoutError("This parser has not passed `test` for this address. Run test first.")
    old_dir = site_dir(key, workdir)
    old = read_checks(old_dir)
    if old and not a.accept_changes:
        f = Fetcher(a.url)
        problems, _, _ = run_checks(f, make(f), old, list(old["start_urls"]), workdir)
        if problems:
            print(json.dumps({"saved": False, "problems": problems}, indent=2, ensure_ascii=False))
            return 1
    elif old:  # new baseline, but what the user corrected stays true
        f = Fetcher(a.url)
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
    baseline = {p["url"]: {k: p[k] for k in FILLED if p.get(k)} for p in tested["products"][::max(1, len(tested["products"]) // 10)][:10]}
    write_checks(folder, {"start_urls": {**old.get("start_urls", {}), a.url: tested["discovered"]}, "waived": tested["waived"],
                          "products": baseline, "corrections": old.get("corrections", []),
                          "history": old.get("history", []) + [{"at": now(), "what": "saved again" if old else "saved"}]})
    notes = folder / "SKILL.md"
    new_notes = not notes.exists()
    if new_notes:
        notes.write_text(SITE_NOTES.format(key=key, slug=re.sub(r"[^a-z0-9]+", "-", key)), encoding="utf-8")
    draft_path(key, workdir).unlink(missing_ok=True)
    print(json.dumps({"saved": True, "folder": str(folder), "known_products": len(baseline), "corrections": len(old.get("corrections", [])),
                      "notes_to_write": str(notes) if new_notes else None}, indent=2, ensure_ascii=False))
    return 0


def cmd_correct(a, workdir):
    """Record what the right value is, so every later check and repair must reproduce it."""
    folder, checks = saved_site(a.url, workdir)
    try:
        value = json.loads(a.value) if a.field == "colors" else a.value
    except ValueError:
        raise ScoutError('colors needs a JSON list, such as ["Azul"]')
    mine = workdir / "sites" / folder.name
    if folder != mine:
        shutil.copytree(folder, mine, dirs_exist_ok=True)
    others = [c for c in checks.get("corrections", []) if (c["url"], c["field"]) != (a.url, a.field)]
    checks["corrections"] = others + [{"url": a.url, "field": a.field, "value": value, "why": a.why}]
    write_checks(mine, checks)
    print(f"Recorded. {folder.name} now has {len(checks['corrections'])} correction(s) to pass.")
    return 0


def cmd_crawl(a, workdir):
    f = Fetcher(a.url)
    cls, sha, _ = load_parser(f.key, workdir)
    db = open_db(workdir)
    parser, listed = cls(f), None
    checks = {} if draft_path(f.key, workdir).exists() else read_checks(site_dir(f.key, workdir))
    if a.url in checks.get("start_urls", {}):
        problems, _, found = run_checks(f, parser, checks, [a.url], workdir)
        if problems:
            raise ScoutError("The site changed and its parser needs repair:\n- " + "\n- ".join(problems))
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
        urls, banners = listed or discover(parser, a.url), parser.banners(a.url)
        with db:
            run = db.execute("INSERT INTO run(site,start_url,parser_sha,started) VALUES(?,?,?,?)", (f.key, a.url, sha, now())).lastrowid
            db.executemany("INSERT INTO item(run_id,url) VALUES(?,?)", [(run, u) for u in urls])
            db.executemany("INSERT INTO banner VALUES(?,?)", [(run, json.dumps(b, ensure_ascii=False)) for b in banners])
    todo = [r[0] for r in db.execute("SELECT url FROM item WHERE run_id=? AND status='pending'", (run,))]
    streak = 0
    for i, u in enumerate(todo, 1):
        try:
            data, status, error = json.dumps(read_product(parser, u), ensure_ascii=False), "ok", None
            streak = 0
        except Blocked:
            raise
        except Exception as e:
            gone = isinstance(e, HttpError) and e.status in (404, 410)
            data, status, error = None, "gone" if gone else "failed", f"{type(e).__name__}: {e}"
            streak = 0 if gone else streak + 1
        with db:
            db.execute("UPDATE item SET status=?,error=?,data=? WHERE run_id=? AND url=?", (status, error, data, run, u))
        if streak >= MAX_CONSECUTIVE_FAILURES:
            raise ScoutError(f"{streak} failures in a row, last: {error}. Run crawl again to resume.")
        if i % 25 == 0:
            print(f"{i}/{len(todo)}", flush=True)
    counts = dict(db.execute("SELECT status,count(*) FROM item WHERE run_id=? GROUP BY status", (run,)))
    complete = counts.get("failed", 0) <= .02 * sum(counts.values())
    if complete:
        with db:
            db.execute("UPDATE run SET finished=? WHERE id=?", (now(), run))
    print(json.dumps({"run": run, "complete": complete, "counts": counts, "requests": f.requests,
                      "failures": db.execute("SELECT url,error FROM item WHERE run_id=? AND status='failed'", (run,)).fetchall()}, indent=2))
    return 0 if complete else 1


def run_items(db, run):
    out = {u: json.loads(d) for u, d in db.execute("SELECT url,data FROM item WHERE run_id=? AND status='ok'", (run,))}
    for p in out.values():  # derived again here so a better reader improves past crawls
        p["fibres"] = fibres(p.get("composition"))
    return out


def diff(db, run, previous):
    new, old = run_items(db, run), run_items(db, previous)
    known = {u for (u,) in db.execute("SELECT url FROM item WHERE run_id=?", (run,))}
    before = {u for (u,) in db.execute("SELECT url FROM item WHERE run_id=?", (previous,))}
    return {"new": [u for u in new if u not in before], "removed": [u for u in old if u not in known],
            "price_changes": [{"url": u, "from": old[u]["price"], "to": p["price"]} for u, p in new.items() if u in old and old[u]["price"] != p["price"]]}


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

    for (site, start), history in runs.items():
        items = run_items(db, history[0][0])
        products = list(items.values())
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
    cols = ["site", "title", "style_ref", "category", "category_group", "price", "price_original", "discount_pct", "currency", "available",
            "colors", "color_groups", "sizes", "sizes_available", "composition", "fibres", "origin", "published_at", "tags", "url", "image"]

    def cell(v):
        v = json.dumps(v, ensure_ascii=False) if isinstance(v, dict) else "; ".join(map(str, v)) if isinstance(v, list) else v
        # Store text is untrusted: keep a spreadsheet from running it as a formula.
        return "'" + v if isinstance(v, str) and v[:1] in "=+-@\t\r" and v else v

    with open(out_dir / "products.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        w.writerows({c: cell(r.get(c)) for c in cols} for r in rows)
    payload = json.dumps({"sites": result, "unmapped": {k: v.most_common() for k, v in unmapped.items()}}, indent=2, ensure_ascii=False)
    (out_dir / "report.json").write_text(payload, encoding="utf-8")
    print(f"Wrote {out_dir / 'report.json'} and {out_dir / 'products.csv'} ({len(rows)} products)")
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
    for name, fn in (("inspect", cmd_inspect), ("test", cmd_test), ("check", cmd_check), ("save", cmd_save),
                     ("correct", cmd_correct), ("crawl", cmd_crawl)):
        s = sub.add_parser(name)
        s.add_argument("url")
        s.set_defaults(fn=fn)
        if name == "test":
            s.add_argument("--allow-missing", nargs="*", default=[], choices=list(REQUIRED), help="fields the site really does not publish")
        elif name == "save":
            s.add_argument("--accept-changes", action="store_true", help="replace the known products; only after the user agrees")
        elif name == "correct":
            s.add_argument("--field", required=True, choices=CORRECTABLE)
            s.add_argument("--value", required=True)
            s.add_argument("--why", required=True)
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
        return a.fn(a, a.workdir)
    except ScoutError as e:
        print(f"STOPPED ({type(e).__name__}): {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    # Parsers import `scout`: make that this module, so exception classes match.
    sys.modules["scout"] = sys.modules["__main__"]
    sys.exit(main())
