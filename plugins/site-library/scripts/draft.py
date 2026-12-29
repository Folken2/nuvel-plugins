"""Looks at a site, finds where its records are, and writes a first parser for it."""
from __future__ import annotations

import json, re
from collections import Counter, defaultdict
from urllib.parse import urljoin, urlsplit

from general import PageParser, biggest_list, next_page, page_links, path_of, tables
from pages import PRODUCT, Page, _types, flat, group, key, names_for, same, walk
from scout import Blocked, Closed, HttpError, OffSite, ScoutError

TOTAL = re.compile(r"\b(\d{1,3}(?:[.,]\d{3})+|\d+)\s+(?:open |available )?(?:resultaten|peças|itens|véhicules?|annonces?|produkter|varor|varer|genstande|produktów|produktů|products?|items?|results?|productos?|artículos?|articles?|produits?|articoli|prodotti|produkte?|artikel|jobs?|offers?|ofertas?|offres?|listings?|events?|entries|records|resultados?|ergebnisse)\b", re.I)
OUT_OF = re.compile(r"\b\d+\s*(?:a|-|–|to|bis|till|à|do|tot|al)\s*\d+\s*(?:de|of|von|av|di|z|sur|van|af|su)\s*(\d{1,3}(?:[.,]\d{3})+|\d+)\b", re.I)  # 1 to 20 of 54
LANG = re.compile(r"[a-z]{2}(?:[-_][a-zA-Z]{2})?$")


def patterns(urls):
    """[(regular expression, addresses)] of address shapes with one or more parts that vary, best first."""
    split, groups = [], defaultdict(list)
    for u in dict.fromkeys(urls):
        p = urlsplit(u)
        parts = (p.path or "/").split("/")
        split.append((u, parts, p.query))
    for u, parts, query in split:
        spots = [i for i, x in enumerate(parts) if x and not LANG.match(x)]
        if query and re.search(r"(?:^|&)(?:id|pid|product_?id|item|article|sku)=", query, re.I):
            groups[(tuple(parts), re.sub(r"=[^&]*", "=*", query))].append(u)
        for a in spots[-3:]:
            for b in [None, *[x for x in spots[-3:] if x < a], "all"]:
                loose = set(spots[-3:]) if b == "all" else {a, b}
                if b == "all" and (len(spots) < 3 or a != spots[-1]):
                    continue
                groups[(tuple(None if i in loose else x for i, x in enumerate(parts)), "")].append(u)
    out = []
    for (parts, query), found in groups.items():
        found = list(dict.fromkeys(found))
        if len(found) < 3:
            continue
        rx = "/".join("[^/?#]+" if x is None else re.escape(x) for x in parts)
        if query:
            rx += re.escape("?" + query).replace(r"=\*", "=[^&]+")
        out.append((rx, found, sum(x is None for x in parts)))
    out.sort(key=lambda g: (-len(g[1]), g[2]))
    kept = []
    for rx, found, loose in out:  # one entry per set of addresses, the tightest pattern first
        if not any(set(found) == set(k[1]) for k in kept):
            kept.append((rx, found))
    return kept


def score(page, fields, whole=True):
    """How much this page reads like one record, from 0 to 1."""
    if fields:
        got = [f for f in fields if page.find(f)[0] not in (None, "", []) or f == fields[0] and page.title]
        return len(got) / len(fields)
    now = page.prices()[0]
    sold = [x for x in page.schemas if _types(x) & (PRODUCT if now is None else {"Product"}) and not same(flat(x.get("name")), page.title)]
    if whole and (len(sold) >= 3 or page.is_list and not page.schema.get("offers")):
        return 0
    if not page.title or now is None and not _types(page.schema) & PRODUCT:
        return 0
    if not any(_types(x) & PRODUCT for x in page.schemas) and any("ItemList" in _types(x) and len(x.get("itemListElement") or []) > 2 for x in page.schemas):
        return 0  # its own data says it is a list, whatever amount it shows, such as the shipping fee
    return (2 * (now is not None) + bool(page.image) + bool(page.category) + bool(page.schema or page.data or page.facts)) / 5


