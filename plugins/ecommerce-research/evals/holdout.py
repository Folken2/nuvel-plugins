"""Held-out made-up sites: 5 stores, 4 sites that sell nothing and 1 redesign.

Written blind, without reading the scraper. Don't open this file while working on
the scraper: once its sites have been looked at, they belong with the opened ones.
"""

from __future__ import annotations

import json
import random
import re
import unicodedata

from stores import WOO_PARSER, E, Store, index, money, moved_prices, sitemap, woo_items


def slugify(text: str) -> str:
    plain = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return re.sub(r"[^a-z0-9]+", "-", "".join(c for c in plain if not unicodedata.combining(c))).strip("-")


def goods(seed: str, n: int, kinds: dict, words: list[str], palette: list[str], sizes: list[str], blends: list, currency: str,
          prices: tuple[int, int, int, float], ref: str) -> list[dict]:
    """`kinds` maps a category to its noun; `prices` is (low, high, unit, what is taken off the round number)."""
    rng, out, (low, high, unit, off) = random.Random(seed), [], prices
    order = {k: rng.sample(words, len(words)) for k in kinds}
    for i in range(n):
        category = list(kinds)[i % len(kinds)]
        title = f"{kinds[category]} {order[category][i // len(kinds)]}"
        full = float(rng.randrange(low, high) * unit - off)
        sale = rng.random() < 0.3
        first = rng.randrange(0, 2)
        raw, fibres = rng.choice(blends)
        out.append({"slug": slugify(title), "title": title, "category": category, "currency": currency,
                    "price": float(round(full * 0.75 / unit) * unit - off) if sale else full, "price_original": full if sale else None,
                    "colors": [] if i % 17 == 9 else rng.sample(palette, rng.randint(1, 3)), "sizes": sizes[first:first + rng.randint(2, len(sizes) - 1)],
                    "available": rng.random() > 0.12, "raw": raw, "fibres": fibres, "style_ref": ref.format(2011 + 29 * i), "image": f"{slugify(title)}_01.jpg"})
    return out


def others(items: list, i: int, k: int = 3) -> list:
    return [items[(i + step) % len(items)] for step in (5, 11, 18)[:k]]


def fill(pages: dict, shell, texts: dict) -> None:
    """The plain pages the menus point at."""
    for path, title in texts.items():
        pages.setdefault(path, shell(title, f"<h1>{E(title)}</h1><p>{E(title)}.</p>"))


# --- stores ---------------------------------------------------------------

def f1() -> Store:
    host, base = "sekar-lawas.example", "http://sekar-lawas.example"
    items = goods("sekar", 52, {"Kemeja": "Kemeja", "Gaun": "Gaun", "Celana": "Celana", "Outer": "Outer"},
                  "Arum Bayu Citra Dahlia Embun Fajar Gading Hujan Jingga Kenanga Lestari Melati Nirmala Pandan Rinjani Senja".split(),
                  ["Biru Tua", "Hitam", "Krem", "Merah Bata", "Hijau Zaitun"], ["S", "M", "L", "XL"],
                  [("100% katun", {"katun": 100}), ("Bahan utama: 60% katun, 40% rayon. Furing: 100% poliester", {"katun": 60, "rayon": 40}), ("55% linen, 45% katun", {"linen": 55, "katun": 45})],
                  "IDR", (180, 1450, 1000, 0), "SL-{}")
    rp = lambda v: f"Rp\u00a0{v:,.0f}".replace(",", ".")  # noqa: E731
    menu = {"/koleksi.html": "Semua Koleksi", "/tentang-kami": "Tentang Kami", "/panduan-ukuran": "Panduan Ukuran", "/pengiriman": "Pengiriman", "/kebijakan-privasi": "Kebijakan Privasi"}
    def shell(title: str, body: str, head: str = "") -> str:
        nav = "".join(f'<li class="level0 nav-1 level-top"><a href="{base}{u}" class="level-top"><span>{t}</span></a></li>' for u, t in menu.items())
        return (f'<!doctype html><html lang="id"><head><meta charset="utf-8"/><title>{E(title)} | Sekar Lawas</title>{head}<link rel="stylesheet" href="{base}/static/version17/frontend/css/styles-m.css"/></head>'
                f'<body class="page-layout-1column"><div class="page-wrapper"><header class="page-header"><div class="panel header">Gratis ongkir untuk belanja di atas Rp\u00a0500.000</div><a class="logo" href="{base}/"><img src="{base}/static/logo.svg" alt="Sekar Lawas"/></a>'
                f'<nav class="navigation"><ul>{nav}</ul></nav></header><main id="maincontent" class="page-main">{body}</main><footer class="page-footer"><p>Kami memakai cookie agar situs ini berjalan baik.</p><small class="copyright">© 2026 Sekar Lawas, Yogyakarta</small></footer></div></body></html>')
    def box(p: dict, i: int) -> str:
        was = f'<span class="old-price"><span class="price-label">Harga Normal</span> <span id="old-price-{i}" data-price-amount="{p["price_original"]:.0f}" data-price-type="oldPrice" class="price-wrapper"><span class="price">{rp(p["price_original"])}</span></span></span>' if p["price_original"] else ""
        return (f'<div class="price-box price-final_price" data-product-id="{i}"><span class="{"special-price" if was else "normal-price"}"><span id="product-price-{i}" data-price-amount="{p["price"]:.0f}" data-price-type="finalPrice" class="price-wrapper">'
                f'<span class="price">{rp(p["price"])}</span></span></span>{was}</div>')
    def card(p: dict) -> str:
        return (f'<li class="item product product-item"><a href="{base}/{p["slug"]}.html" class="product photo product-item-photo"><img class="product-image-photo" src="{base}/media/catalog/product/cache/4f1c/{p["image"]}" alt="{p["title"]}"/></a>'
                f'<strong class="product name product-item-name"><a class="product-item-link" href="{base}/{p["slug"]}.html"> {p["title"]} </a></strong>{box(p, 800 + items.index(p))}</li>')
    pages: dict = {}
    for i, p in enumerate(items):
        attributes = {}
        for number, code, label, values in ((93, "color", "Warna", p["colors"]), (144, "size", "Ukuran", p["sizes"])):
            if values:
                attributes[str(number)] = {"id": str(number), "code": code, "label": label, "options": [{"id": str(number * 10 + k), "label": v, "products": [str(5000 + i * 20 + k)]} for k, v in enumerate(values)], "position": "0"}
        config = {"[data-role=swatch-options]": {"Magento_Swatches/js/swatch-renderer": {"jsonConfig": {"attributes": attributes, "currencyFormat": "Rp\u00a0%s", "productId": str(800 + i)}}}}
        stock = '<div class="stock available" title="Ketersediaan"><span>Tersedia</span></div>' if p["available"] else '<div class="stock unavailable" title="Ketersediaan"><span>Stok habis</span></div>'
        button = '<button type="submit" class="action primary tocart"><span>Tambah ke Keranjang</span></button>' if p["available"] else '<a class="action alert">Kabari saya jika tersedia</a>'
        rows = "".join(f'<tr><th class="col label" scope="row">{k}</th><td class="col data" data-th="{k}">{E(v)}</td></tr>' for k, v in (("Bahan", p["raw"]), ("Perawatan", "Cuci dengan tangan, jangan diperas"), ("Dibuat di", "Yogyakarta")))
        body = (f'<div class="breadcrumbs"><ul class="items"><li class="item home"><a href="{base}/">Beranda</a></li><li class="item category"><a href="{base}/koleksi.html">{p["category"]}</a></li><li class="item product"><strong>{p["title"]}</strong></li></ul></div>'
                f'<div class="product-info-main"><h1 class="page-title"><span class="base">{p["title"]}</span></h1>{box(p, 800 + i)}{stock}<div class="product attribute sku"><strong class="type">Kode</strong> <div class="value">{p["style_ref"]}</div></div>'
                f'<div class="swatch-opt" data-role="swatch-options"></div><script type="text/x-magento-init">{json.dumps(config, ensure_ascii=False)}</script>{button}</div>'
                f'<div class="product media"><img class="gallery-placeholder__image" src="{base}/media/catalog/product/cache/9ab2/{p["image"]}" alt="{p["title"]}"/></div>'
                f'<div class="product data items"><div class="data item content"><p>Dijahit oleh pengrajin setempat dalam jumlah kecil.</p></div><table class="data table additional-attributes"><caption>Informasi Lainnya</caption><tbody>{rows}</tbody></table></div>'
                f'<div class="block related"><strong role="heading">Produk Terkait</strong><ol class="products list items">{"".join(card(o) for o in others(items, i))}</ol></div>')
        pages[f"/{p['slug']}.html"] = shell(p["title"], body, f'<meta property="og:image" content="{base}/media/catalog/product/{p["image"]}"/><meta property="product:price:currency" content="IDR"/>')
    last = (len(items) - 1) // 12 + 1
    for n in range(1, last + 1):
        numbers = "".join(f'<li class="item"><a href="{base}/koleksi.html?p={k}" class="page"><span>{k}</span></a></li>' if k != n else f'<li class="item current"><strong class="page">{k}</strong></li>' for k in range(1, last + 1))
        after = f'<li class="item pages-item-next"><a class="action next" href="{base}/koleksi.html?p={n + 1}" title="Berikutnya"><span>Berikutnya</span></a></li>' if n < last else ""
        pages[f"/koleksi.html?p={n}"] = shell("Semua Koleksi", f'<h1 class="page-title">Semua Koleksi</h1><p class="toolbar-amount">{len(items)} produk</p><ol class="products list items product-items">{"".join(card(p) for p in items[(n - 1) * 12:n * 12])}</ol><ul class="items pages-items">{numbers}{after}</ul>')
    pages["/koleksi.html"] = pages["/koleksi.html?p=1"]
    pages["/"] = shell("Beranda", f'<h1>Busana sehari-hari dari Yogyakarta</h1><a class="action primary" href="{base}/koleksi.html">Belanja sekarang</a>')
    fill(pages, shell, menu)
    return Store("sekarlawas", host, "/koleksi.html", "holdout", items, pages, robots="User-agent: *\nDisallow: /checkout/\nDisallow: /customer/\nDisallow: /catalogsearch/\n")


