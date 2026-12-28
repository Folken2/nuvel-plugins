"""Builds the dashboard of one site, or of two stores side by side: index.html + data.json + photo sheets, ready to publish as an artifact.

Published pages cannot load remote images, so product photos are packed into sheets of 30: a catalog
becomes a few dozen files. Photos the crawl left out are downloaded first. Needs Pillow.
"""
from __future__ import annotations

import json, re, shutil, unicodedata
from collections import Counter
from pathlib import Path

import photos, scout

COLS, ROWS, W, H = 5, 6, 360, 480
MAX_CELLS = 1800  # 60 sheets: with more photos than this, only the main ones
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


# Swatches for the plain names of colors, so a dashboard needs no mapping to show them.
SWATCHES = {"#1d1d1d": "negro black", "#ffffff": "blanco white", "#f3ead7": "crudo ecru marfil ivory cream crema hueso", "#d8c3a0": "beige arena sand", "#cdbfae": "piedra stone topo taupe",
            "#8d8d8d": "gris gray grey", "#7a4e2d": "marron brown chocolate", "#b98352": "camel", "#1f2f56": "marino navy", "#3d6cb3": "azul blue", "#a9c9e8": "celeste", "#4f6f9c": "denim vaquero",
            "#3f7d4e": "verde green", "#6d6b3a": "kaki khaki caqui oliva olive", "#c5342c": "rojo red", "#6e1f2f": "burdeos granate burgundy maroon", "#e79ab0": "rosa pink", "#c2328a": "fucsia fuchsia",
            "#e98a3a": "naranja orange", "#c4623f": "teja terracota rust", "#efc94c": "amarillo yellow mostaza mustard", "#8a62a8": "morado purple violeta", "#bba7d6": "lila lilac lavanda lavender",
            "#c9a14a": "dorado oro gold", "#c0c3c8": "plata plateado silver", "#3a9d9d": "turquesa turquoise", "#f0a58f": "coral salmon"}


def swatch(name):
    words = re.findall(r"\w+", unicodedata.normalize("NFD", name.lower()).encode("ascii", "ignore").decode())
    return next((css for w in reversed(words) for css, names in SWATCHES.items() if w in names.split()), None)


def _fields(rows, columns):
    """Which columns of a site that is no store make good filters: a few values that repeat."""
    out = []
    for c in columns:
        values = [v for r in rows for v in (r[c] if isinstance(r[c], list) else [r[c]]) if v not in (None, "")]
        n = Counter(map(str, values))
        few = 2 <= len(n) <= 40 and len(n) <= len(values) / 2 and max(map(len, n)) <= 60 and not all(isinstance(v, float) for v in values)
        out.append({"key": c, "label": c.replace("_", " ").capitalize(), "filter": [v for v, _ in n.most_common()] if few else []})
    return out


PICTURES = ("image", "images", "photo", "photos", "picture", "pictures", "gallery")


def _photo(album, row, p, address, common, missing, streak, gallery):
    """Adds the record's photo, downloaded if it is not here, and with `gallery` the others that are. Answers how many failed in a row."""
    try:
        if photos.address(p):
            row["photo"] = album.take(photos.address(p), address, row["t"])
    except scout.NetworkError:
        raise
    except scout.Blocked as e:  # that host is not asked again
        missing.append(str(e))
        return streak
    except scout.ScoutError as e:
        missing.append(str(e))
        if streak + 1 >= scout.MAX_CONSECUTIVE_FAILURES:
            raise scout.ScoutError(f"{streak + 1} photos in a row failed, last: {e}")
        return streak + 1
    if gallery:
        row["others"] = [f for f in (album.kept(u) for u in photos.addresses(p, True)[1:] if u not in common) if f]
    return 0


