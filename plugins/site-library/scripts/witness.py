"""Two records read twice: by the parser, and by whoever runs it, from the page's own text and without seeing what the parser said."""
import json
import re
from pathlib import Path

from pages import Page, dom, group, key, money
from scout import ScoutError, fibres

STORE = ("title", "category", "price", "price_original", "currency", "available", "colors", "sizes", "style_ref", "composition")
UNSEEN = ("url", "image", "images", "currency", "fibres", "skus", "tags", "published_at", "description", "sizes_available", "discount_pct")  # not asked for, so no sign that the text lacks the record
SILENT = ("script", "style", "template", "noscript", "head", "svg")


def text_of(node):
    """What a person sees, in order, with the names of pictures and buttons that carry no text."""
    out = []

    def walk(n):
        for c in n.children:
            if isinstance(c, str):
                out.append(" ".join(c.split()))
            elif c.tag not in SILENT and c.get("hidden") is None:
                said = c.get("aria-label") or c.get("title") or (c.get("value") if c.tag == "input" and c.get("type") in ("radio", "checkbox") else c.get("alt"))
                if said and not c.text:
                    out.append(f"[{said}]")
                walk(c)
    walk(node)
    return [x for x in out if x]


def _brief(v):
    """Site data without addresses, empty values and long texts."""
    if isinstance(v, dict):
        return {k: x for k, x in ((k, _brief(x)) for k, x in v.items()) if x not in (None, "", [], {})}
    if isinstance(v, list):
        return [x for x in map(_brief, v[:12]) if x not in (None, "", [], {})]
    return None if isinstance(v, str) and (len(v) > 200 or re.match(r"(?:https?:)?//|/\S+\.\w{3,4}$", v)) else v


def shown(product, pages, parser, items):
    """The text around one record: its page from a little above its name, or its row in the list. None when the site gave JSON."""
    text = pages.get(product["url"])
    if text and text.lstrip()[:1] not in "{[":
        lines = text_of(dom(text))
        name = next((str(v) for v in product.values() if v), "")
        spots = [i for i, x in enumerate(lines) if name and name.lower() in x.lower()]
        start = max(0, (spots[1] if len(spots) > 1 and spots[1] - spots[0] < 8 else spots[0] if spots else 0) - 14)
        out = " | ".join(lines[start:start + 90])
        values = [str(x) for k, v in product.items() if k not in UNSEEN for x in (v if isinstance(v, list) else [v]) if x not in (None, "", True, False)][1:]
        amounts = {v for v, _ in money(out)}
        told_by = lambda t: sum(_plain(x) in _plain(t) or bool(re.fullmatch(r"\d+(?:\.\d+)?", x)) and float(x) in amounts for x in values)
        data = Page(text, product["url"]).data if told_by(out) < .5 * len(values) else None
        if data and told_by(json.dumps(data, ensure_ascii=False)) > told_by(out):  # a page that its scripts fill: the record as the site sends it is all there is to read
            out = out[-300:] + " | (from the page's script; whole amounts may be in cents) " + json.dumps(_brief(data), ensure_ascii=False)[:1150]
    else:
        rows, base = getattr(parser, "ROWS", None), product["url"].split("#")[0]
        if not rows or "#" not in product["url"] or base not in pages:
            return None
        found = dom(pages[base]).select(rows)
        at = next((i for i, x in enumerate(items) if x["url"] == product["url"]), len(found))
        if at >= len(found):
            return None
        above = [n.text for n in _before(found[at], found) if n.text][-1:]
        out = " | ".join([*(f"(heading above) {x}" for x in above), *text_of(group(found[at]))])
    return out if len(out) <= 1500 else out[:1499] + "…"


def _before(row, rows):
    out, mine = [], {id(x) for x in rows}
    for n in [*row.ancestors][-1].walk():
        if n is row:
            break
        if re.fullmatch("h[1-6]", n.tag) and n.tag != row.tag and not any(id(a) in mine for a in n.ancestors):
            out.append(n)
    return out