def f2() -> Store:
    host = "obuca-tisa.example"
    items = goods("tisa", 56, {"Cipele": "Cipele", "Čizme": "Čizme", "Patike": "Patike", "Sandale": "Sandale"},
                  "Avala Begej Drina Fruška Ibar Jadar Kosmaj Lim Morava Nišava Ovčar Rudnik Studenica Tara Uvac Vlasina".split(),
                  ["crna", "braon", "bela", "teget", "bordo"], ["36", "37", "38", "39", "40", "41"],
                  [("100% koža", {"koža": 100}), ("80% koža, 20% tekstil", {"koža": 80, "tekstil": 20}), ("70% tekstil, 30% poliuretan", {"tekstil": 70, "poliuretan": 30})],
                  "RSD", (29, 189, 100, 10), "OT{}")
    menu = {f"/{slugify(c)}": c for c in ("Cipele", "Čizme", "Patike", "Sandale")}
    more = {"/prodavnice": "Naše prodavnice", "/reklamacije": "Reklamacije i povraćaj", "/tabela-velicina": "Tabela veličina", "/kontakt": "Kontakt"}
    rsd = lambda v: money(v) + " RSD"  # noqa: E731
    link = lambda p: f"/{slugify(p['category'])}/{640 + items.index(p)}-{p['slug']}"  # noqa: E731
    def shell(title: str, body: str) -> str:
        left = "".join(f'<tr><td class="meni"><a href="{u}">{t}</a></td></tr>' for u, t in {**menu, **more}.items())
        return (f'<html><head><meta http-equiv="Content-Type" content="text/html; charset=utf-8"><meta http-equiv="Content-Language" content="sr"><title>Obuća Tisa - {E(title)}</title><link href="/stil.css" rel="stylesheet"></head><body bgcolor="#ffffff">'
                f'<table width="980" align="center"><tr><td colspan="2" class="zaglavlje"><a href="/"><img src="/slike/zaglavlje.gif" alt="Obuća Tisa"></a> Besplatna dostava za porudžbine preko 6.000,00 RSD</td></tr>'
                f'<tr valign="top"><td width="180"><table>{left}</table></td><td class="sadrzaj">{body}</td></tr><tr><td colspan="2" class="dno">Obuća Tisa d.o.o. Novi Sad, radno vreme 9-20h. Sajt koristi kolačiće.</td></tr></table></body></html>')
    pages: dict = {}
    for i, p in enumerate(items):
        was = f'Stara cena: <strike>{rsd(p["price_original"])}</strike><br><font color="red">Akcijska cena: <b>{rsd(p["price"])}</b></font><br>Ušteda: {rsd(p["price_original"] - p["price"])}' if p["price_original"] else f'Cena: <b>{rsd(p["price"])}</b>'
        gone = p["sizes"][i % len(p["sizes"])] if i % 3 == 0 else None
        sizes = "".join(f'<input type="radio" name="vel" id="v{s}" value="{s}"{" disabled" if s == gone or not p["available"] else ""}><label for="v{s}">{s}</label> ' for s in p["sizes"])
        color = f'<tr><td>Boja</td><td>{", ".join(p["colors"])}</td></tr>' if p["colors"] else ""
        also = "".join(f'<td align="center"><a href="{link(o)}"><img src="/slike/male/{o["image"]}" width="90"><br>{o["title"]}</a><br>{rsd(o["price"])}</td>' for o in others(items, i))
        pages[link(p)] = shell(p["title"], (
            f'<div class="putanja"><a href="/">Početna</a> &raquo; <a href="/{slugify(p["category"])}">{p["category"]}</a> &raquo; {p["title"]}</div><h1>{p["title"]}</h1>'
            f'<table><tr valign="top"><td><a href="/slike/velike/{p["image"]}"><img src="/slike/velike/{p["image"]}" width="380" alt="{p["title"]}"></a></td><td><p class="cena">{was}</p><p class="rate">ili 3 rate od {rsd(p["price"] / 3)}</p>'
            f'<p>Izaberite veličinu:<br>{sizes}</p><p class="stanje">{"Na stanju" if p["available"] else "Rasprodato"}</p>'
            f'<table class="osobine" border="1"><tr><td>Šifra artikla</td><td>{p["style_ref"]}</td></tr>{color}<tr><td>Gornji deo</td><td>{p["raw"]}</td></tr><tr><td>Postava</td><td>100% tekstil</td></tr><tr><td>Đon</td><td>100% guma</td></tr></table></td></tr></table>'
            f'<h3>Kupci su gledali i</h3><table class="preporuka"><tr>{also}</tr></table>'))
    for path, category in menu.items():
        some = [p for p in items if p["category"] == category]
        for n in range(1, (len(some) - 1) // 8 + 2):
            cells = [f'<td width="25%" align="center"><a href="{link(p)}"><img src="/slike/male/{p["image"]}" width="120" border="0"></a><br><a href="{link(p)}">{p["title"]}</a><br><b>{rsd(p["price"])}</b></td>' for p in some[(n - 1) * 8:n * 8]]
            rows = "".join("<tr>" + "".join(cells[k:k + 4]) + "</tr>" for k in range(0, len(cells), 4))
            strip = " | ".join(f"<b>{k}</b>" if k == n else f'<a href="{path}?strana={k}">{k}</a>' for k in range(1, (len(some) - 1) // 8 + 2))
            pages[f"{path}?strana={n}"] = shell(category, f'<h1>{category}</h1><table class="artikli" width="100%">{rows}</table><p align="center">Strana: {strip}</p>')
        pages[path] = pages[f"{path}?strana=1"]
    tiles = "".join(f'<td><a href="{u}"><img src="/slike/kat{u}.jpg" alt="{t}"><br>{t}</a></td>' for u, t in menu.items())
    pages["/"] = shell("Početna", f'<h1>Dobro došli</h1><table class="kategorije"><tr>{tiles}</tr></table><p>Domaća obuća od 1974. godine.</p>')
    fill(pages, shell, more)
    return Store("obucatisa", host, "/", "holdout", items, pages, robots="User-agent: *\nDisallow: /korpa\nDisallow: /nalog\n")


def f3() -> Store:
    host, base = "thatheralane.example", "http://thatheralane.example"
    items = goods("thathera", 48, {"Water Bottles": "Bottle", "Serving Bowls": "Bowl", "Storage Tins": "Tin"},
                  "Amer Bundi Chanderi Dholpur Ellora Fatehpur Gwalior Hampi Idar Jawai Kutch Lothal Mandu Nagaur Orchha Patan Ranthal Sanchi".split(),
                  ["Rose Gold", "Antique Brown", "Matte Black", "Ivory"], ["300 ml", "500 ml", "750 ml", "1 L"],
                  [("Pure copper with a tin lining", None), ("Brass", None), ("Stainless steel, copper plated", None)], "INR", (9, 260, 50, 1), "TL/{}")
    for k in (6, 19, 31):   # the large, hand-engraved pieces cost a lot more
        items[k]["price"], items[k]["price_original"] = 124999.0 + k * 1000, None
    pages: dict = {}
    def inr(v: float) -> str:
        head, tail = f"{v:.0f}"[:-3], f"{v:.0f}"[-3:]
        return "₹" + (re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", head) + "," if head else "") + tail
    menu = {"/range/": "Shop All", "/our-story/": "Our Story", "/care/": "Caring for Copper", "/bulk-orders/": "Bulk Orders", "/shipping-and-returns/": "Shipping & Returns"}
    def shell(title: str, body: str, head: str = "") -> str:
        nav = "".join(f'<a class="menu-link" href="{u}">{E(t)}</a>' for u, t in menu.items())
        return (f'<!DOCTYPE html><html lang="en-IN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{E(title)} – Thathera Lane</title>{head}</head><body>'
                f'<div class="announcement">Flat ₹200 off your first order with code NAMASTE</div><header class="site-header"><a href="/" class="wordmark">Thathera Lane</a><nav>{nav}</nav></header><div id="content">{body}</div>'
                '<footer class="site-footer"><p>Hand-beaten in Rajasthan. Prices include GST.</p><p>We use cookies to remember your cart.</p></footer></body></html>')
    def tile(p: dict) -> str:
        return f'<div class="tile"><a href="/shop/{p["slug"]}/"><img loading="lazy" src="{base}/files/thumb/{p["image"]}" alt=""><h3>{p["title"]}</h3></a><p>{inr(p["price"])}</p></div>'
    for i, p in enumerate(items):
        state = "https://schema.org/" + ("InStock" if p["available"] else "OutOfStock")
        pairs = [(c, s) for c in p["colors"] or [None] for s in p["sizes"]]
        ld = {"@context": "https://schema.org/", "@type": "ProductGroup", "name": p["title"], "productGroupID": p["style_ref"], "category": p["category"], "material": p["raw"], "image": [f"{base}/files/{p['image']}"],
              "variesBy": ["https://schema.org/size"] + (["https://schema.org/color"] if p["colors"] else []),
              "hasVariant": [{"@type": "Product", "name": f"{p['title']} - {s}", "size": s, **({"color": c} if c else {}), "sku": f"{p['style_ref']}/{k + 1}",
                              "offers": {"@type": "Offer", "price": p["price"], "priceCurrency": "INR", "availability": state}} for k, (c, s) in enumerate(pairs)]}
        cost = (f'<span class="now">{inr(p["price"])}</span> <span class="mrp">MRP <s>{inr(p["price_original"])}</s></span> <span class="off">Sale</span>' if p["price_original"] else f'<span class="now">{inr(p["price"])}</span>') + "<small>Inclusive of all taxes</small>"
        shades = f'<fieldset><legend>Colour</legend>{"".join(f"<label><input type=radio name=colour> {c}</label>" for c in p["colors"])}</fieldset>' if p["colors"] else ""
        sizes = f'<fieldset><legend>Size</legend>{"".join(f"<label><input type=radio name=size> {s}</label>" for s in p["sizes"])}</fieldset>'
        buy = '<button class="btn">Add to cart</button>' if p["available"] else '<p class="soldout">Sold out</p><button class="btn btn--ghost">Notify me</button>'
        pages[f"/shop/{p['slug']}/"] = shell(p["title"], (
            f'<nav aria-label="breadcrumb"><a href="/">Home</a> / <a href="/range/">{p["category"]}</a> / <span>{p["title"]}</span></nav><article class="pdp"><figure><img src="{base}/files/{p["image"]}" alt="{p["title"]}"></figure>'
            f'<h1>{p["title"]}</h1><div class="cost">{cost}</div>{shades}{sizes}{buy}<ul class="specs"><li><b>Material:</b> {p["raw"]}</li><li><b>Style no.:</b> {p["style_ref"]}</li><li><b>Dispatch:</b> 2 to 4 days</li></ul></article>'
            f'<section class="pairs"><h2>Pairs well with</h2>{"".join(tile(o) for o in others(items, i))}</section>'), f'<script type="application/ld+json">{json.dumps(ld)}</script>')
    for n in range(1, 4):
        after = f'<a class="btn" href="/range/{n + 1}/">Load more</a>' if n < 3 else ""
        pages["/range/" if n == 1 else f"/range/{n}/"] = shell("Shop All", f'<h1>Shop All</h1><p>Showing {min(48, n * 18)} of 48</p><div class="tiles">{"".join(tile(p) for p in items[(n - 1) * 18:n * 18])}</div>{after}')
    pages["/"] = shell("Home", '<section class="hero"><h1>Copper, beaten by hand</h1><a href="/range/">Shop the range</a></section>')
    pages["/sitemap.xml"] = index([f"{base}/sitemap-pages.xml", f"{base}/sitemap-shop.xml"])
    pages["/sitemap-pages.xml"] = sitemap([base + u for u in ["/", *menu]])
    pages["/sitemap-shop.xml"] = sitemap([f"{base}/shop/{p['slug']}/" for p in items])
    fill(pages, shell, menu)
    return Store("thatheralane", host, "/", "holdout", items, pages, robots=f"User-agent: *\nDisallow: /cart/\n\nSitemap: {base}/sitemap.xml\n")


def f4() -> Store:
    host = "gombensu.example"
    items = goods("gom", 45, {"Bình hoa": "Bình hoa", "Đèn bàn": "Đèn bàn", "Ấm trà": "Ấm trà"},
                  ["An Nhiên", "Bình Minh", "Cỏ May", "Dã Quỳ", "Hạ Long", "Hoàng Hôn", "Lá Sen", "Mây Trắng", "Mùa Thu", "Ngọc Lan", "Phù Sa", "Sông Hương", "Sương Mai", "Thanh Trà", "Trăng Non", "Tre Xanh"],
                  ["Xanh lam", "Trắng ngà", "Nâu đất", "Xanh rêu"], ["Nhỏ", "Vừa", "Lớn"], [("Sành nung 1.280 độ", None), ("Sứ trắng", None), ("Đất nung tráng men", None)],
                  "VND", (18, 290, 10000, 0), "GBS{}")
    vnd = lambda v: f"{v:,.0f}₫".replace(",", ".")  # noqa: E731
    menu = {"/san-pham": "Sản phẩm", "/ve-chung-toi": "Về chúng tôi", "/chinh-sach-doi-tra": "Chính sách đổi trả", "/tin-tuc": "Tin tức", "/lien-he": "Liên hệ"}
    def shell(title: str, body: str) -> str:
        nav = "".join(f'<li class="nav-item"><a class="nav-link" href="{u}">{t}</a></li>' for u, t in menu.items())
        return (f'<!DOCTYPE html><html lang="vi"><head><meta charset="UTF-8"><title>{E(title)} - Gốm Bến Sứ</title><link rel="stylesheet" href="/theme/bootstrap.min.css"></head><body><div class="topbar">Hotline 0900 000 000 · Miễn phí giao hàng từ 1.000.000₫</div>'
                f'<nav class="navbar navbar-expand-lg"><a class="navbar-brand" href="/">Gốm Bến Sứ</a><ul class="navbar-nav">{nav}</ul></nav><div class="container">{body}</div><footer class="footer"><p>Gốm Bến Sứ, Bình Dương</p><p>Trang web sử dụng cookie.</p></footer></body></html>')
    def card(p: dict) -> str:
        was = f' <del class="text-muted">{vnd(p["price_original"])}</del>' if p["price_original"] else ""
        return (f'<div class="col-6 col-md-3"><div class="card product-card"><a href="/san-pham/{p["slug"]}"><img class="card-img-top" data-src="/uploads/2026/{p["image"]}" src="/theme/blank.gif"></a><div class="card-body"><h5 class="card-title"><a href="/san-pham/{p["slug"]}">{p["title"]}</a></h5>'
                f'<p class="card-text">{vnd(p["price"])}{was}</p></div></div></div>')
    pages: dict = {}
    for i, p in enumerate(items):
        pairs = [f"{c} / {s}" for c in p["colors"] for s in p["sizes"]] or p["sizes"]
        off = "" if p["available"] else " disabled"
        options = "".join(f'<option value="{9000 + i * 12 + k}"{off}>{v} - {vnd(p["price"])}</option>' for k, v in enumerate(pairs))
        label = "Màu men / Kích thước" if p["colors"] else "Kích thước"
        cost = f'<span class="h3 text-danger">{vnd(p["price"])}</span>' + (f' <del>{vnd(p["price_original"])}</del> <span class="badge">Giảm giá</span>' if p["price_original"] else "")
        state = '<span class="text-success">Còn hàng</span>' if p["available"] else '<span class="text-danger">Hết hàng</span>'
        pages[f"/san-pham/{p['slug']}"] = shell(p["title"], (
            f'<ol class="breadcrumb"><li class="breadcrumb-item"><a href="/">Trang chủ</a></li><li class="breadcrumb-item"><a href="/san-pham">{p["category"]}</a></li><li class="breadcrumb-item active">{p["title"]}</li></ol>'
            f'<div class="row"><div class="col-md-6"><img id="main-photo" class="img-fluid" src="/uploads/2026/{p["image"]}" alt="{p["title"]}"></div><div class="col-md-6"><h1 class="h2">{p["title"]}</h1><p>Mã sản phẩm: <strong>{p["style_ref"]}</strong> | Tình trạng: {state}</p>'
            f'<p>{cost}</p><div class="form-group"><label for="bien-the">{label}</label><select id="bien-the" class="form-control">{options}</select></div><button class="btn btn-primary"{off}>Thêm vào giỏ</button></div></div>'
            f'<h2>Mô tả</h2><ul><li>Chất liệu: {p["raw"]}</li><li>Làm thủ công, mỗi chiếc hơi khác nhau</li><li>Bảo hành vận chuyển 100%</li></ul>'
            f'<h2>Sản phẩm liên quan</h2><div class="row">{"".join(card(o) for o in others(items, i))}</div>'))
    for n in range(1, 5):
        strip = "".join(f'<li class="page-item{" active" if k == n else ""}"><a class="page-link" href="/san-pham?trang={k}">{k}</a></li>' for k in range(1, 5))
        after = f'<li class="page-item"><a class="page-link" href="/san-pham?trang={n + 1}">&raquo;</a></li>' if n < 4 else ""
        pages[f"/san-pham?trang={n}"] = shell("Sản phẩm", f'<h1>Tất cả sản phẩm</h1><div class="row">{"".join(card(p) for p in items[(n - 1) * 12:n * 12])}</div><ul class="pagination">{strip}{after}</ul>')
    pages["/san-pham"] = pages["/san-pham?trang=1"]
    pages["/"] = shell("Trang chủ", f'<div class="jumbotron"><h1>Gốm thủ công</h1><a class="btn" href="/san-pham">Xem sản phẩm</a></div><h2>Nổi bật</h2><div class="row">{"".join(card(p) for p in items[:4])}</div>')
    fill(pages, shell, menu)
    return Store("gombensu", host, "/san-pham", "holdout", items, pages, robots="User-agent: *\nDisallow: /gio-hang\nDisallow: /thanh-toan\n")


def f5() -> Store:
    host = "sacsdujorat.example"
    items = goods("jorat", 42, {"Sacs à dos": "Sac à dos", "Besaces": "Besace", "Sacs de voyage": "Sac de voyage"},
                  "Aubonne Broye Carrouge Dorigny Échallens Froideville Gimel Hermance Joux Lavaux Mézières Naye Orbe Palézieux Venoge".split(),
                  ["Vert sapin", "Ardoise", "Moutarde", "Rouille"], ["S", "M", "L", "XL"],
                  [("Extérieur : 70% coton, 30% polyamide. Doublure : 100% polyester", {"coton": 70, "polyamide": 30}), ("Extérieur : 100% polyamide. Doublure : 100% coton", {"polyamide": 100}), ("100% chanvre", {"chanvre": 100})],
                  "CHF", (70, 1480, 1, 0), "J-{}")
    chf = lambda v: "CHF " + money(v, "’", ".")  # noqa: E731
    menu = {"/boutique/": "Boutique", "/atelier/": "L’atelier", "/reparations/": "Réparations", "/points-de-vente/": "Points de vente", "/conditions/": "Conditions générales"}
    def shell(title: str, body: str, head: str = "") -> str:
        nav = "".join(f'<a href="{u}">{t}</a>' for u, t in menu.items())
        return (f'<!doctype html><html lang="fr-CH"><head><meta charset="utf-8"><title>{E(title)} · Sacs du Jorat</title>{head}</head><body><a class="skip" href="#c">Aller au contenu</a><header class="top"><a href="/">Sacs du Jorat</a><nav>{nav}</nav></header><main id="c">{body}</main>'
                '<footer><p>Cousu dans le canton de Vaud. Livraison CHF 9.00, offerte dès CHF 150.00.</p><p>Ce site n’utilise que les cookies nécessaires.</p></footer></body></html>')
    pages: dict = {}
    for i, p in enumerate(items):
        layer = {"event": "view_item", "ecommerce": {"currency": "CHF", "value": p["price"], "items": [{"item_id": p["style_ref"], "item_name": p["title"], "item_category": p["category"], "price": p["price"], "quantity": 1}]}}
        shades = '<div class="shades" role="group">' + "".join(f'<button type="button" class="dot dot-{slugify(c)}" aria-label="Couleur : {c}" title="{c}"></button>' for c in p["colors"]) + "</div>" if p["colors"] else ""
        gone = p["sizes"][-1] if i % 4 == 1 else None
        sizes = "".join(f'<li><button type="button"{" disabled" if s == gone or not p["available"] else ""}>{s}</button></li>' for s in p["sizes"])
        cost = f'<strong>{chf(p["price"])}</strong> au lieu de <span class="avant">{chf(p["price_original"])}</span>' if p["price_original"] else f'<strong>{chf(p["price"])}</strong>'
        buy = '<button class="cta">Ajouter au panier</button><p class="dispo">En stock, expédié sous 48 h</p>' if p["available"] else '<p class="dispo">Actuellement épuisé</p>'
        also = "".join(f'<li><a href="/boutique/{o["slug"]}/">{o["title"]}</a> <span>{chf(o["price"])}</span></li>' for o in others(items, i, 2))
        pages[f"/boutique/{p['slug']}/"] = shell(p["title"], (
            f'<p class="kicker"><a href="/boutique/">Boutique</a> → {p["category"]}</p><picture><source type="image/webp" srcset="/assets/w800/{p["image"]}?fm=webp 800w"><img src="/assets/{p["image"]}?w=1200" alt="{p["title"]}"></picture><h1>{p["title"]}</h1><p class="montant">{cost}</p>'
            f'{shades}<p>Taille</p><ul class="tailles">{sizes}</ul>{buy}<details open><summary>Matières</summary><p>{p["raw"]}</p></details><details><summary>Entretien</summary><p>Brosser à sec.</p></details><p class="petit">Modèle n° {p["style_ref"]}</p>'
            f'<aside><h2>À voir aussi</h2><ul>{also}</ul></aside>'), f'<script>window.dataLayer=window.dataLayer||[];dataLayer.push({json.dumps(layer, ensure_ascii=False)});</script>')
    for n in range(1, 5):
        cards = "".join(f'<li><a href="/boutique/{p["slug"]}/"><img src="/assets/{p["image"]}?w=400" alt=""><span>{p["title"]}</span></a><span>{chf(p["price"])}</span></li>' for p in items[(n - 1) * 12:n * 12])
        around = (f'<a href="/boutique/{f"page-{n - 1}/" if n > 2 else ""}">← Précédents</a> ' if n > 1 else "") + (f'<a href="/boutique/page-{n + 1}/">Suivants →</a>' if n < 4 else "")
        pages["/boutique/" if n == 1 else f"/boutique/page-{n}/"] = shell("Boutique", f'<h1>Boutique</h1><ul class="grille">{cards}</ul><p class="pages">{around}</p>')
    pages["/"] = shell("Accueil", '<h1>Des sacs qui se réparent</h1><p><a href="/boutique/">Voir les sacs</a></p>')
    fill(pages, shell, menu)
    return Store("sacsdujorat", host, "/boutique/", "holdout", items, pages)


# --- sites that sell nothing ----------------------------------------------

def f6() -> Store:
    """Lost property: everything is in the list, under the day it was found."""
    rng, host, rows, pages = random.Random("lost"), "eskmouth-transit.example", [], {}
    things = "Umbrella with a wooden handle|Child's red wellington boot|Paperback novel|Trumpet case|Grey wool scarf|Reading glasses|Walking stick|Tartan shopping trolley|Silver bracelet|Lunch box|Cycle helmet|Blue rucksack|House keys on a cord|Knitted hat".split("|")
    menu = {"/timetables": "Timetables", "/fares": "Fares", "/lost-property": "Lost property", "/accessibility": "Accessibility", "/contact": "Contact us"}
    days = [f"{d} December 2026" for d in range(18, 0, -1) if d % 7 not in (5, 6)]
    per_day: dict = {d: [] for d in days}
    for i in range(54):
        day = days[i * len(days) // 54]
        rows.append({"reference": f"EM-{7354 - i}", "item": rng.choice(things), "line": rng.choice(["Harbour Line", "Castle Line", "Moor Line", "Airport Line"]),
                     "depot": "" if i % 13 == 4 else rng.choice(["Quay Street", "Northgate", "Priory Road"]), "date_found": day, "status": "Collected" if rng.random() < 0.25 else "Waiting for owner"})
        per_day[day].append(rows[-1])
    def shell(title: str, body: str) -> str:
        nav = "".join(f'<li><a href="{u}">{t}</a></li>' for u, t in menu.items())
        return (f'<!DOCTYPE html><html lang="en-GB"><head><meta charset="utf-8"><title>{E(title)} | Eskmouth Transit</title></head><body><div class="cookie-bar">We use cookies to count visits. <button>OK</button></div><header><a href="/">Eskmouth Transit</a><ul class="menu">{nav}</ul></header>'
                f'<div class="layout"><div class="main">{body}</div><div class="side"><h3>Service updates</h3><ul><li>Castle Line: buses replace trams on 27 December 2026</li><li>Northgate depot closes at 16:00 on Fridays</li></ul></div></div><footer>Eskmouth Transit Authority</footer></body></html>')
    groups = [days[k:k + 5] for k in range(0, len(days), 5)]
    for n, group in enumerate(groups):
        out = ""
        for day in group:
            out += f'<h2 class="day">{day}</h2>' + "".join(
                f'<div class="find{" find--done" if r["status"] == "Collected" else ""}"><p class="find-what">{E(r["item"])}</p><p class="find-meta">Found on <b>{r["line"]}</b>' + (f' · Kept at <b>{r["depot"]}</b>' if r["depot"] else "")
                + f'</p><p class="find-ref">Ref. {r["reference"]}</p><span class="tag">{r["status"]}</span></div>' for r in per_day[day])
        after = f'<a class="older" href="/lost-property/{n + 2}">Older finds</a>' if n + 1 < len(groups) else ""
        pages["/lost-property" if n == 0 else f"/lost-property/{n + 1}"] = shell("Lost property", f'<h1>Lost property</h1><p>We keep what is found on our trams for three months. Quote the reference when you call.</p>{out}<p>{after}</p>')
    pages["/"] = shell("Home", '<h1>Trams for Eskmouth</h1><p>Left something behind? See <a href="/lost-property">lost property</a>.</p>')
    fill(pages, shell, menu)
    return Store("eskmouth", host, "/lost-property", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="lost item")


def f7() -> Store:
    """A library of typefaces, browsed by letter."""
    rng, host, rows, pages = random.Random("type"), "typeshelf.example", [], {}
    stems = "Abberley Ambrosden Birdlip Brockhampton Calverton Corfield Dunmere Eastleach Elmstow Fenwold Garsdon Hambleden Ilmere Kelmsby Lechford Marshwick".split()
    people = ["Ines Aldarondo", "Tomasz Wierzba", "Ruth Okonjo-Hale", "Pella Lindqvist", "Marcus Threlfall", "Yuna Seo"]
    for i, stem in enumerate(sorted(stems * 3)):
        rows.append({"name": f"{stem} {['Sans', 'Text', 'Display'][i % 3]}", "designer": "" if i % 15 == 7 else rng.choice(people), "category": rng.choice(["Serif", "Sans serif", "Slab serif", "Script", "Monospace"]),
                     "styles": rng.randrange(2, 24), "licence": rng.choice(["Open Font License", "Desktop and web", "Personal use only"]), "released": rng.randrange(1994, 2026)})
    menu = {"/browse/a": "Browse", "/designers": "Designers", "/licensing": "Licensing help", "/submit": "Submit a typeface"}
    def shell(title: str, body: str) -> str:
        nav = "".join(f'<a class="px-3 py-2 text-sm hover:underline" href="{u}">{t}</a>' for u, t in menu.items())
        return (f'<!DOCTYPE html><html lang="en" class="h-full antialiased"><head><meta charset="utf-8"/><title>{E(title)} — Typeshelf</title></head><body class="min-h-full bg-white text-zinc-900"><header class="flex items-center justify-between border-b"><a class="font-bold" href="/">Typeshelf</a><nav class="flex">{nav}</nav></header>'
                f'<main class="mx-auto max-w-5xl px-6">{body}</main><footer class="mt-24 border-t text-xs text-zinc-500"><p>Typeshelf has listed typefaces since 2009. 3 cookies, no trackers.</p></footer></body></html>')
    by_letter: dict = {}
    for r in rows:
        by_letter.setdefault(r["name"][0].lower(), []).append(r)
    for i, r in enumerate(rows):
        pairs = "".join(f'<a class="rounded-lg border p-4" href="/typefaces/{slugify(o["name"])}"><p class="text-lg">{o["name"]}</p><p class="text-xs text-zinc-500">{o["category"]}, {o["styles"]} styles</p></a>' for o in others(rows, i))
        facts = "".join(f'<div class="flex justify-between py-3"><span class="text-zinc-500">{k}</span><span class="font-medium">{v}</span></div>' for k, v in (("Designed by", r["designer"]), ("Classification", r["category"]), ("Released", r["released"]), ("Licence", r["licence"]), ("Last update", f"Version 1.{i % 9}")) if v)
        pages[f"/typefaces/{slugify(r['name'])}"] = shell(r["name"], (
            f'<div class="flex items-end justify-between pt-12"><h1 class="text-5xl tracking-tight">{r["name"]}</h1><span class="rounded-full bg-zinc-100 px-3 py-1 text-sm">{r["styles"]} styles</span></div><p class="mt-8 text-4xl leading-snug">Sphinx of black quartz, judge my vow</p>'
            f'<div class="mt-10 divide-y border-y text-sm">{facts}</div><h2 class="mt-16 text-xl">Pairs well with</h2><div class="mt-4 grid grid-cols-3 gap-4">{pairs}</div>'))
    for letter, some in by_letter.items():
        strip = "".join(f'<a class="px-2{" font-bold" if k == letter else ""}" href="/browse/{k}">{k.upper()}</a>' for k in by_letter)
        cards = "".join(f'<li class="py-6"><a class="text-3xl" href="/typefaces/{slugify(r["name"])}">{r["name"]}</a><p class="text-xs text-zinc-500">{r["category"]}</p></li>' for r in some)
        pages[f"/browse/{letter}"] = shell(f"Typefaces: {letter.upper()}", f'<div class="flex flex-wrap py-6">{strip}</div><h1 class="text-sm uppercase">{letter.upper()}</h1><ul class="divide-y">{cards}</ul>')
    pages["/"] = shell("Home", '<h1 class="text-6xl">A shelf of typefaces</h1><a class="underline" href="/browse/a">Start with A</a>')
    fill(pages, shell, menu)
    return Store("typeshelf", host, "/browse/a", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="typeface")


def f8() -> Store:
    """Decisions of a tribunal, on a government content system."""
    rng, host, rows, pages = random.Random("tribunal"), "tenancy-tribunal-ardmore.example", [], {}
    left = "Ashdown Birkett Carrow Delaney Eastwick Fairlie Garrity Holroyd Ibbotson Jarvie Kinsella Lomax Mortlake Nugent Osgood Pickard Quilter Rudge Sallow".split()
    right = ["Colne Estates Ltd", "Ferryside Housing", "Mr T Ravenhill", "Oakbank Lettings Ltd", "Thornbury Trust", "Ms P Ackland"]
    dates = sorted(rng.sample(range(330), 57), reverse=True)
    months = "January February March April May June July August September October November".split()
    iso = [f"2026-{d // 30 + 1:02d}-{min(d % 30 + 1, 28):02d}" for d in dates]
    for i in range(57):
        year, month, day = iso[i].split("-")
        outcome = ["Allowed", "Dismissed", "Allowed in part", "Dismissed", "Withdrawn"][rng.randrange(5)]
        rows.append({"case": f"{left[i % 19]} v {right[(i // 19 + i) % 6]}", "reference": f"AT/2026/{418 - i * 3:04d}", "decision_date": f"{int(day)} {months[int(month) - 1]} {year}",
                     "judge": rng.choice(["H. Aldous", "R. Penhale", "S. Mukherjee", "C. Brannigan"]), "outcome": outcome, "award": f"£{rng.randrange(3, 190) * 50:,}" if outcome.startswith("Allowed") else ""})
    link = lambda r: "/decisions/" + slugify(r["case"])  # noqa: E731
    menu = {"/decisions": "Decisions", "/apply": "Make an application", "/hearings": "Hearings", "/forms": "Forms and fees", "/about": "About the tribunal"}
    def shell(title: str, body: str) -> str:
        nav = "".join(f'<li class="menu-item"><a href="{u}" data-drupal-link-system-path="node/{k + 2}">{t}</a></li>' for k, (u, t) in enumerate(menu.items()))
        return (f'<!DOCTYPE html><html lang="en" dir="ltr"><head><meta charset="utf-8" /><meta name="Generator" content="Drupal 10" /><title>{E(title)} | Ardmore Tenancy Tribunal</title></head><body class="path-node"><div class="dialog-off-canvas-main-canvas"><header role="banner"><a href="/" rel="home">Ardmore Tenancy Tribunal</a>'
                f'<nav role="navigation"><ul class="menu">{nav}</ul></nav></header><main role="main"><div class="region region-content">{body}</div></main><footer role="contentinfo"><p>Application fee: £45. Office open 9am to 4pm.</p><p>This site uses essential cookies only.</p></footer></div></body></html>')
    def box(name: str, label: str, value: str) -> str:
        return f'<div class="field field--name-field-{name} field--label-inline"><div class="field__label">{label}</div><div class="field__item">{value}</div></div>' if value else ""
    for i, r in enumerate(rows):
        year, month, _ = iso[i].split("-")
        cited = "".join(f'<div class="views-row"><a href="{link(o)}" hreflang="en">{E(o["case"])}</a> ({o["reference"]}) {o["outcome"]}</div>' for o in others(rows, i, 2))
        pages[link(r)] = shell(r["case"], (
            f'<h1 class="page-title"><span class="field field--name-title">{E(r["case"])}</span></h1><article class="node node--type-decision">{box("reference", "Case reference", r["reference"])}{box("received", "Application received", f"{i % 27 + 1} December 2025")}'
            f'{box("decided", "Date of decision", f"""<time datetime="{iso[i]}T12:00:00Z">{r["decision_date"]}</time>""")}{box("judge", "Judge", r["judge"])}{box("outcome", "Outcome", r["outcome"])}{box("award", "Amount awarded", r["award"])}'
            f'<div class="field field--name-body"><p>The applicant rented the property from the respondent and paid a deposit of £{600 + i * 5}. The tribunal heard both parties.</p></div></article><div class="block block-views"><h2>Decisions on similar points</h2>{cited}</div>'))
    for n in range(4):
        out = "".join(f'<div class="views-row"><h3><a href="{link(r)}" hreflang="en">{E(r["case"])}</a></h3><div class="views-field">{r["reference"]}</div></div>' for r in rows[n * 15:n * 15 + 15])
        after = f'<li class="pager__item pager__item--next"><a href="?page={n + 1}" title="Go to next page" rel="next"><span class="visually-hidden">Next page</span><span aria-hidden="true">››</span></a></li>' if n < 3 else ""
        pages[f"/decisions?page={n}"] = shell("Decisions", f'<h1 class="page-title">Decisions</h1><div class="views-element-container">{out}</div><nav class="pager"><ul class="pager__items"><li class="pager__item">Page {n + 1}</li>{after}</ul></nav>')
    pages["/decisions"] = pages["/decisions?page=0"]
    pages["/"] = shell("Home", '<h1>Ardmore Tenancy Tribunal</h1><p>Read our <a href="/decisions">decisions</a>.</p>')
    fill(pages, shell, menu)
    return Store("ardmore", host, "/decisions", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="tribunal decision")


def f9() -> Store:
    """A small federation of choirs: one index by region, a hand-written page each."""
    rng, host, rows, pages = random.Random("koren"), "korenbond-lage-venen.example", [], {}
    towns = {"Noord": ["Ooster-Esch", "Vledderveen", "Zuidmaar"], "Midden": ["Harmelerwaard", "Loosbroek", "Eemwijk"], "Zuid": ["Beersum", "Maasheide", "Oploon"]}
    names = ("Cantate Vocaal|De Merels|Kamerkoor Lumen|Zang en Vriendschap|Vrouwenkoor Iris|Mannenkoor De Eendracht|Popkoor Octaaf|Capella Aurora|Gospelkoor Joy|Shantykoor Het Anker|Kinderkoor Pinkeltje|Con Brio|Inter Nos|"
             "Koor Kwintessens|Sint-Janskoor|Vocaal Ensemble Terts|De Nachtegalen|Laudate|Smartlappenkoor Traan|Jongerenkoor Toon|Musica Viva|Dameskoor Allegra|Operakoor Bravo|Buurtkoor De Brug|Byzantijns Koor Ikon").split("|")
    regions = []
    for i, name in enumerate(names):
        regions.append(list(towns)[i % 3])
        rows.append({"choir": name, "town": rng.choice(towns[regions[i]]), "conductor": "" if i % 11 == 5 else rng.choice(["Marijke Hofstra", "Bas van der Laan", "Elly Terpstra", "Joost Wijnands", "Noor Smeets"]),
                     "rehearsals": f"{rng.choice(['maandag', 'dinsdag', 'woensdag', 'donderdag'])} {rng.choice(['19.30', '20.00', '20.15'])} uur", "members": rng.randrange(14, 95), "founded": rng.randrange(1908, 2019)})
    menu = {"/koren/": "Koren", "/agenda/": "Agenda", "/bladmuziek/": "Bladmuziek", "/lid-worden/": "Lid worden", "/bestuur/": "Bestuur"}
    def shell(title: str, body: str) -> str:
        nav = "".join(f'<li class="wp-block-navigation-item"><a class="wp-block-navigation-item__content" href="{u}">{t}</a></li>' for u, t in menu.items())
        return (f'<!DOCTYPE html><html lang="nl-NL"><head><meta charset="UTF-8" /><title>{E(title)} &#8211; Korenbond Lage Venen</title></head><body class="wp-embed-responsive"><header class="wp-block-template-part"><p class="wp-block-site-title"><a href="/">Korenbond Lage Venen</a></p><ul class="wp-block-navigation">{nav}</ul></header>'
                f'<main class="wp-block-group"><h1 class="wp-block-post-title">{E(title)}</h1><div class="entry-content">{body}</div></main><footer><p>Secretariaat: dinsdag en donderdag van 10.00 tot 12.00 uur. Deze site gebruikt cookies.</p></footer></body></html>')
    for i, r in enumerate(rows):
        lines = [("Plaats", r["town"]), ("Dirigent", r["conductor"]), ("Repetities", r["rehearsals"]), ("Aantal leden", r["members"]), ("Opgericht in", r["founded"])]
        near = "".join(f'<li><a href="/koren/{slugify(o["choir"])}/">{o["choir"]}</a> ({o["town"]})</li>' for o in others(rows, i, 2))
        pages[f"/koren/{slugify(r['choir'])}/"] = shell(r["choir"], (
            f'<p>{r["choir"]} zingt graag en zoekt altijd nieuwe stemmen. Kom gerust {rng.randrange(2, 5)} keer meezingen voor je beslist.</p><p>{"<br />".join(f"<strong>{k}:</strong> {v}" for k, v in lines if v)}</p>'
            f'<h2 class="wp-block-heading">Ook in de buurt</h2><ul class="wp-block-list">{near}</ul>'))
    blocks = "".join(f'<h2 class="wp-block-heading">Regio {region}</h2><ul class="wp-block-list">' + "".join(f'<li><a href="/koren/{slugify(r["choir"])}/">{r["choir"]}</a></li>' for r, where in zip(rows, regions) if where == region) + "</ul>" for region in towns)
    pages["/koren/"] = shell("Koren", f"<p>Bij de bond zijn {len(rows)} koren aangesloten.</p>{blocks}")
    pages["/"] = shell("Welkom", '<p>De bond voor koren in de Lage Venen. <a href="/koren/">Bekijk alle koren</a>.</p>')
    fill(pages, shell, menu)
    return Store("lagevenen", host, "/koren/", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="choir")


# --- a redesign -----------------------------------------------------------

def f10() -> Store:
    host, base, old = "combeandfleece.example", "http://combeandfleece.example", woo_items("combe", 46)
    items, pages = moved_prices(old), {}
    gbp = lambda v: "£" + money(v, ",", ".")  # noqa: E731
    menu = {"/shop/": "Shop", "/journal/": "Journal", "/the-mill/": "The mill", "/delivery/": "Delivery", "/contact/": "Contact"}
    def shell(title: str, body: str, head: str = "") -> str:
        nav = "".join(f'<li><a href="{base}{u}">{t}</a></li>' for u, t in menu.items())
        return (f'<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><title>{E(title)} - Combe &amp; Fleece</title>{head}</head><body class="theme-longwool"><header class="masthead"><a href="{base}/">Combe &amp; Fleece</a><ul>{nav}</ul></header>{body}'
                '<footer class="colophon"><p>Free UK delivery over £75.00.</p><p>We use cookies to keep your basket.</p></footer></body></html>')
    for i, p in enumerate(items):
        cost = f'<p class="buybox__price buybox__price--sale"><span class="sr-only">Now</span> {gbp(p["price"])} <span class="buybox__was">Was {gbp(p["price_original"])}</span></p>' if p["price_original"] else f'<p class="buybox__price">{gbp(p["price"])}</p>'
        colours = "".join(f'<li class="chip"><img src="{base}/swatches/{c.lower()}.png" alt="{c}"></li>' for c in p["colors"])
        sizes = "".join(f'<option value="{s.lower()}">{s}</option>' for s in p["sizes"])
        state = '<p class="buybox__stock is-in">In stock</p><button>Add to basket</button>' if p["available"] else '<p class="buybox__stock is-out">Out of stock</p>'
        also = "".join(f'<div class="mini"><a href="{base}/product/{o["slug"]}/">{o["title"]}</a><span>{gbp(o["price"])}</span></div>' for o in others(items, i))
        pages[f"/product/{p['slug']}/"] = shell(p["title"], (
            f'<div class="trail"><a href="{base}/">Home</a><a href="{base}/shop/">{p["category"]}</a><span>{p["title"]}</span></div><main class="split"><div class="split__media"><img src="{base}/wp-content/uploads/{p["image"]}" alt="{p["title"]}"></div>'
            f'<div class="buybox"><h1>{p["title"]}</h1>{cost}<h2>Colour</h2><ul class="chips">{colours}</ul><label>Size <select name="size"><option value="">Choose a size</option>{sizes}</select></label>{state}</div>'
            f'<div class="panels"><section><h2>What it’s made of</h2><p>{p["raw"]}</p><p>Cushion pad, where there is one: 100% feather</p></section><section><h2>The small print</h2><p>Model {p["style_ref"]}</p><p>Made in small batches.</p></section></div></main>'
            f'<div class="minis"><h2>You may also like</h2>{also}</div>'), f'<meta property="og:image" content="{base}/wp-content/uploads/{p["image"]}"><meta property="product:price:currency" content="GBP">')
    for n in range(1, 5):
        cards = "".join(f'<div class="mini"><a href="{base}/product/{p["slug"]}/">{p["title"]}</a><span>{gbp(p["price"])}</span></div>' for p in items[(n - 1) * 12:n * 12])
        after = f'<a class="forward" href="{base}/shop/page/{n + 1}/">More from the shop</a>' if n < 4 else ""
        pages["/shop/" if n == 1 else f"/shop/page/{n}/"] = shell("Shop", f'<main><h1>Shop</h1><div class="minis">{cards}</div>{after}</main>')
    pages["/"] = shell("Home", f'<main><h1>Our new look, the same old looms</h1><a href="{base}/shop/">Go to the shop</a></main>')
    pages["/sitemap_index.xml"] = index([f"{base}/page-sitemap.xml", f"{base}/product-sitemap.xml"])
    pages["/page-sitemap.xml"] = sitemap([base + u for u in ["/", *menu]])
    pages["/product-sitemap.xml"] = sitemap([f"{base}/product/{p['slug']}/" for p in items])
    fill(pages, lambda title, body: shell(title, f"<main>{body}</main>"), menu)
    return Store("combefleece", host, "/", "holdout", items, pages, robots=f"User-agent: *\nDisallow: /basket/\nSitemap: {base}/sitemap_index.xml\n", kind="repair", old_parser=WOO_PARSER, old_truth=old,
                 correction={"slug": old[4]["slug"], "field": "composition", "value": old[4]["raw"], "why": "the cushion pad was read as the fabric"},
                 notes="Reads the product table; the cushion pad row is not the fabric.")


BUILDERS = [f1, f2, f3, f4, f5, f6, f7, f8, f9, f10]