def pass_over(error):
    """Goes on without an address that robots.txt closes: the rest of the site is open. Any other refusal ends the run."""
    if isinstance(error, Blocked) and not isinstance(error, Closed):
        raise error


def read_sitemaps(fetch, robots, start):
    """[(sitemap address, page addresses)], following index files."""
    todo = [*robots.sitemaps] or [urljoin(start, x) for x in ("/sitemap.xml", "/sitemap_index.xml", "/wp-sitemap.xml")]
    out, seen, guess = [], set(), not robots.sitemaps
    while todo and len(seen) < 25:
        s = todo.pop(0)
        if s in seen:
            continue
        seen.add(s)
        try:
            text = fetch.get(s)
        except (HttpError, ScoutError) as e:
            if isinstance(e, Blocked) and "robots.txt" not in str(e):
                raise
            continue
        locs = [x.replace("<![CDATA[", "").replace("]]>", "").replace("&amp;", "&").strip() for x in re.findall(r"<loc>\s*(.*?)\s*</loc>", text, re.S)]
        if "<sitemapindex" in text:
            likely = [x for x in locs if re.search(r"product|item|article|post|job|event|recipe|listing|artikel|producto|offer", x, re.I)]
            todo = (likely or locs) + todo
        elif locs:
            out.append((s, locs))
        if guess and (out or "<sitemapindex" in text):
            guess, todo = False, [x for x in todo if x not in (urljoin(start, "/sitemap_index.xml"), urljoin(start, "/wp-sitemap.xml"))]
    return out


