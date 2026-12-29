"""Base parser for any site. A site parser subclasses it, says where the records are, and corrects only what it reads wrong."""
from __future__ import annotations

import json, re
from urllib.parse import urljoin, urlsplit

from pages import Page, dig, flat, group, key, names_for, number, unlabel, walk
from scout import Closed, Frozen, HttpError, OffSite, ScoutError

NEXT = re.compile(r"(?:next|siguiente|suivante?|successiv[ao]|weiter|nächste|próxim[ao]|volgende|older|oudere|ältere|äldre|次へ|次の|次ページ|下一页|下一頁|다음|show more|load more|ver más|voir plus|afficher plus|mehr anzeigen|meer (?:tonen|laden)|carregar mais|mostra altri|vis flere|visa fler|næste|neste|nästa|následující|další|następna|więcej|sonraki|seuraava|далі|дальше|далее|следующая|напред|επόμεν\w*|tiếp|berikutnya|sljedeć\w*|naslednja|ďalšia|toliau|järgmine|»|›|→|>)", re.I)


# Numbers in an address that are not pages: another category, another order
NOT_PAGES = re.compile(r"(?:.*cat.*|kat.*|c|id|.*_id|tag|brand|sort|order|lang|year|month|date|size|limit|per_?page|.*view|filter.*|store|shop|type|.*color.*|min.*|max.*)$", re.I)
LIST_PAGE = re.compile(r"/(?:page|pagina|página|pag|seite|strona|sida|side)[/_=-]?\d+(?:\.\w+)?/?$", re.I)


def path_of(url):
    p = urlsplit(url)
    return (p.path or "/") + (f"?{p.query}" if p.query else "")


def page_links(page):
    """Addresses in the main part of a page, or in its JSON when it has none there."""
    def ours(u):
        return urlsplit(u).netloc.removeprefix("www.") == urlsplit(page.url).netloc.removeprefix("www.")
    out = [urljoin(page.url, n.get("href")).split("#")[0] for n in page.nodes("a[href]")]
    out = [u for u in dict.fromkeys(out) if ours(u) and u != page.url]
    if len(out) < 4:
        for blob in page.blobs:
            found = [v for _, v in walk(blob) if isinstance(v, str) and re.match(r"(?:https?://[^/\s]+)?/[^\s<>{}]+$", v) and not re.search(r"\.(?:jpe?g|png|webp|avif|svg|gif|css|js|woff2?|ico)\b", v)]
            out += [u for u in (urljoin(page.url, v) for v in found) if ours(u)]
    return list(dict.fromkeys(out))