def build(db, workdir, own, rival, mapping, findings, brand, lang, columns=None, url=None, out=None, log=print):
    """`rival` None: the dashboard of `own` alone. `columns` are those of a site that is no store."""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        raise scout.ScoutError("The page needs Pillow. Run: python3 -m venv scout-data/.venv && scout-data/.venv/bin/pip install pillow, then use scout-data/.venv/bin/python3")
    out = out or workdir / "page"
    sites, products, changes, currencies, missing, raw = [], [], [], set(), [], []
    to = lambda kind, v: mapping.get(kind, {}).get(v, v)
    unmapped = {"category": set(), "color": set()}
    for s, site in enumerate(filter(None, (own, rival))):
        history = [h for h in db.execute("SELECT id,start_url,finished FROM run WHERE site=? AND finished IS NOT NULL ORDER BY id DESC", (site,)) if url in (None, h[1])]
        if not history:
            raise scout.ScoutError(f"No finished crawl for {site}")
        rid, start, done = history[0]
        album = photos.Photos(start, workdir, site)
        items = scout.run_items(db, rid)
        before = next((h for h in history[1:] if h[1] == start), None)
        diff = scout.diff(db, rid, before[0]) if before else None
        if diff:
            for x in diff["price_changes"]:
                x["title"] = items[x["url"]]["title"]
            for x in diff["changes"]:
                x["title"] = str(items[x["url"]].get(columns[0]) or x["url"]) if columns else ""
        changes.append(diff)
        notes = findings.get("banners", {}).get(site, {})
        banners = []
        for (said,) in db.execute("SELECT data FROM banner WHERE run_id=?", (rid,)):
            b = json.loads(said)
            if b["section"] in notes and notes[b["section"]] is None:
                continue
            entry = {"text": b["text"].replace(" | ", ". "), "note": notes.get(b["section"]), "img": None,
                     "link": scout.urljoin(start, b["links"][0]) if b["links"] else None}
            if b["images"]:
                try:
                    entry["src"] = album.take(b["images"][0], start, "banner")
                except scout.NetworkError:
                    raise
                except scout.ScoutError as e:
                    missing.append(str(e))
            banners.append(entry)
        sites.append({"name": findings.get("names", {}).get(site, site), "url": start, "crawled": done, "banners": banners})
        streak, common = 0, photos.shared(list(items.values()))
        for n, (address, p) in enumerate(items.items(), 1):
            if columns:
                row = {"s": s, "t": str(p.get(columns[0]) or "").strip() or address, "u": address, "p": None, "o": None, "av": True, "cat": "", "col": [], "raw": [], "fib": [], "sz": [],
                       "f": {c: p[c] for c in columns[1:] if c not in PICTURES and p.get(c) not in (None, "", [])}, "im": None}
                raw.append({c: p.get(c) for c in columns[1:] if c not in PICTURES})
                streak = _photo(album, row, p, address, common, missing, streak, not rival)
                products.append(row)
                continue
            for kind, vals in (("category", [p.get("category") or "(none)"]), ("color", p.get("colors") or [])):
                unmapped[kind] |= {v for v in vals if v not in mapping.get(kind, {})}
            cat = to("category", p.get("category") or "(none)")
            if cat is None:
                continue
            families = []
            for c in p.get("colors") or []:
                families += [to("color", c)] if to("color", c) else []
            row = {"s": s, "t": p["title"].strip().title() if p["title"].isupper() else p["title"].strip(), "u": address, "p": p["price"], "o": p["price_original"], "av": p["available"],
                   "cat": cat, "col": sorted(set(families)), "raw": p.get("colors") or [], "fab": p.get("composition"),
                   "fib": sorted({to("fibre", f) for f in p["fibres"]} - {None}), "sz": p.get("sizes_available") or [],
                   "ref": p.get("style_ref"), "or": p.get("origin"), "d": (p.get("published_at") or "")[:10], "im": None}
            if p["price"] is not None:
                currencies.add(p["currency"])
            streak = _photo(album, row, p, address, common, missing, streak, not rival)
            products.append(row)
            if n % 50 == 0:
                log(f"{site}: {n}/{len(items)}", flush=True)
    if len(currencies) > 1:
        raise scout.ScoutError(f"Stores use different currencies {sorted(currencies)}; prices cannot be compared directly")
    cats = list(dict.fromkeys(list(mapping.get("compared", [])) + sorted({p["cat"] for p in products})))
    products.sort(key=lambda p: (cats.index(p["cat"]), p["s"], p["p"] or 0))

    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    sheet, index = None, -1
    shots = [(p, p["photo"], True) for p in products if p.get("photo")]
    others = [(p, f, False) for p in products for f in p.get("others", [])]  # after every main photo, so that a list of records loads few sheets
    cell = 0
    for p, file, main in shots + (others if len(shots) + len(others) <= MAX_CELLS else []):
        if cell % (COLS * ROWS) == 0 and (cell or not sheet):
            if sheet:
                sheet.save(out / f"sheet-{index}.webp", quality=74)
            sheet, index = Image.new("RGB", (COLS * W, ROWS * H), "#f4f4f3"), index + 1
        at = [index, cell % COLS, cell // COLS % ROWS]
        try:
            with _open(file) as im:
                rgba = im.convert("RGBA")
                flat = Image.new("RGB", rgba.size, "#f4f4f3")
                flat.paste(rgba, mask=rgba.getchannel("A"))
                sheet.paste(ImageOps.fit(flat, (W, H), centering=(.5, .2)), (at[1] * W, at[2] * H))
        except OSError:
            missing.append(p["u"])
            continue
        if main:
            p["im"] = at
        else:
            p.setdefault("more", []).append(at)
        cell += 1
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
        p.pop("photo", None), p.pop("others", None)
    used = {c for p in products for c in p["col"]}
    css = mapping.get("color_css", {})
    logo = Path(brand["logo"]) if brand.get("logo") else None
    if logo and logo.suffix.lower() == ".svg":
        shutil.copy(logo, out / "logo.svg")
    elif logo:
        try:
            with _open(logo) as im:
                im.thumbnail((800, 400))
                im.convert("RGBA").save(out / "logo.png")
        except OSError as e:
            raise scout.ScoutError(f"brand.json: the logo must be an .svg file or a picture: {e}")
    data = {"logo": f"logo{'.svg' if logo.suffix.lower() == '.svg' else '.png'}" if logo else None, "lang": lang, "currency": currencies.pop() if currencies else None, "fields": _fields(raw, list(raw[0])) if raw else [], "sheet": [COLS, ROWS], "compared": mapping.get("compared", cats), "cats": cats,
            "colors": [{"name": c, "css": css[c]} for c in css if c in used] + [{"name": c, "css": swatch(c)} for c in sorted(used - set(css))],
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
    return {"folder": str(out.resolve()), "files": sorted(f.name for f in out.iterdir()), "products": len(products), "without_photo": missing,
            "unmapped": {k: sorted(v) for k, v in unmapped.items()},
            "no_color_swatch": sorted(c for c in used - set(css) if not swatch(c)), "megabytes": round(sum(f.stat().st_size for f in out.iterdir()) / 1e6, 1)}