def choose(products, pages, parser, items, columns, asked=()):
    """The two asked for before, so that a reading made once still serves; at first two unlike records: one on sale and one sold out where there are such, else a full one and one that lacks something."""
    texts = {p["url"]: t for p in products for t in [shown(p, pages, parser, items)] if t}
    have = [p for p in products if p["url"] in texts]
    if not have:
        return []
    full = lambda p: sum(len(v) if isinstance(v, list) else 1 for v in p.values() if v not in (None, "", []))
    twice = {p["url"] for p in have if not columns and p["url"] in pages and Page(pages[p["url"]], p["url"]).second_price}  # perhaps a sale that was missed
    first = max(have, key=lambda p: (0 if columns else 2 if p["url"] in twice else bool(p.get("price_original")), full(p)))
    rest = [p for p in have if p is not first]
    second = min(rest, key=lambda p: (bool(p.get("available")) if not columns else 0, full(p)), default=None)
    before = [p for u in asked for p in have if p["url"] == u]
    if len(before) == 2:
        first, second = before
    return [{"url": p["url"], "text": texts[p["url"]], "record": {k: p.get(k) for k in (columns or STORE)}} for p in (first, second) if p]


def ask(witnesses, columns):
    names = list(columns or STORE)
    print("\nBefore saving, read these yourself. The parser's own reading of them is held back, so that a mistake shows:")
    for i, w in enumerate(witnesses, 1):
        print(f"[{i}] {w['url']}\n{w['text']}")
    print("Then `save URL --notes ... --seen '[{...}, {...}]'`, one object for each, in this order, with " + ", ".join(names) + ". "
          '"" when the page has none; null when this text cannot tell.' + ("" if columns else " Lists for colors and sizes, sold-out ones included; the currency as its three-letter code; available true if any size can be bought."))


def told(given):
    try:
        text = Path(given).read_text(encoding="utf-8") if not given.lstrip().startswith(("[", "{")) else given
        out = json.loads(text)
    except (OSError, ValueError) as e:
        raise ScoutError(f"--seen needs a JSON list, or a file that holds one: {e}")
    out = [out] if isinstance(out, dict) else out
    if not isinstance(out, list) or not all(isinstance(x, dict) for x in out):
        raise ScoutError("--seen needs a JSON list with one object for each record")
    return out


def unseen(witnesses, given):
    """What the parser read and this text does not show: it comes from the page's data, which is no contradiction."""
    return [f"{k} of {w['url']}: the parser has {json.dumps(read, ensure_ascii=False)} from the page's data; its text does not show it" for w, mine in zip(witnesses, given)
            for k, read in w["record"].items() if _data_only(w, k, read, {key(a): b for a, b in mine.items()}.get(key(k)))]


def _data_only(w, field, read, want):
    from pages import SOLD_OUT
    if field == "available":
        return read is False and want is True and not SOLD_OUT.search(w["text"])
    if want not in ("", [], {}) or read in (None, "", []):
        return False
    text, parts = _plain(w["text"]), [x for x in (read if isinstance(read, list) else [read])]
    amounts = {v for v, _ in money(w["text"])}
    return not any(x in amounts if isinstance(x, float) else any(len(p) > 1 and p in text for p in [_plain(x), *_plain(x).split()] if p) for x in parts)


def differences(witnesses, given):
    """Where the two readings differ, as lines."""
    if len(given) != len(witnesses):
        return [f"--seen has {len(given)} records, {len(witnesses)} were asked for"]
    out = []
    for w, mine in zip(witnesses, given):
        mine = {key(k): v for k, v in mine.items()}
        missing = [k for k in w["record"] if key(k) not in mine]
        if missing:
            out.append(f"{w['url']}: --seen lacks {', '.join(missing)}")
        for k, read in w["record"].items():
            want = mine.get(key(k))
            if key(k) in mine and want is not None and not same(k, read, want) and not _data_only(w, k, read, want):
                out.append(f"{k} of {w['url']}: you read {json.dumps(want, ensure_ascii=False)}, the parser {json.dumps(read, ensure_ascii=False)}")
    return out


def _plain(v):
    return re.sub(r"[\W_]+", " ", str(v)).strip().casefold()


def same(field, read, want):
    empty = (None, "", [], {})
    if isinstance(read, bool) or isinstance(want, bool):
        return bool(read) == bool(want)
    if read in empty or want in empty:
        return read in empty and want in empty
    if isinstance(read, list) or isinstance(want, list):
        split = lambda v: {_plain(x) for x in (v if isinstance(v, list) else re.split(r"\s*[,/|;]\s*", str(v)))}
        return split(read) == split(want)
    if isinstance(read, (int, float)) or isinstance(want, (int, float)):
        value = lambda v: float(v) if isinstance(v, (int, float)) else next((x for x, _ in money(str(v)) if x is not None), None)
        if None not in (value(read), value(want)):
            return abs(value(read) - value(want)) < .005
    if field == "composition" and (fibres(read) or fibres(want)):
        return fibres(read) == fibres(want)
    return _plain(read) == _plain(want)