def next_page(page, seen, records=None):
    """The address of the following page of a list, or None."""
    here = path_of(page.url)

    def fresh(u):
        u = urljoin(page.url, u).split("#")[0]
        return u if u not in seen and u != page.url and urlsplit(u).netloc == urlsplit(page.url).netloc else None
    for n in page.dom.select("a[rel~=next], link[rel~=next]"):
        if n.get("href") and fresh(n.get("href")):
            return fresh(n.get("href"))
    for n in page.dom.walk():
        for k, v in n.attrs.items():
            if v and re.search(r"next", k) and re.match(r"(?:https?:/)?/\S+$", v) and fresh(v):
                return fresh(v)
    weaker = None
    for n in page.dom.select("a[href]"):
        if n.get("href").startswith(("#", "javascript")) or len(n.text) > 30 or not fresh(n.get("href")) or records and re.fullmatch(records, path_of(fresh(n.get("href")))) and not LIST_PAGE.search(urlsplit(fresh(n.get("href"))).path):
            continue
        alt = " ".join(i.get("alt") or i.get("title") or "" for i in n.select("img")) if not n.text else ""
        name = f"{alt} {n.get('class') or ''} {n.parent.get('class') or '' if n.parent else ''} {n.get('aria-label') or ''} {n.get('title') or ''}"
        text = re.sub(r"\s*(?:page|página|seite|pagina|results|entries|posts)?\s*[»›→>]*$", "", n.text or alt, flags=re.I) or n.text or alt
        if NEXT.fullmatch(text) or re.search(r"(?:^|[\s_-])next\b|siguiente|suivant", name, re.I):
            return fresh(n.get("href"))
        if NEXT.match(text) and len(text.split()) < 4:  # "Next month"
            weaker = weaker or fresh(n.get("href"))
    if weaker:
        return weaker
    for blob in page.blobs:
        for path, v in walk(blob):
            if isinstance(v, str) and key(path.split(".")[-1]) in ("next", "next_page", "next_url", "next_page_url") and re.match(r"(?:https?:/)?/\S+$|\?\S+$", v) and fresh(v):
                return fresh(v)
    # numbered links: the one after this page's number
    m = re.search(r"([?&](?:page|p|pg|paged|pagina|page_num|seite|str|strona|strana|side|sida|sayfa|seite_nr)=|/(?:page|pagina|página|pag|seite|strona|sida|side)[/_=-]?)(\d+)", here)
    if not m:  # /shirts/2, when it links to /shirts/3
        tail = re.search(r"(/)(\d{1,3})/?$", here)
        m = tail if tail and any(n.text.strip("[]() ") == str(int(tail.group(2)) + 1) and path_of(urljoin(page.url, n.get("href"))) == f"{here[:tail.start(2)]}{int(tail.group(2)) + 1}{here[tail.end(2):]}" for n in page.dom.select("a[href]")) else None
    number_now = int(m.group(2)) if m else 1

    def paging(href):  # "2" may also be the switch for two products a row, ?view=grid-2
        u = urlsplit(href)
        return "&".join([u.path, *(x for x in u.query.split("&") if not NOT_PAGES.match(x.split("=")[0]))])
    for n in page.dom.select("a[href]"):
        if n.text.strip("[]() ") == str(number_now + 1) and re.search(rf"(?<!\d){number_now + 1}(?!\d)", paging(n.get("href"))) and fresh(n.get("href")):
            return fresh(n.get("href"))
    # "page 5 of 6" with no link to the sixth
    told = re.search(r"(?:\bof|\bin|\bde|\bsur|\bvon|\bdi|/)\s*(\d+)(?:\s*(?:pages?|páginas?|seiten|pagine))?\b", " ".join(x for x in page.lines if re.search(r"pages?\b|página|seite|pagina", x, re.I) and len(x) < 80)[-80:], re.I)
    if m and told and number_now < int(told.group(1)):
        return fresh(here[:m.start(2)] + str(number_now + 1) + here[m.end(2):])
    return _numbered(page, here, fresh, records)


def _numbered(page, here, fresh, records):
    """The next page whatever its link is called: this address with a number added or raised, linked from below the list."""
    links = [n for n in page.dom.select("a[href]") if not any(a.tag in ("header", "footer") for a in n.ancestors)]
    last = max((i for i, n in enumerate(links) if records and re.fullmatch(records, path_of(urljoin(page.url, n.get("href"))))), default=len(links) - 9)
    now, found, onward = re.split(r"(\d+)", here), [], {}
    for n in links[max(0, last + 1):]:
        u = path_of(urljoin(page.url, n.get("href")))
        if not fresh(u) or len(n.text.split()) > 6 or records and re.fullmatch(records, u) and not LIST_PAGE.search(u):
            continue
        added = re.fullmatch(re.escape(here.rstrip("/")) + r"(?:/?[?&]([\w\[\]]+)=|/([^\W\d]+)[/_-])(\d{1,5})/?", u) or re.fullmatch(re.escape(here.rstrip("/")) + r"/()()(\d{1,3})[/_-]?[^\W\d]+/?", u) or re.fullmatch(re.escape(here.rstrip("/")) + r"/()()(2)/?", u) or re.fullmatch(re.escape(here.rstrip("/")) + r"/[\w-]+/([^\W\d]+)()[=/_-](\d{1,5})/?", u)
        then = re.split(r"(\d+)", u)
        moved = [i for i in range(len(now)) if now[i] != then[i]] if len(now) == len(then) else []
        if added and int(added.group(3)) and not NOT_PAGES.fullmatch(added.group(1) or added.group(2) or ""):
            found.append((int(added.group(3)), u))
        elif len(moved) == 1 and moved[0] % 2 and int(then[moved[0]]) > int(now[moved[0]]) and not NOT_PAGES.fullmatch((re.findall(r"[^\W\d]+", now[moved[0] - 1]) or [""])[-1]):
            found.append((int(then[moved[0]]), u))
        elif u.count("=") == 1 and u.split("?")[0] == here.split("?")[0] and not NOT_PAGES.fullmatch(u.split("?")[1].split("=")[0]):
            onward[u] = n  # ?before=last-one-shown
    if not found and len(onward) == 1 and records:
        return fresh(next(iter(onward)))
    return fresh(min(found)[1]) if found else None


