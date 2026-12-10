"""Builds the comparison page: index.html + data.json + photo sheets, ready to publish as an artifact.

Published pages cannot load remote images, so product photos are downloaded and packed into sheets
of 30: a catalog becomes a few dozen files. Needs Pillow.
"""
from __future__ import annotations

import hashlib, json, re, shutil
from pathlib import Path
from urllib.parse import urlsplit

import scout

COLS, ROWS, W, H = 5, 6, 360, 480
PHOTO_FORMATS, MAX_PIXELS = ("JPEG", "PNG", "WEBP", "GIF"), 40_000_000


def _open(path):
    """Opens a downloaded photo. Stores control these files, so rare formats and huge images are refused."""
    from PIL import Image
    try:
        im = Image.open(path, formats=PHOTO_FORMATS)
    except Image.DecompressionBombError as e:
        raise OSError(str(e))
    if im.width * im.height > MAX_PIXELS:
        im.close()
        raise OSError(f"photo too large: {im.width}x{im.height}")
    return im


def _photo(fetch, url, page_url, cache, width=480):
    """Returns a local path or None. Shopify's image host mirrors the store's own /cdn/shop/ path,
    so photos stay on the store's domain and under its robots rules."""
    p = urlsplit(url)
    if p.netloc == "cdn.shopify.com" and "/files/" in p.path:
        url = f"https://{urlsplit(page_url).netloc}/cdn/shop/files/{p.path.rsplit('/files/', 1)[1]}" + (f"?{p.query}" if p.query else "")
    if "/cdn/shop/" in url:  # resize only: drop the theme's own crop settings
        version = re.search(r"[?&](v=\d+)", url)
        url = url.split("?")[0] + "?" + (version.group(1) + "&" if version else "") + f"width={width}"
    path = cache / hashlib.sha256(url.encode()).hexdigest()[:24]
    if not path.exists():
        path.write_bytes(fetch.get_bytes(url))
    return path