def best_links(fetch, groups, fields, limit=5):
    """The address shape whose pages read like records: (score, regex, addresses, sample page)."""
    best = (0, None, [], None)
    for rx, found in groups[:limit]:
        marks, sample, same_price, names = [], None, [], []
        kinds = {}  # one page for each way the address varies before its last part: /shop/lamps/a, /shop/product/b
        for u in found:
            kinds.setdefault(tuple(urlsplit(u).path.rstrip("/").split("/")[:-1]), u)
        for u in list(dict.fromkeys([found[0], found[len(found) // 2], *kinds.values()]))[:4]:
            try:
                sample = Page(fetch.get(u), u)
                mark = score(sample, fields)
                same_price.append((sample.prices()[0], sample.image) if not fields else None)
                names.append(flat(sample.schema.get("name")))
                if fields and mark and repeated(sample, fields)[0] >= mark:  # a page that repeats records is another list
                    marks = [0]
                    break
                marks.append(mark)
            except (HttpError, OffSite):
                marks.append(0)
            except Blocked as e:
                pass_over(e)
        if not marks:
            continue
        mark = sum(marks) / len(marks)
        if not fields and len(same_price) > 1 and len(set(same_price)) == 1 and same_price[0][0] is not None:
            mark *= .4  # "Shipping 25.00" on every page of the site
        if not fields and len(names) > 1 and len(set(map(str, names))) == 1 and all(p[0] is None for p in same_price):
            mark = 0
        part = best[1] and set(found) < set(best[2])  # one category of what the wider shape covers has to read much better
        if mark > best[0] + (.21 if part else .01):
            best = (mark, rx, found, sample)
        if mark >= .99:
            break
    return best


def families(fetch, groups, best):
    """`best`, or the pages of the families when it found those of their single articles: a family names all its articles."""
    up = best[3].schema.get("isVariantOf") if best[3] and best[3].prices()[0] is None else None
    up = up.get("url") if isinstance(up, dict) else None
    where = lambda u: path_of(urljoin(best[3].url, u)).rstrip("/")
    rx, found = next(((rx, found) for rx, found in groups if up and where(up) in map(where, found)), (None, []))
    if not found or set(found) & set(best[2]):
        return best
    pages = []
    for u in dict.fromkeys([found[0], found[len(found) // 2], found[-1]]):
        try:
            pages.append(Page(fetch.get(u), u))
        except (HttpError, OffSite):
            continue
        except Blocked as e:
            pass_over(e)
    whole = [p for p in pages if "ProductGroup" in _types(p.schema)]
    return (best[0], rx, found, whole[0]) if whole and all(score(p, None) for p in pages) else best


def repeated(page, fields):
    """(score, selector) of the block that repeats once per record on a list page."""
    count, first = Counter(), defaultdict(list)
    for n in page.nodes():
        cls = [c for c in (n.get("class") or "").split() if re.fullmatch(r"[A-Za-z_][\w-]*", c)][:2]
        if len(cls) == 2:  # "talk talk--methods": the second may be a kind of record
            count[f"{n.tag}.{cls[0]}"] += 1
            first[f"{n.tag}.{cls[0]}"].append(n)
        if not cls and re.fullmatch("h[2-6]", n.tag):  # records written one after another, each under its heading
            count[n.tag] += 1
            first[n.tag].append(n)
            continue
        if n.tag in ("html", "body", "br", "option", "td", "th", "img") or not cls and n.tag not in ("li", "article", "tr"):
            continue
        sig = n.tag + "".join(f".{c}" for c in cls)
        if not cls:  # every <li> of the page is too many: say which list
            up = n.parent
            named = [c for c in (up.get("class") or "").split() if re.fullmatch(r"[A-Za-z_][\w-]*", c)][:2] if up else []
            sig = f"{up.tag}{''.join('.' + c for c in named)} > {sig}" if up and up.tag != "#root" else sig
        count[sig] += 1
        first[sig].append(n)
    best = (0, None)
    for sig, times in count.most_common(60):
        if times < 3 or len(first[sig][0].text) < 6 and not re.fullmatch("h[2-6]", sig):
            continue
        alike = page.dom.select(sig)
        rows = [Page("", page.url, scope=group(n)) for n in [alike[int(i * len(alike) / 5)] for i in range(5)][:max(3, min(5, len(alike)))]]
        if fields:
            reads = [{f: r.find(f)[0] for f in fields} for r in rows]
            for r, one in zip(rows, reads):
                one[fields[0]] = one[fields[0]] or r.title
            whole = [sum(v not in (None, "", []) and not str(v).endswith(("...", "…")) for v in one.values()) / len(fields) for one in reads]
            names = {str(one[fields[0]]) for one in reads}
        else:
            whole = [score(r, None, whole=False) for r in rows]
            names = {r.title for r in rows}
        mark = sum(whole) / len(whole)
        if len(names) >= max(3, len(rows) - 1) and mark > best[0]:  # two records may share a name
            best = (mark, sig)
    return best


def from_table(page, fields):
    """(score, heading texts) of the table that has these columns."""
    best = (0, [])
    for t in page.dom.select("table"):
        for heads, rows in tables(type("P", (), {"dom": _wrap(t)})()):
            if len(rows) < 3 or len(heads) < 3 and len(fields) > 2:
                continue
            got = [f for f in fields if any(w in heads for w in names_for(f)) or any(h.startswith(w + "_") or h.endswith("_" + w) for w in names_for(f) for h in heads if len(w) > 2)]
            mark = len(got) / len(fields) if fields else .9
            if mark > best[0]:
                best = (mark, heads)
    return best


def _wrap(node):
    from dom import Node
    root = Node("#root")
    root.children.append(node)
    return root


def script_addresses(fetch, page):
    """JSON addresses named in the site's own scripts. `${n}` becomes {n}."""
    texts, out = [n.raw for n in page.dom.select("script") if not n.get("src")], []
    own = [urljoin(page.url, n.get("src")) for n in page.dom.select("script[src]")]
    for src in [s for s in own if urlsplit(s).netloc == urlsplit(page.url).netloc][:6]:
        try:
            texts.append(fetch.get(src))
        except (HttpError, OffSite, Blocked) as e:
            pass_over(e)
    routes = []
    for t in texts:
        named = dict(re.findall(r"""\b(\w+)\s*[=:]\s*["'`]((?:https?:/)?/[^"'`\s$]*)["'`]""", t))
        for m in re.finditer(r"""["'`]((?:https?:/|\$\{\w+\})?/[^"'`\s<>]*|\$\{\w+\}\?[^"'`\s<>]*)(?:["'`]\s*\+\s*(\w+))?""", t):
            address = re.sub(r"\$\{(\w+)\}", lambda x: named.get(x.group(1), x.group()), m.group(1))
            address = re.sub(r"\$\{[^}]*?(\w+)(?:\([^}]*)?\}", r"{\1}", address) + (f"{{{m.group(2)}}}" if m.group(2) else "")
            if re.search(r"\.(?:js|css|png|svg|jpg|webp|woff2?)\b|^//?$", address):
                continue
            try:
                if not fetch.ours(urljoin(page.url, address)):
                    continue
            except ValueError:
                continue
            if re.search(r"\bapi\b|/v\d|json|graphql|ajax", address):
                out.append(address)
            elif address.count("{") == 1:
                routes.append(address)
    return list(dict.fromkeys(out))[:20], list(dict.fromkeys(routes))[:10]


def paged(fetch, url, address, items):
    """(the address with the page number it takes, found by asking for the second page, or None; what robots.txt closed)"""
    sign = "&" if "?" in address else "?"
    for name, second in (("page={page}", "page=2"), ("offset={offset}", f"offset={len(items)}")):
        try:
            other = biggest_list(json.loads(fetch.get(urljoin(url, address + sign + second))))[1]
        except (HttpError, OffSite, ValueError):
            continue
        except Blocked as e:
            pass_over(e)
            return None, e
        if other and other[0] != items[0]:
            return address + sign + name, None
    return None, None


def from_data(fetch, url, addresses, fields, chosen=False):
    """Try the listed JSON addresses: settings for a JSON-backed site, or None."""
    lists = []
    for a in addresses:
        shape = re.sub(r"((?:page|pagina|pg|p)=)(?:\d+|\{\w+\})", r"\1{page}", re.sub(r"((?:offset|skip|start|from)=)(?:\d+|\{\w+\})", r"\1{offset}", a))
        if re.search(r"\{(?!page|offset)", shape):
            continue
        try:
            data = json.loads(fetch.get(urljoin(url, shape.replace("{page}", "1").replace("{offset}", "0"))))
        except (OffSite, Blocked) as e:
            if chosen:
                raise
            pass_over(e)
            continue
        except (HttpError, ValueError):
            continue
        items, closed = biggest_list(data)[1], None
        if len(items) >= 3:
            total = next((v for p, v in walk(data) if key(p.split(".")[-1]) in ("total", "count", "total_count", "totalcount", "total_items", "totalresults") and isinstance(v, int)), None)
            more = total and total > len(items) or any(v is True and key(p.split(".")[-1]) in ("has_next", "hasnext", "has_more", "hasmore", "has_next_page") for p, v in walk(data))
            if more and "{" not in shape:
                following, closed = paged(fetch, url, shape, items)
                shape = following or shape
            lists.append((shape, items, total or (len(items) + 1 if more and "{" not in shape else None), closed))
    if not lists:
        return None
    shape, items, total, closed = max(lists, key=lambda x: len(x[1]))
    if closed:
        raise closed
    base = shape.split("?")[0].rstrip("/")
    out = {"DATA": shape, "total": total, "items": items}
    probe = PageParser(fetch)
    probe.FIELDS = {f: .8 for f in fields}
    page, record = probe._json_record(items[0], url)
    mark = sum(v not in (None, "", []) for v in record.values()) / len(record) if fields else score(page, None, whole=False)
    names = [k for k in ("slug", "handle", "id", "code", "sku", "key", "uid", "uuid") if items[0].get(k)]
    if mark < .99:
        named = [a for a in addresses if a.split("?")[0].startswith(base + "/")]
        for template in [*(re.sub(r"\{\w+\}", "{%s}", a, count=1) for a in named if a.count("{") == 1), *(["%s/{%%s}" % base] if not named else [])]:
            for k in names:
                try:
                    data = json.loads(fetch.get(urljoin(url, template % k).replace("{%s}" % k, str(items[0][k]))))
                except (HttpError, OffSite, Blocked, ValueError) as e:
                    pass_over(e)
                    continue
                if isinstance(data, dict) and len(json.dumps(data)) > len(json.dumps(items[0])):
                    out["RECORD"] = template % k
                    return out
    return out


def total_shown(page):
    for blob in page.blobs:
        for path, v in walk(blob):
            if isinstance(v, int) and not isinstance(v, bool) and key(path.split(".")[-1]) in ("total", "total_count", "totalcount", "total_products", "total_results", "totalitems", "total_items", "nb_hits", "nbhits") and v > 0:
                return v
    for line in page.lines[:60]:
        m = OUT_OF.search(line) or TOTAL.search(line)
        if m and not re.search(r"per page|por página|par page|pro seite", line, re.I):
            return int(re.sub(r"\D", "", m.group(1)))
    return None


def guess_fields(pages):
    """Columns for a site that isn't a store when the user named none: what most sample records have."""
    count = Counter()
    for p in pages:
        found = [key(k) for k, v in p.schema.items() if not k.startswith("@") and flat(v) not in (None, "", []) and key(k) not in ("image", "url", "main_entity_of_page", "publisher", "context", "id")]
        found += [key(k) for k, v in p.facts.items() if len(v) < 300]
        count.update(dict.fromkeys(found, 1))
    most = [k for k, n in count.most_common() if n >= .6 * len(pages)]
    return ["title", *[k for k in most if k not in ("title", "name", "headline")][:11]]


def write(settings, note, base="PageParser", module="general"):
    lines = [f'"""{note}"""', f"from {module} import {base}", "", "", f"class Parser({base}):"]
    body = [f"    {k} = {json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else repr(v) if k != 'LINKS' else 'r' + json.dumps(v).replace(chr(92) * 2, chr(92))}" for k, v in settings.items() if v]
    body = [b.replace("= true", "= True").replace("= false", "= False") for b in body]
    return "\n".join(lines + (body or ["    pass"])) + "\n"


def naming(fetch, urls, fields):
    """Where the name of a record is when the main heading is the same on every page: a SELECT value, or None."""
    pages = []
    for u in dict.fromkeys([urls[0], urls[len(urls) // 2], urls[-1]]):
        try:
            pages.append(Page(fetch.get(u), u))
        except (HttpError, OffSite, Blocked) as e:
            pass_over(e)
    titles = [p.title or "" for p in pages]
    tails = {m.group(1) if m else None for m in (re.search(r"\s[|–—-]\s([^|–—]+)$", t) for t in titles)}
    if len(pages) < 2 or len(set(titles)) > 1 and (len(tails) > 1 or None in tails):  # "Lamp | The Shop" on every page
        return None

    def varies(spec):
        got = [p.pick(spec) for p in pages]
        return all(got) and len(set(got)) == len(got) and all(len(g) < 200 for g in got) and (len(set(titles)) == 1 or all(g in t and g != t for g, t in zip(got, titles)))
    options = ["schema: name", "[itemprop=name]"]
    for n in pages[0].nodes():
        if n.tag in ("h1", "h2", "h3", "h4", "h5") or re.search(r"\b(?:title|name)\b", re.sub(r"[_-]", " ", n.get("class") or "")):
            cls = [c for c in (n.get("class") or "").split() if re.fullmatch(r"[A-Za-z_][\w-]*", c)]
            lasting = [c for c in cls if not re.search(r"\d", c)] or cls  # css-1k75zwy is gone at the next release
            options.append(n.tag + "".join("." + c for c in lasting[:3]))
    options.append("meta[property=og:title]@content")
    return next((o for o in dict.fromkeys(options) if varies(o)), None)


def on_this_page(page, names):
    """(score, settings) when the list itself holds the records: a table, repeated blocks, or a list in the page's own JSON."""
    mark, heads = from_table(page, names)
    best = (mark, {"TABLE": heads, **({} if names else {"FIELDS": {h: .8 for h in heads if h}})}) if mark else (0, {})
    if best[0] < .99:
        mark, css = repeated(page, names)
        best = max(best, (mark, {"ROWS": css}), key=lambda x: x[0])
    if best[0] < .99 and names:
        items = max((biggest_list(b)[1] for b in page.blobs), key=len, default=[])
        if len(items) >= 3:
            probe = PageParser(None)
            probe.FIELDS = {f: .8 for f in names}
            read = [probe._json_record(x, page.url)[1] for x in items[:3]]
            mark = sum(v not in (None, "", []) for r in read for v in r.values()) / (3 * len(names))
            best = max(best, (mark, {"ITEMS": True}), key=lambda x: x[0])
    return best


def one_step_away(fetch, page, url, best, names):
    """The lists are one link from the start, such as the categories of a shop: (best links, list addresses)."""
    everywhere = [urljoin(url, n.get("href")).split("#")[0] for n in page.dom.select("a[href]")]
    own = [u for u in dict.fromkeys(everywhere) if urlsplit(u).netloc == urlsplit(url).netloc and (best[0] < .5 or u not in best[2]) and u != url]
    own.sort(key=lambda u: (urlsplit(url).path.strip("/") != "" and not u.startswith(url.rstrip("/") + "/"), not re.search(r"shop|collection|categor|catalog|product|tienda|boutique|jobs|list", u, re.I)))
    good, queue, tried, others = [], own[:8], set(), []
    while queue and len(tried) < 12:
        u = queue.pop(0)
        tried.add(u)
        try:
            inner = page_links(Page(fetch.get(u), u))
        except (HttpError, OffSite, Blocked) as e:
            if isinstance(e, Blocked) and "robots.txt" not in str(e):
                raise
            continue
        others += [(u, rx) for rx, _ in patterns(inner)]
        if best[0] < .5:
            best = max(best, best_links(fetch, patterns(inner), names, 3), key=lambda b: b[0])
        if best[1] and sum(bool(re.fullmatch(best[1], path_of(x))) for x in inner) >= 3 and u not in good:
            good.append(u)
            deeper = [x for x in dict.fromkeys(inner) if x.startswith(u.rstrip("/") + "/") and x not in own and not re.fullmatch(best[1], path_of(x))]
            own += deeper  # /computers lists a few, /computers/laptops all of them
            queue += deeper[:3]
    if best[1] and best[1].count("/") > 1:  # /pillows/a, /blankets/b: each list has records under its own name
        mine = best[1].split("/")
        twins = [(u, rx.split("/")) for u, rx in others if rx != best[1] and rx.count("/") == best[1].count("/") and path_of(u).strip("/") == re.sub(r"\\(.)", r"\1", rx.split("/[^")[0]).strip("/")]
        spots = {i for u, rx in twins for i, (x, y) in enumerate(zip(rx, mine)) if x != y and "[" not in x + y}
        twins = [(u, rx) for u, rx in twins if len(spots) == 1 and all(x == y or i in spots for i, (x, y) in enumerate(zip(rx, mine)))]
        if len(spots) == 1 and twins:
            i = spots.pop()
            mine[i] = "(?:" + "|".join(dict.fromkeys([mine[i], *(rx[i] for _, rx in twins)])) + ")"
            best = (best[0], "/".join(mine), best[2], best[3])
            good += [u for u, _ in twins if u not in good]
    if best[1] and names:  # a record links to a few others: that does not make it a list
        good, own = ([u for u in x if not re.fullmatch(best[1], path_of(u))] for x in (good, own))
    shape = next((g for g in patterns(own) if len(set(g[1]) & set(good)) >= 2), None)
    return best, [path_of(u) for u in dict.fromkeys(good + [u for u in (shape[1] if shape else []) if u not in tried and not fetch.closed(u)])][:200]


def behind_scripts(fetch, robots, url, page, fields, names, info, rendered):
    """(settings of a JSON address, parser source after running the page's JavaScript); either may be None."""
    addresses, info["routes"] = script_addresses(fetch, page)
    info["addresses"] = addresses
    found = from_data(fetch, url, addresses, names)
    if found or rendered:
        return found, None
    import browser
    if not browser.find():
        return None, None
    source, more = draft(Rendered(fetch), robots, url, fields, rendered=True)
    asked = [path_of(u) if urlsplit(u).netloc == urlsplit(url).netloc else u for u in fetch.browser.asked] if fetch.browser else []
    info.update(addresses=list(dict.fromkeys(addresses + asked)), rendered=True)
    found = from_data(fetch, url, asked, names)  # the JSON the page itself loaded is faster to read than the page
    if not found and source:
        info["total"] = more.get("total")
    return found, None if found else source


class Rendered:
    """Pages after their JavaScript ran, behind the same two calls the rest of this file uses."""

    def __init__(self, fetch):
        self.fetch, self.resolve, self.ours, self.closed = fetch, fetch.render, fetch.ours, fetch.closed

    def get(self, url):
        return self.fetch.render(url)[0]


def draft(fetch, robots, url, fields, data=None, rendered=False):
    """(parser source, facts about the site for the reader)."""
    text, url = fetch.resolve(url)
    page, info = Page(text, url), {"url": url}
    settings = {"FIELDS": {key(f): .8 for f in fields}} if fields else {}
    names = [key(f) for f in fields]
    if data:
        found = from_data(fetch, url, [data], names, chosen=True)
        if not found:
            raise ScoutError(f"No list of records in the JSON at {data}")
    if not data and not fields and re.search(r"cdn\.shopify\.com|\bShopify\.(?:shop|currency|theme|routes)\b|shopify-section", text):
        return write({}, "A Shopify store: the shared base reads it.", "ShopifyParser", "shopify"), {"platform": "Shopify"}
    if not data:
        home = urlsplit(url).path in ("", "/") and not urlsplit(url).query
        thin = len(" ".join(page.lines)) < 300 and any("json" not in (n.get("type") or "") for n in page.dom.select("script"))
        info["total"] = total_shown(page)
        here = on_this_page(page, names) if fields or page.dom.select("table") else (0, {})
        best = (0, None, [], None)
        if not (fields and here[0] >= .99):
            if home:
                maps = read_sitemaps(fetch, robots, url)
                where = {u: s for s, urls in maps for u in urls}
                best = best_links(fetch, patterns(list(where)), names)
                if best[0] and not fields:
                    articles = best
                    for s in dict.fromkeys(where.values()):
                        if best is articles:
                            best = families(fetch, patterns([u for u in where if where[u] == s]), articles)
                if best[0]:
                    settings.update(LINKS=best[1], SITEMAPS=[path_of(s) for s in dict.fromkeys(where[u] for u in best[2])])
            if not best[0]:
                groups = patterns(page_links(page))
                best = best_links(fetch, groups, names)
                best = best if fields else families(fetch, groups, best)
            if best[0] < .5 and not fields and here[0] < .5:
                here = max(here, on_this_page(page, names), key=lambda x: x[0])
        found = None
        if thin and max(best[0], here[0]) < .5:  # its scripts put the records there
            found, ready = behind_scripts(fetch, robots, url, page, fields, names, info, rendered)
            if ready:
                return ready, info
        if not found and here[0] < .99 and "SITEMAPS" not in settings and (best[0] < .5 or (home or len(best[2]) < 10) and not next_page(page, {url}, best[1])):
            best, lists = one_step_away(fetch, page, url, best, names)
            settings["LISTS"] = lists
        from scout import stated
        says = max([info["total"] or 0, *(n for n, _ in stated(page) if not 1900 <= n <= 2100)])
        if not found and says and best[0] >= .1 and "SITEMAPS" not in settings and here[0] < .99 and len(best[2]) < .9 * says and not next_page(page, {url}, best[1]) and not settings.get("LISTS"):
            maps = read_sitemaps(fetch, robots, url)  # the list shows only its first records: the sitemap may name them all
            named = [(s, sum(bool(re.fullmatch(best[1], path_of(u))) for u in urls)) for s, urls in maps]
            if .9 * says <= sum(n for _, n in named) <= 1.1 * says:
                settings["START"] = path_of(url)
                settings["SITEMAPS"] = [path_of(s) for s, n in named if n]
        if found:
            data = True
        elif here[0] > best[0] and here[0] >= (.3 if fields else .5):
            settings = {k: v for k, v in settings.items() if k == "FIELDS"}
            settings.update(here[1])
            if here[1].get("ROWS") and not home and not next_page(page, {url}):  # other days or letters of the same list
                inner = [u for u in dict.fromkeys(urljoin(url, n.get("href")).split("#")[0] for n in page.dom.select("a[href]")) if u.startswith(url.rstrip("/") + "/") and not fetch.closed(u)]
                more = []
                for u in inner[:4]:
                    try:
                        rows = Page(fetch.get(u), u).dom.select(here[1]["ROWS"])
                        read = Page("", u, scope=group(rows[-1])) if rows else None
                        full = not names or read and sum(read.find(f)[0] not in (None, "") for f in names[1:]) >= .5 * here[0] * len(names[1:])
                        more += [u] if full and len(rows) >= max(3, len(page.dom.select(here[1]["ROWS"])) / 3) else []
                    except (HttpError, OffSite, Blocked) as e:
                        pass_over(e)
                settings["LISTS"] = [path_of(u) for u in more + (inner[4:60] if len(more) == 4 else [])]
        elif best[0] >= (.2 if fields else .4) or fields and best[0] and len(best[2]) >= 5:
            settings["LINKS"] = best[1]
            name = naming(fetch, best[2], names)
            if name:
                settings["SELECT"] = {names[0] if names else "title": name}
            if not fields and best[3] and best[3].prices()[0] is None:
                settings["FIELDS"] = {f: .8 for f in guess_fields([best[3]])}
        else:
            if not thin:
                found, ready = behind_scripts(fetch, robots, url, page, fields, names, info, rendered)
                if ready:
                    return ready, info
            if not found:
                info["empty"] = thin
                info["links"] = [(rx, len(u), u[0]) for rx, u in patterns(page_links(page))[:6]]
                return None, info
            data = True
        if data:
            settings = {k: v for k, v in settings.items() if k == "FIELDS"}
    if data:
        settings.update({k: found[k] for k in ("DATA", "RECORD") if found.get(k)})
        info["total"] = found["total"]
        first = found["items"][0]
        k = next((k for k in ("slug", "handle", "id", "code") if first.get(k)), None)
        if k:
            settings["ADDRESS"] = next((re.sub(r"\{\w+\}", "{%s}" % k, a) for a in info.get("routes") or []), "%s/{%s}" % (urlsplit(url).path.rstrip("/"), k))
    if rendered:
        settings["RENDER"] = True
    return write(settings, f"Drafted from {urlsplit(url).netloc}: correct only what the test shows wrong."), info