def biggest_list(data):
    """(path, items) of the longest list of objects in some JSON."""
    lists = [(p, v) for p, v in walk(data) if isinstance(v, list) and v and all(isinstance(x, dict) for x in v)]
    return max(lists, key=lambda x: len(x[1]) * len(x[1][0]), default=("", []))


class PageParser(metaclass=Frozen):
    FIELDS = {}      # {"company": .8}: the columns of a site that isn't a store, and the share of records that must have each
    LINKS = None     # regular expression: path of a record's page
    SITEMAPS = []    # sitemap addresses that list them; used when the crawl starts at the home page
    START = None     # a deeper list page, such as "/fr/shop", that shows only its first records: there the sitemaps stand for it too
    LISTS = []       # further list pages to read besides the start address
    ROWS = None      # selector of one record on a list page, for records read without opening a page each
    ITEMS = False    # or: True when a list page carries its records as JSON in a script
    TABLE = []       # or: headings that identify the table whose rows are the records
    DATA = None      # or: JSON address of the list, such as "/api/items?page={page}" ({page} from 1, {offset} from 0)
    RECORD = None    # JSON address of one record, such as "/api/items/{slug}"
    ADDRESS = None   # address people see for a JSON record, such as "/p/{slug}"
    SELECT = {}      # {"company": "p.employer"}: where a field is, when the reader gets it wrong. A list tries each in turn
    CENTS = None     # True or False when prices in the site's JSON are, or are not, in cents
    RENDER = False   # True runs each page's JavaScript in Chrome first. Slow: only when no JSON address has the records
    MAX_PAGES = 2000

    def __init__(self, fetch):
        self.fetch, self.used, self.kept = fetch, {}, {}

    peek = 0         # set by the test: read only this many list pages
    partial = False  # whether that left some unread

    def fix(self, page, record):
        """Return the fields to change. Override for what SELECT cannot say."""
        return {}

    # --- finding records
    def discover(self, url):
        if self.DATA:
            return self._from_data(url)
        if self.SITEMAPS and (urlsplit(url).path.count("/") < 2 and not urlsplit(url).query or path_of(url) == self.START):
            return self._from_sitemaps(url)
        out, seen, lists, read_pages, self.used = {}, set(), set(), 0, {}
        self.offered, self.unopened, self.read_lists, self.closed_lists = set(), [], [], []
        for start in [url, *(urljoin(url, x) for x in self.LISTS)]:
            while start and start not in seen:
                seen.add(start)
                if len(seen) > self.MAX_PAGES:
                    raise ScoutError(f"Over {self.MAX_PAGES} list pages from {url}")
                try:
                    text, final = self.fetch.render(start) if self.RENDER else self.fetch.resolve(start)
                except (OffSite, Closed) as e:
                    if start == url:
                        raise
                    if isinstance(e, Closed):
                        self.closed_lists.append(start)
                    break
                seen.add(final)
                page = Page(text, final)
                self.read_lists.append(start)
                self.offered.update(u for u in page_links(page) if re.search(r"\d", path_of(u)) and not re.fullmatch(self.LINKS or "", path_of(u)))
                found = self._rows(page) if self.ROWS or self.TABLE or self.ITEMS else [{"url": u} for u in self.record_links(page)]
                if self.ROWS or self.TABLE or self.ITEMS:
                    read = json.dumps(found, default=str)
                    found = [] if read in lists else [{"url": self._name(url, r, self.used), "record": r} for r in found]
                else:
                    read = start
                fresh = [r for r in found if r["url"] not in out]
                if read in lists:  # the same list under a second address, such as /items and /items?page=1
                    start = self._next(page, seen)
                    continue
                lists.add(read)
                out.update((r["url"], r) for r in fresh)
                start = self._next(page, seen) if fresh else None
                read_pages += 1
                if start and self.peek and read_pages >= self.peek:
                    self.partial = True
                    return list(out.values())
        shape = lambda u: re.sub(r"\d+", "#", path_of(u))
        paged = {shape(u) for u in seen if "#" in shape(u)}  # numbered lists found and never opened: records are missing
        self.unopened = sorted({u for u in self.offered if u not in seen and u not in out and shape(u) in paged and not re.search(r"\D[01]\D*$", u)})
        return [r for u, r in out.items() if u not in seen]  # /shop/page2.html may look like a record

    def _next(self, page, seen):
        """The next page that may be read. Those robots.txt closes are written down, never asked for."""
        after = next_page(page, seen | set(self.closed_lists), self.LINKS)
        while after and self.fetch.closed(after):
            self.closed_lists.append(after)
            after = next_page(page, seen | set(self.closed_lists), self.LINKS)
        return after

    def record_links(self, page):
        menu = {urljoin(page.url, n.get("href")).split("#")[0] for n in page.dom.select("nav a[href], header a[href]") if not n.one("h2, h3, h4")}  # a banner may repeat a category
        ours = lambda urls: [u for u in dict.fromkeys(urls) if re.fullmatch(self.LINKS or "", path_of(u)) and not LIST_PAGE.search(urlsplit(u).path)]
        # A last page with one record looks like that record's neighbour, so what stands outside the menus counts too.
        found = ours(page_links(page))
        return [u for u in found if u not in menu] or found or ours(urljoin(page.url, n.get("href")).split("#")[0] for n in page.main.select("a[href]")
                                              if urlsplit(urljoin(page.url, n.get("href"))).netloc == urlsplit(page.url).netloc and not any(a.tag in ("nav", "header", "footer", "aside") for a in n.ancestors))

    def _from_sitemaps(self, url):
        out, self.closed_lists = {}, []
        for s in self.SITEMAPS:
            try:
                text = self.fetch.get(urljoin(url, s))
            except Closed:
                self.closed_lists.append(urljoin(url, s))
                continue
            for block in re.findall(r"<url\b[^>]*>(.*?)</url>", text, re.S):
                loc = re.search(r"<loc>\s*(.*?)\s*</loc>", block, re.S)
                u = loc.group(1).replace("<![CDATA[", "").replace("]]>", "").replace("&amp;", "&") if loc else ""
                if re.fullmatch(self.LINKS or "", path_of(u)):
                    when = re.search(r"<lastmod>\s*(.*?)\s*</lastmod>", block)
                    # Prices change without the page being republished, so only other kinds of record trust this date.
                    out.setdefault(u, {"url": u, **({"changed": when.group(1)} if when and self.FIELDS else {})})
        return list(out.values())

    def _name(self, base, record, used):
        first = next((str(record[f]) for f in (self.FIELDS or {"title": 1}) if record.get(f)), "") or json.dumps(record, sort_keys=True, default=str)[:80]
        name = f"{base.split('#')[0]}#{re.sub(r'[^a-z0-9]+', '-', first.lower()).strip('-')[:80]}"
        used[name] = used.get(name, 0) + 1
        return name if used[name] == 1 else f"{name}-{used[name]}"

    def _rows(self, page):
        out = []
        if self.TABLE:
            for heads, cells in tables(page):
                if set(map(key, self.TABLE)) <= set(heads):
                    for row in cells:
                        texts = dict(zip(heads, row))
                        record = {f: self._cell(f, texts) for f in self.FIELDS}
                        scope = Page("", page.url, scope=row[0].parent)
                        out.append(self._finish(scope, record))
        elif self.ITEMS:
            for item in max((biggest_list(b)[1] for b in page.blobs), key=len, default=[]):
                out.append(self._finish(*self._json_record(item, page.url)))
        else:
            for n in page.dom.select(self.ROWS):
                scope = Page("", page.url, scope=group(n), cents=self.CENTS)
                out.append(self._finish(scope, self.read(scope)))
        out = [r for r in out if any(v not in (None, "", []) for v in r.values())]
        return out

    def _cell(self, field, cells):
        for want in names_for(field):
            if want in cells:
                return cells[want].text or None
        for want in names_for(field):
            for k, n in cells.items():
                if len(want) > 2 and (k.startswith(want + "_") or k.endswith("_" + want)):
                    return n.text or None
        return None

    def _from_data(self, url):
        out, used, page, offset = [], {}, 1, 0
        self.kept, self.closed_lists = {}, []
        while page <= self.MAX_PAGES:
            address = urljoin(url, self.DATA.replace("{page}", str(page)).replace("{offset}", str(offset)))
            try:
                items = biggest_list(json.loads(self.fetch.get(address)))[1]
            except Closed:
                if page == 1:
                    raise
                self.closed_lists.append(address)
                break
            except HttpError as e:
                if e.status == 404 and page > 1:
                    break
                raise
            fresh = 0
            for item in items:
                where = urljoin(url, fill(self.ADDRESS or self.RECORD, item)) if self.ADDRESS or self.RECORD else None
                if self.RECORD:
                    self.kept[where] = urljoin(url, fill(self.RECORD, item))
                    entry = {"url": where}
                else:
                    record = self._finish(*self._json_record(item, where or url))
                    entry = {"url": where or self._name(url, record, used), "record": record}
                if entry not in out[-2000:]:
                    out.append(entry)
                    fresh += 1
            offset += len(items)
            if self.peek and page >= self.peek and fresh:
                self.partial = True
                break
            if not fresh or not ("{page}" in self.DATA or "{offset}" in self.DATA):
                break
            page += 1
        return out

    def _json_record(self, data, url):
        data = data if isinstance(data, dict) else {}
        inner = [v for v in data.values() if isinstance(v, dict)]
        if len(data) <= 3 and len(inner) == 1 and len(inner[0]) > len(data):  # {"product": {...}}
            data = inner[0]
        page = Page("", url, data=data, cents=self.CENTS)
        page._memo["title"] = next((flat(v) for k, v in data.items() if key(k) in ("name", "title", "headline", "product_name")), None)
        return page, self.read(page)

    # --- reading one
    def parse(self, url):
        if self.RECORD:
            address = self.kept.get(url)
            if not address:  # this parser has not listed the site: rebuild the address from the one people see
                m = re.fullmatch(re.escape(self.ADDRESS or self.RECORD).replace(r"\{", "{").replace(r"\}", "}").replace("{", "(?P<").replace("}", ">[^/?#]+)"), path_of(url))
                if not m:
                    raise ScoutError(f"Cannot tell the JSON address of {url}")
                address = urljoin(url, fill(self.RECORD, m.groupdict()))
            return self._finish(*self._json_record(json.loads(self.fetch.get(address)), url))
        page = Page(self.fetch.render(url)[0] if self.RENDER else self.fetch.get(url), url, cents=self.CENTS)
        return self._finish(page, self.read(page))

    def read(self, page):
        if not self.FIELDS:
            return product(page)
        record = {f: page.find(f)[0] for f in self.FIELDS}
        first = next(iter(record))
        record[first] = record[first] or page.title  # the first column names the record
        if any(key(f) in ("image", "photo", "picture") for f in self.FIELDS):  # kept beside the columns, for `--gallery`
            record.setdefault("images", page.images)
        return record

    def _finish(self, page, record):
        for field, specs in self.SELECT.items():
            value = next((v for v in (page.pick(s, field in ("price", "price_original")) for s in ([specs] if isinstance(specs, str) else specs)) if v not in (None, "", [])), None)
            if field in ("price", "price_original") and value is not None:
                value = number(value)
            if field in ("colors", "sizes") and isinstance(value, str):
                value = Page.several(value)
            record[field] = value
        record.update(self.fix(page, record) or {})
        return record

    def banners(self, url):
        return []