def build(db, workdir, own, rival, mapping, findings, brand, lang, log=print):
    try:
        from PIL import Image, ImageOps
    except ImportError:
        raise scout.ScoutError("The page needs Pillow. Run: python3 -m venv scout-data/.venv && scout-data/.venv/bin/pip install pillow, then use scout-data/.venv/bin/python3")
    out, cache = workdir / "page", workdir / "images"
    cache.mkdir(exist_ok=True)
    sites, products, changes, currencies, missing = [], [], [], set(), []
    to = lambda kind, v: mapping.get(kind, {}).get(v, v)
    unmapped = {"category": set(), "color": set()}
    for s, site in enumerate((own, rival)):
        history = db.execute("SELECT id,start_url,finished FROM run WHERE site=? AND finished IS NOT NULL ORDER BY id DESC", (site,)).fetchall()
        if not history:
            raise scout.ScoutError(f"No finished crawl for {site}")
        rid, start, done = history[0]
        fetch = scout.Fetcher(start)
        items = scout.run_items(db, rid)
        before = next((h for h in history[1:] if h[1] == start), None)
        diff = scout.diff(db, rid, before[0]) if before else None
        if diff:
            for x in diff["price_changes"]:
                x["title"] = items[x["url"]]["title"]
        changes.append(diff)
        notes = findings.get("banners", {}).get(site, {})
        banners = []
        for (raw,) in db.execute("SELECT data FROM banner WHERE run_id=?", (rid,)):
            b = json.loads(raw)
            if b["section"] in notes and notes[b["section"]] is None:
                continue
            entry = {"text": b["text"].replace(" | ", ". "), "note": notes.get(b["section"]), "img": None,
                     "link": scout.urljoin(start, b["links"][0]) if b["links"] else None}
            if b["images"]:
                try:
                    entry["src"] = _photo(fetch, b["images"][0], start, cache, 1200)
                except scout.HttpError as e:
                    missing.append(str(e))
            banners.append(entry)
        sites.append({"name": findings.get("names", {}).get(site, site), "url": start, "crawled": done, "banners": banners})
        streak = 0
        for n, (url, p) in enumerate(items.items(), 1):
            for kind, vals in (("category", [p.get("category") or "(none)"]), ("color", p.get("colors") or [])):
                unmapped[kind] |= {v for v in vals if v not in mapping.get(kind, {})}
            cat = to("category", p.get("category") or "(none)")
            if cat is None:
                continue
            families = []
            for c in p.get("colors") or []:
                families += [to("color", c)] if to("color", c) else []
            row = {"s": s, "t": p["title"].strip().title() if p["title"].isupper() else p["title"].strip(), "u": url, "p": p["price"], "o": p["price_original"], "av": p["available"],
                   "cat": cat, "col": sorted(set(families)), "raw": p.get("colors") or [], "fab": p.get("composition"),
                   "fib": sorted({to("fibre", f) for f in p["fibres"]} - {None}), "sz": p.get("sizes_available") or [],
                   "ref": p.get("style_ref"), "or": p.get("origin"), "d": (p.get("published_at") or "")[:10], "im": None}
            currencies.add(p["currency"])
            try:
                if p.get("image"):
                    row["photo"] = _photo(fetch, p["image"], url, cache)
                streak = 0
            except scout.HttpError as e:
                missing.append(str(e))
                streak += 1
                if streak >= scout.MAX_CONSECUTIVE_FAILURES:
                    raise scout.ScoutError(f"{streak} photos in a row failed, last: {e}")
            products.append(row)
            if n % 50 == 0:
                log(f"{site}: {n}/{len(items)}", flush=True)
    if len(currencies) > 1:
        raise scout.ScoutError(f"Stores use different currencies {sorted(currencies)}; prices cannot be compared directly")
    cats = list(dict.fromkeys(list(mapping.get("compared", [])) + sorted({p["cat"] for p in products})))
    products.sort(key=lambda p: (cats.index(p["cat"]), p["s"], p["p"]))

    if out.exists():
        shutil.rmtree(out)
    out.mkdir()
    sheet, index = None, -1
    shots = [p for p in products if p.get("photo")]
    for i, p in enumerate(shots):
        cell = i % (COLS * ROWS)
        if cell == 0:
            if sheet:
                sheet.save(out / f"sheet-{index}.webp", quality=74)
            sheet, index = Image.new("RGB", (COLS * W, ROWS * H), "#f4f4f3"), index + 1
        try:
            with _open(p["photo"]) as im:
                rgba = im.convert("RGBA")
                flat = Image.new("RGB", rgba.size, "#f4f4f3")
                flat.paste(rgba, mask=rgba.getchannel("A"))
                sheet.paste(ImageOps.fit(flat, (W, H), centering=(.5, .2)), (cell % COLS * W, cell // COLS * H))
            p["im"] = [index, cell % COLS, cell // COLS]
        except OSError:
            missing.append(p["u"])
    if sheet:
        sheet.save(out / f"sheet-{index}.webp", quality=74)
    for s, site in enumerate(sites):
        for n, b in enumerate(site["banners"]):
            src = b.pop("src", None)
            if src:
                try:
                    with _open(src) as im:
                        im = im.convert("RGB")
                        im.thumbnail((1000, 1000))
                        b["img"] = f"banner-{s}-{n}.webp"
                        im.save(out / b["img"], quality=80)
                except OSError:
                    missing.append(f"banner {src}")
    for p in products:
        p.pop("photo", None)
    used = {c for p in products for c in p["col"]}
    css = mapping.get("color_css", {})
    data = {"lang": lang, "currency": currencies.pop(), "sheet": [COLS, ROWS], "compared": mapping.get("compared", cats), "cats": cats,
            "colors": [{"name": c, "css": css[c]} for c in css if c in used] + [{"name": c, "css": "#999"} for c in sorted(used - set(css))],
            "findings": {k: findings[k] for k in ("page", "title", "lead", "figures", "points", "method") if k in findings},
            "sites": sites, "changes": changes, "products": products}
    (out / "data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    shutil.copy(scout.ROOT / "templates" / "page.html", out / "index.html")
    # Brand values end up in a stylesheet: accept only what a font list or a color can contain.
    for k, v in brand.get("vars", {}).items():
        if not re.fullmatch(r"[a-z]+", k) or not re.fullmatch(r"[\w\s,.#()\"%-]+", v):
            raise scout.ScoutError(f"brand.json: unexpected value for {k}: {v}")
    sheet_url = brand.get("font_css", "")
    if sheet_url and not re.fullmatch(r"https://fonts\.googleapis\.com/[\w?=&:;@+,.%-]+", sheet_url):
        raise scout.ScoutError("brand.json: font_css must be a Google Fonts address; published pages load no other")
    (out / "brand.css").write_text((f'@import url("{sheet_url}");\n' if sheet_url else "") + ":root{" +
                                   "".join(f"--{k}:{v};" for k, v in brand.get("vars", {}).items()) + "}\n", encoding="utf-8")
    if brand.get("logo"):
        logo = Path(brand["logo"])
        if logo.suffix.lower() != ".svg":
            raise scout.ScoutError("brand.json: the logo must be an .svg file")
        shutil.copy(logo, out / "logo.svg")
    return {"folder": str(out.resolve()), "files": sorted(f.name for f in out.iterdir()), "products": len(products), "without_photo": missing,
            "unmapped": {k: sorted(v) for k, v in unmapped.items()},
            "no_color_swatch": sorted(used - set(css)), "megabytes": round(sum(f.stat().st_size for f in out.iterdir()) / 1e6, 1)}
