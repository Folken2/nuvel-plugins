"""All the pictures of one record, the main one first.

Other records' pictures, logos and size guides sit on the same page, so a picture counts only when it is listed as the
record's own, or stands together with the main one.
"""
from __future__ import annotations

import re
from collections import defaultdict
from urllib.parse import unquote, urljoin, urlsplit

FILE = re.compile(r"\.(?:jpe?g|png|webp|avif|gif)$", re.I)
SIZE = re.compile(r"(?:[-_@](?:\d{2,4}x\d{0,4}|x\d{2,4}|\dx|\d{3,4}w|scaled|thumb(?:nail)?|mini|small|medium|large|grande|zoom|full|big))+$", re.I)
BIG = re.compile(r"zoom|large|full|orig|big|hi-?res|master", re.I)
PICTURES = re.compile(r"image|img|photo|picture|gallery|media|slide|foto|bild", re.I)
NOT_PHOTO = re.compile(r"logo|icon|flag|badge|sprite|payment|placeholder|avatar", re.I)


def same_picture(url):
    """A key that the sizes of one picture share."""
    p = urlsplit(url)
    parts = [x for x in unquote(p.path).lower().split("/") if x]
    if not parts or not FILE.search(parts[-1]):
        return f"{p.path}?{p.query}"
    name = SIZE.sub("", FILE.sub("", parts[-1])) or parts[-1]
    if len(name) < 4 or name in ("main", "image", "photo", "picture", "cover", "default", "original", "front", "back"):  # told apart by the folder
        folders = [x for x in parts[:-1] if not re.fullmatch(r"[wh]_?\d{2,4}|\d{2,4}x\d{2,4}|\d{1,3}00|small|medium|large|thumbs?|mini|full|big", x)]
        return "/".join([*folders[-1:], name])
    return name


def _widest(srcset):
    best = (0, None)
    for part in re.split(r",\s+", srcset or ""):
        bits = part.split()
        if bits:
            size = re.fullmatch(r"([\d.]+)[wx]", bits[-1]) if len(bits) > 1 else None
            best = max(best, (float(size.group(1)) if size else 1, bits[0]), key=lambda b: b[0])
    return best[1]


def _address(img, base):
    """The largest version of a picture that its element names."""
    near = [img, *[a for _, a in zip(range(2), img.ancestors)]]
    for n in near:
        for name, v in n.attrs.items():
            if name.startswith("data-") and BIG.search(name) and v and FILE.search(urlsplit(v).path):
                return urljoin(base, v)
        if n.tag == "a" and FILE.search(urlsplit(n.get("href") or "").path):
            return urljoin(base, n.get("href"))
    found = _widest(img.get("srcset") or img.get("data-srcset")) or img.get("data-src") or img.get("data-original") or img.get("src")
    return urljoin(base, found) if found and not found.startswith("data:") else None


def _is_photo(img):
    return not NOT_PHOTO.search(f"{img.get('class') or ''} {img.get('src') or ''} {img.get('alt') or ''}") and not re.search(r"\.svg\b", img.get("src") or "")


def _to_a_page(img):
    """Whether the picture links to a page, as the pictures of other records do."""
    a = next((a for a in img.ancestors if a.tag == "a"), None)
    href = a.get("href") if a else None
    return bool(href) and not href.startswith(("#", "javascript:")) and not FILE.search(urlsplit(href).path)


def _beside(page, main):
    """The pictures that stand with the main one: the largest element around it that has no heading and leads to no other page."""
    shown = [n for n in page.nodes("img") if _is_photo(n) and not _to_a_page(n) and _address(n, page.url)]
    start = next((n for n in shown if same_picture(_address(n, page.url)) == same_picture(main)), None) or next(iter(shown), None)
    if start is None:
        return []
    allowed, box, branch = {id(n) for n in shown}, start, start
    for a in start.ancestors:
        if a is page.main or a.tag in ("main", "body", "#root") or a.one("h1") or any(_to_a_page(i) for i in a.select("img")):
            branch = box
            break
        box = a
    found = [n for n in ([box] if box.tag == "img" else box.select("img")) if id(n) in allowed]
    if len(found) == 1 and branch.parent:  # one after another in the page itself: only those built the same way
        alike = [c for c in branch.parent.children if not isinstance(c, str) and c.tag == branch.tag and c.get("class") == branch.get("class")]
        found = [n for c in alike for n in ([c] if c.tag == "img" else c.select("img")) if id(n) in allowed]
    return [_address(n, page.url) for n in found]


def _listed(value, base):
    """The addresses in a structured list of pictures."""
    out = []
    for v in value if isinstance(value, list) else [value]:
        v = next((v[k] for k in ("contentUrl", "url", "src", "@id") if v.get(k)), None) if isinstance(v, dict) else v
        if isinstance(v, str) and v:
            out.append(urljoin(base, v))
    return out


def gallery(page):
    """Addresses of the record's pictures, without repeats. One or none when the page shows no more."""
    from pages import RELATED, walk
    main = page.image
    if not main:
        return []
    ways = [_listed(page.schema.get("image") or page.schema.get("photo") or [], page.url)] if page.schema else []
    lists = defaultdict(list)
    for path, v in walk(page.data):
        inside = re.match(r"(.*?(\w+))\[\d+\]([^\[\]]*)$", path) if isinstance(v, str) and FILE.search(urlsplit(v).path) else None
        if inside and PICTURES.search(inside.group(2)) and not RELATED.search(path):  # images[2].src, never products[2].image
            lists[inside.group(1), inside.group(3)].append(urljoin(page.url, v))
    ways += [found for found in lists.values() if same_picture(main) in map(same_picture, found)]
    ways.append(_beside(page, main))
    out = {}
    for url in [main, *max(ways, key=lambda found: len(set(map(same_picture, found))))]:
        if not NOT_PHOTO.search(url.rsplit("/", 1)[-1]):
            out.setdefault(same_picture(url), url)
    return list(out.values()) or [main]