def fill(template, item):
    def one(m):
        value = dig(item, m.group(1))
        if value is None or isinstance(value, (dict, list)):
            raise ScoutError(f"{template}: the record has no {m.group(1)}")
        return str(value)
    return re.sub(r"\{([\w.\[\]]+)\}", one, template)


def tables(page):
    """[(heading keys, rows of cells)] for tables with a heading row."""
    out = []
    for t in page.dom.select("table"):
        rows = [[c for c in tr.children if not isinstance(c, str) and c.tag in ("td", "th")] for tr in t.select("tr")]
        rows = [r for r in rows if r]
        if len(rows) > 1 and len(rows[0]) > 1 and (all(c.tag == "th" for c in rows[0]) or t.one("thead")):
            heads = [key(c.text) for c in rows[0]]
            out.append((heads, [r for r in rows[1:] if len(r) == len(heads) and any(c.tag == "td" for c in r)]))
    return out


def product(page):
    now, before, currency = page.prices()
    ref = page.fact("style_ref") or (page._named(names_for("style_ref")[1:]) or [None])[0]
    code = page.data.get("key") if isinstance(page.data, dict) else None  # what some shop systems call it
    if not ref and isinstance(code, str) and re.fullmatch(r"(?=.*\d)(?=.*[A-Z])[A-Z0-9._-]{4,24}", code):
        ref = code
    if ref and len(str(ref)) < 4 and not re.search(r"\d", str(ref)):  # a currency's "symbol"
        ref = None
    for source in (page.schema, page.data):
        if not ref or len(str(ref)) > 40:
            ref = next((flat(v) for k in ("productGroupID", "model", "modelCode", "model_code", "mpn", "style", "sku", "reference", "ref", "code") for v in [(source or {}).get(k)] if v), None)
    if ref:
        ref = unlabel(ref, names_for("style_ref"))
    else:  # "Model TH-1237. Made in small batches"
        words = "|".join(re.escape(w.replace("_", " ")) for w in names_for("style_ref") if len(w) > 2)
        ref = next((m.group(1) for m in (re.search(rf"\b(?:{words})\b[\s:.#]{{1,3}}(?:n[°ºo]\.?\s*)?([A-Z0-9][\w./-]*\d[\w-]*)", x, re.I) for x in page.lines if len(x) < 300) if m), None)
    category = flat(page.schema.get("category")) if page.schema else None
    if isinstance(category, str) and re.search(r"[>/]", category):
        category = re.split(r"\s*[>/]\s*", category)[-1]
    if not category:
        category = page.category
    if not category and page.data:
        found = page._data_field("category")
        category = found[-1] if isinstance(found, list) else found
    return {
        "title": page.title, "category": category or page.fact("category"), "price": now, "price_original": before, "currency": currency,
        "available": page.available, "colors": page.options("colors"), "sizes": page.options("sizes"), "style_ref": str(ref) if ref else None,
        "composition": page.composition, "origin": page.fact("origin"), "image": page.image, "images": page.images,
        "description": flat(page.schema.get("description")) if page.schema else None,
    }
