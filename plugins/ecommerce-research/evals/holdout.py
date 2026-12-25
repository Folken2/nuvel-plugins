"""Ten made-up websites nobody tuned the scraper on. Written blind: don't open it to tune.

Same format as stores.py: a truth, and the pages that publish it. Standard library only; deterministic.
"""

from __future__ import annotations

import json
import random
import re

from stores import WOO_PARSER, E, Store, index, money, moved_prices, sitemap, woo_items

LETTERS = {**dict(zip("абвгґдезиіїйклмнопрстуфьё'’", ["a", "b", "v", "h", "g", "d", "e", "z", "y", "i", "i", "i", "k", "l", "m", "n", "o", "p", "r", "s", "t", "u", "f", "", "e", "", ""])),
           "ж": "zh", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch", "ю": "iu", "я": "ia", "є": "ie",
           **dict(zip("áàäâãéèëêíìïîóòöôõúùüûñçşğıå", "aaaaaeeeeiiiiooooouuuuncsgia"))}


def slugify(text: str, dash: str = "-") -> str:
    plain = "".join(LETTERS.get(c, c) for c in text.lower())
    return re.sub(r"[^a-z0-9]+", dash, plain).strip(dash)


def doc(title: str, body: str, lang: str, top: str, foot: str, head: str = "", prefix: str = "c") -> str:
    css = "".join(f".{prefix}{i}{{margin:0 {i}px;flex:{i % 5} 1 auto}}" for i in range(90))
    return (f'<!DOCTYPE html>\n<html lang="{lang}">\n<head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f"<title>{E(title)}</title><style>{css}</style>{head}</head>\n<body>{top}{body}{foot}</body></html>")


def goods(seed: str, n: int, kinds: dict, names: str, palette: list, sizes: dict, fabrics: list, currency: str,
          low: float, high: float, tidy, ref: str, ext: str = "jpg") -> list[dict]:
    """`kinds` maps a category to its nouns, `sizes` a category to its sizes; a fabric is (text, {fibre: percent} or None)."""
    rng, out, used = random.Random(seed), [], set()
    for i in range(n):
        category = list(kinds)[i % len(kinds)]
        title = f"{rng.choice(kinds[category])} {rng.choice(names.split())}"
        while title in used:
            title = f"{rng.choice(kinds[category])} {rng.choice(names.split())}"
        used.add(title)
        full, sale, (raw, fibres) = tidy(rng.uniform(low, high)), i % 7 in (2, 5), rng.choice(fabrics)
        out.append({"slug": slugify(title), "title": title, "category": category, "currency": currency,
                    "price": tidy(full * rng.choice([0.6, 0.7, 0.8])) if sale else full, "price_original": full if sale else None,
                    "colors": sorted(rng.sample(palette, rng.randint(1, 3))), "sizes": list(sizes[category]), "available": i % 11 != 6,
                    "raw": raw, "fibres": fibres, "style_ref": ref.format(rng.randrange(10, 99) * 100 + i), "image": f"{slugify(title)}.{ext}"})
    return out


def neighbours(items: list, i: int, k: int = 3) -> list:
    return [items[(i + step) % len(items)] for step in (4, 9, 17)[:k]]


def f1() -> Store:
    host, pages = "kuurapaja.example", {}
    base = f"http://{host}"
    items = goods("kuura", 51, {"Mukit": ["Muki", "Kahvikuppi"], "Kulhot": ["Kulho", "Salaattikulho"], "Vaasit": ["Maljakko", "Pullovaasi"]},
                  "Halla Lumi Routa Tyyni Usva Aamu Kajo Sarastus Ranta Kivi Virta Suvi", ["Hiekka", "Savi", "Sammal", "Yönsininen", "Valkoinen"],
                  {"Mukit": ["2,5 dl", "3,5 dl"], "Kulhot": ["15 cm", "21 cm", "28 cm"], "Vaasit": []},
                  [("Kivitavara", None), ("Posliini", None), ("Punasavi, lasitettu", None)], "EUR", 18, 140, lambda x: round(x) - 0.1, "KP-{}")
    cats = {c: f"/{slugify(c)}.html" for c in ["Mukit", "Kulhot", "Vaasit"]}
    menu = "".join(f'<li class="level0 nav-{i} category-item"><a href="{base}{u}" class="level-top"><span>{c}</span></a></li>' for i, (c, u) in enumerate([*cats.items(), ("Tarjoukset", "/tarjoukset.html")]))
    top = (f'<div class="page-wrapper"><header class="page-header"><a class="logo" href="{base}/"><img src="{base}/static/logo.svg" alt="Kuurapaja"></a><nav class="navigation"><ul>{menu}</ul></nav>'
           '<div class="minicart-wrapper"><span class="counter-number">0</span> Ostoskori <span class="price">0,00 €</span></div></header>')
    foot = ('<footer class="page-footer"><ul><li><a href="/toimitus">Toimitus ja palautus</a></li><li><a href="/yhteys">Ota yhteyttä</a></li></ul>'
            '<small>© Kuurapaja Oy, Fiskari</small></footer><div class="message cookie" role="alert">Käytämme evästeitä. <button>Hyväksy</button></div></div>')
    make = lambda t, b, h="": doc(t, b, "fi", top, foot, h, "col-m-")  # noqa: E731
    def box(p: dict, pid: int) -> str:
        one = lambda v, kind: f'<span id="{"old" if kind == "oldPrice" else "product"}-price-{pid}" data-price-amount="{v:g}" data-price-type="{kind}" class="price-wrapper"><span class="price">{money(v)} €</span></span>'  # noqa: E731
        if not p["price_original"]:
            return f'<div class="price-box price-final_price" data-product-id="{pid}">{one(p["price"], "finalPrice")}</div>'
        return (f'<div class="price-box price-final_price" data-product-id="{pid}"><span class="special-price"><span class="price-label">Erikoishinta</span>{one(p["price"], "finalPrice")}</span>'
                f'<span class="old-price"><span class="price-label">Normaalihinta</span>{one(p["price_original"], "oldPrice")}</span></div>')
    def tile(p: dict) -> str:
        return (f'<li class="item product product-item"><a class="product-item-link" href="{base}/{p["slug"]}.html">{E(p["title"])}</a>{box(p, 500 + items.index(p))}</li>')
    for i, p in enumerate(items):
        options = [("93", "color", "Väri", p["colors"])] + ([("141", "koko", "Koko", p["sizes"])] if p["sizes"] else [])
        config = {"attributes": {a: {"id": a, "code": code, "label": label, "options": [{"id": str(40 + k), "label": v, "products": [str(900 + i)]} for k, v in enumerate(values)]} for a, code, label, values in options}}
        photo = f"{base}/media/catalog/product/cache/7c1a/{p['image']}"
        gallery = {"[data-gallery-role=gallery-placeholder]": {"mage/gallery/gallery": {"data": [{"img": photo, "caption": p["title"], "isMain": True}, {"img": photo.replace(".jpg", "_2.jpg"), "isMain": False}]}}}
        rows = [("Materiaali", p["raw"]), ("Konepesu", "Kyllä" if i % 3 else "Ei"), ("Valmistusmaa", "Suomi")]
        body = (f'<div class="breadcrumbs"><ul class="items"><li><a href="/">Etusivu</a></li><li><a href="{cats[p["category"]]}">{p["category"]}</a></li><li><strong>{E(p["title"])}</strong></li></ul></div>'
                f'<main id="maincontent"><div class="product-info-main"><h1 class="page-title"><span class="base" itemprop="name">{E(p["title"])}</span></h1><div class="product-info-price">{box(p, 500 + i)}'
                f'<div class="product-info-stock-sku"><div class="stock {"available" if p["available"] else "unavailable"}"><span>{"Varastossa" if p["available"] else "Loppu varastosta"}</span></div>'
                f'<div class="product attribute sku"><strong class="type">Tuotenumero</strong> <div class="value" itemprop="sku">{p["style_ref"]}</div></div></div></div>'
                f'<div class="swatch-opt" data-role="swatch-options"></div><script type="text/x-magento-init">{json.dumps({"[data-role=swatch-options]": {"Magento_Swatches/js/swatch-renderer": {"jsonConfig": config}}})}</script></div>'
                f'<div class="product media"><script type="text/x-magento-init">{json.dumps(gallery)}</script></div>'
                f'<div class="additional-attributes-wrapper"><table class="data table additional-attributes"><tbody>{"".join(f"<tr><th>{k}</th><td data-th={chr(34)}{k}{chr(34)}>{E(v)}</td></tr>" for k, v in rows)}</tbody></table></div>'
                f'<div class="block related"><strong>Sopii yhteen</strong><ol>{"".join(tile(q) for q in neighbours(items, i))}</ol></div></main>')
        pages[f"/{p['slug']}.html"] = make(p["title"], body, f'<meta property="og:type" content="product"><meta property="og:image" content="{photo}"><meta property="product:price:currency" content="EUR">')
    for name, path in [*cats.items(), ("Tarjoukset", "/tarjoukset.html")]:
        some = [p for p in items if (p["price_original"] if name == "Tarjoukset" else p["category"] == name)]
        for n in range(1, (len(some) - 1) // 8 + 2):
            nxt = f'<li class="item pages-item-next"><a class="action next" href="{base}{path}?p={n + 1}" title="Seuraava"><span>Seuraava</span></a></li>' if n * 8 < len(some) else ""
            pages[f"{path}?p={n}"] = make(name, f'<main><h1>{name}</h1><p class="toolbar-amount">{len(some)} tuotetta</p><ol class="products list items">{"".join(tile(p) for p in some[(n - 1) * 8:n * 8])}</ol><ul class="pages-items">{nxt}</ul></main>')
        pages[path] = pages[f"{path}?p=1"]
    pages["/"] = make("Kuurapaja", f'<main><h1>Käsin dreijattua Fiskarista</h1><p>Ilmainen toimitus yli 80 € tilauksiin.</p><ol>{"".join(tile(p) for p in items[:4])}</ol></main>')
    pages["/toimitus"], pages["/yhteys"] = make("Toimitus", "<main><p>Toimitus 2–4 arkipäivää, 5,90 €.</p></main>"), make("Yhteys", "<main><p>Avoinna ma–pe 10–17.</p></main>")
    return Store("kuurapaja", host, "/", "holdout", items, pages, robots="User-agent: *\nDisallow: /checkout/\nDisallow: /customer/\n")


def f2() -> Store:
    host, pages = "pamukhane.example", {}
    items = goods("pamuk", 54, {"Havlu": ["Banyo Havlusu", "El Havlusu"], "Bornoz": ["Bornoz", "Kimono Bornoz"], "Yorgan": ["Yorgan", "Yazlık Yorgan"]},
                  "Ege Defne Zeytin Yakamoz Lodos Poyraz Mercan Nehir Badem Asma Karanfil", ["Krem", "Beyaz", "Açık Gri", "Lacivert", "Hardal"],
                  {"Havlu": ["50x90", "70x140"], "Bornoz": ["S", "M", "L", "XL"], "Yorgan": ["155x215", "195x215"]}, [("", None)], "TRY", 290, 5200, lambda x: round(x) - 0.1, "PH{}")
    rng = random.Random("doku")
    plain = [("%100 Pamuk", {"pamuk": 100}), ("%70 Pamuk %30 Bambu", {"pamuk": 70, "bambu": 30}), ("%85 Pamuk, %15 Polyester", {"pamuk": 85, "polyester": 15})]
    filled = [("Dış kumaş: %100 Pamuk - Dolgu: %100 Yün", {"pamuk": 100}), ("Dış kumaş: %60 Keten %40 Pamuk - Dolgu: %100 Polyester", {"keten": 60, "pamuk": 40})]
    for p in items:
        p["raw"], p["fibres"] = rng.choice(filled if p["category"] == "Yorgan" else plain)
    tl = lambda v: f"{money(v)} TL"  # noqa: E731
    top = ('<div class="ustBar">1.500 TL ve üzeri kargo bedava</div><div id="header"><a href="/"><b>PAMUKHANE</b></a><form action="/arama"><input name="kelime" placeholder="Ürün ara"></form>'
           '<div class="menu"><a href="/tum-urunler">Tüm Ürünler</a><a href="/magazalar">Mağazalar</a><a href="/hakkimizda">Hakkımızda</a></div></div>')
    foot = '<div id="footer"><a href="/hakkimizda">Hakkımızda</a> <a href="/magazalar">Mağazalarımız</a><p>Müşteri hizmetleri: hafta içi 09:00-18:00</p></div><div class="cerez">Sitemizde çerez kullanılmaktadır. <a href="#">Tamam</a></div>'
    make = lambda t, b, h="": doc(f"{t} | Pamukhane", b, "tr", top, foot, h, "kol")  # noqa: E731
    def card(p: dict) -> str:
        was = f'<div class="discountPrice"><span>{tl(p["price_original"])}</span></div>' if p["price_original"] else ""
        return f'<div class="productItem"><a class="detailLink" href="/urun/{p["slug"]}" title="{E(p["title"])}"><img src="/bos.gif" data-original="/Resim/k/{p["image"]}"></a><div class="productName"><a href="/urun/{p["slug"]}">{E(p["title"])}</a></div>{was}<div class="showcasePrice">{tl(p["price"])}</div></div>'
    for i, p in enumerate(items):
        off = f'<div class="indirimOrani">%{round(100 - 100 * p["price"] / p["price_original"])} indirim</div><span class="eskiFiyat">{tl(p["price_original"])}</span>' if p["price_original"] else ""
        gone = (lambda k: not p["available"] or (i % 4 == 1 and k == 0))  # sometimes only the first size has run out
        sizes = "".join(f'<span class="beden{" stokYok" if gone(k) else ""}" data-id="{k}">{s}</span>' for k, s in enumerate(p["sizes"]))
        colors = "".join(f'<a class="renk" href="javascript:void(0)" title="{c}"><img src="/renk/{slugify(c)}.png" alt="{c}"></a>' for c in p["colors"])
        buy = '<a class="btnSepet" href="javascript:sepeteEkle()">Sepete Ekle</a>' if p["available"] else '<span class="btnTukendi">Tükendi</span> <a href="javascript:haberVer()">Gelince Haber Ver</a>'
        body = (f'<div class="yol"><a href="/">Anasayfa</a> &gt; <a href="/tum-urunler">{p["category"]}</a> &gt; {E(p["title"])}</div><div class="urunDetay"><div class="resim"><img id="anaResim" src="/bos.gif" data-original="/Resim/b/{p["image"]}"></div>'
                f'<h1>{E(p["title"])}</h1><div class="stokKodu">Stok Kodu : {p["style_ref"]}</div><div class="fiyat">{off}<span class="satisFiyati">{tl(p["price"])}</span></div><div class="taksit">3 taksit x {tl(round(p["price"] / 3, 2))}</div>'
                f'<div class="secenek"><label>Renk</label>{colors}</div><div class="secenek"><label>Ebat</label>{sizes}</div>{buy}</div>'
                f'<div class="sekme"><h3>Ürün Özellikleri</h3><ul><li>Kumaş: {E(p["raw"])}</li><li>Yıkama: 40 derecede yıkanır</li><li>Üretim yeri: Denizli</li></ul></div>'
                f'<div class="benzer"><h3>Benzer Ürünler</h3>{"".join(card(q) for q in neighbours(items, i))}</div>')
        pages[f"/urun/{p['slug']}"] = make(p["title"], body, f'<script>var dataLayer=[{{"event":"urunDetay","paraBirimi":"TRY","urunId":{7100 + i}}}];</script>')
    last = (len(items) - 1) // 16 + 1
    for n in range(1, last + 1):
        nums = "".join(f'<b>{k}</b>' if k == n else f'<a href="/tum-urunler?sayfa={k}">{k}</a>' for k in range(1, last + 1))
        pages[f"/tum-urunler?sayfa={n}"] = make("Tüm Ürünler", f'<h1>Tüm Ürünler</h1><span>{len(items)} ürün listeleniyor</span><div class="urunListe">{"".join(card(p) for p in items[(n - 1) * 16:n * 16])}</div><div class="sayfalama">{nums}</div>')
    pages["/tum-urunler"] = pages["/tum-urunler?sayfa=1"]
    pages["/"] = make("Anasayfa", '<div class="slider"><a href="/tum-urunler"><h2>Yıl sonu fırsatları</h2></a></div>' + "".join(card(p) for p in items[20:24]))
    pages["/hakkimizda"], pages["/magazalar"] = make("Hakkımızda", "<p>1974'ten beri Denizli'de dokuyoruz.</p>"), make("Mağazalar", "<p>Denizli, İzmir ve Bursa.</p>")
    return Store("pamukhane", host, "/tum-urunler", "holdout", items, pages, robots="User-agent: *\nDisallow: /sepet\nDisallow: /arama\n")


def f3() -> Store:
    host, pages = "tussocklane.example", {}
    base = f"http://{host}"
    items = goods("tussock", 48, {"Shirts": ["Overshirt", "Work Shirt"], "Knitwear": ["Crew Jumper", "Cardigan"], "Rainwear": ["Rain Jacket", "Parka"], "Camp Kitchen": ["Enamel Mug", "Billy Pot"]},
                  "Rakaia Tasman Kea Rimu Kowhai Waihao Matai Otira Hakea Tarn", ["Bark", "Fern", "Ink", "Ochre", "Stone"],
                  {"Shirts": ["S", "M", "L", "XL"], "Knitwear": ["XS", "S", "M", "L"], "Rainwear": ["S", "M", "L"], "Camp Kitchen": []}, [("", None)], "NZD", 25, 480, lambda x: float(round(x)), "TL-{}")
    cloth = {"Shirts": [("98% cotton, 2% elastane", {"cotton": 98, "elastane": 2}), ("55% hemp, 45% cotton", {"hemp": 55, "cotton": 45})],
             "Knitwear": [("100% merino wool", {"merino wool": 100}), ("80% lambswool, 20% nylon", {"lambswool": 80, "nylon": 20})],
             "Rainwear": [("Shell: 100% nylon. Lining: 100% polyester", {"nylon": 100}), ("Shell: 65% polyester, 35% cotton. Lining: 100% nylon", {"polyester": 65, "cotton": 35})], "Camp Kitchen": [("", None)]}
    cats = {c: f"/{slugify(c)}/" for c in cloth}
    top = ('<a class="skip" href="#main">Skip to content</a><div class="banner">Free shipping in New Zealand over $150</div><header class="header"><h1 class="header-logo"><a href="/">Tussock Lane</a></h1><nav class="navPages">'
           + "".join(f'<a class="navPages-action" href="{base}{u}">{c}</a>' for c, u in cats.items()) + '<a class="navPages-action" href="/shop-all/">Shop all</a></nav></header>')
    foot = '<footer class="footer"><h5>Info</h5><a href="/shipping-returns/">Shipping &amp; returns</a><a href="/our-story/">Our story</a><p>All prices are in NZD.</p></footer>'
    make = lambda t, b, h="": doc(f"{t} - Tussock Lane", b, "en-NZ", top, foot, h, "grid-")  # noqa: E731
    def card(p: dict) -> str:
        was = f'<span class="price price--rrp">${p["price_original"]:,.2f}</span> ' if p["price_original"] else ""
        return f'<li class="product"><article class="card"><h4 class="card-title"><a href="{base}/{p["slug"]}/">{E(p["title"])}</a></h4><div class="card-text">{was}<span class="price">${p["price"]:,.2f}</span></div></article></li>'
    for i, p in enumerate(items):
        p["raw"], p["fibres"] = cloth[p["category"]][i // 4 % 2 % len(cloth[p["category"]])]
        url, photo, variants = f"{base}/{p['slug']}/", f"{base}/images/stencil/1280x1280/products/{180 + i}/{p['image']}", []
        for c in p["colors"]:
            for k, s in enumerate(p["sizes"] or [None]):
                stocked = p["available"] and not (i % 3 == 0 and k == 1)
                variants.append({"@type": "Product", "sku": f"{p['style_ref']}-{c[:3].upper()}{'-' + s if s else ''}", "name": f"{p['title']} - {c}{' / ' + s if s else ''}", "color": c, **({"size": s} if s else {}), "image": photo,
                                 "offers": {"@type": "Offer", "url": url, "priceCurrency": "NZD", "price": f"{p['price']:.2f}", "availability": f"https://schema.org/{'InStock' if stocked else 'OutOfStock'}"}})
        group = {"@context": "https://schema.org/", "@type": "ProductGroup", "name": p["title"], "url": url, "productGroupID": p["style_ref"], "brand": {"@type": "Brand", "name": "Tussock Lane"},
                 "variesBy": ["https://schema.org/color"] + (["https://schema.org/size"] if p["sizes"] else []), "hasVariant": variants}
        price = (f'<div class="price-section">Was: <span class="price price--rrp">${p["price_original"]:,.2f}</span></div><div class="price-section">Now: <span class="price price--withoutTax">${p["price"]:,.2f}</span></div>'
                 if p["price_original"] else f'<div class="price-section"><span class="price price--withoutTax">${p["price"]:,.2f}</span></div>')
        pick = lambda label, values: f'<div class="form-field"><label>{label}: <small>Required</small></label>{"".join(f"<label class=form-option><span>{v}</span></label>" for v in values)}</div>' if values else ""  # noqa: E731
        stock = '<input type="submit" id="form-action-addToCart" value="Add to Cart">' if p["available"] else '<p class="alertBox">Sold out. This item is currently unavailable.</p>'
        fabric = f"<h3>Fabric</h3><p>{E(p['raw'])}</p>" if p["raw"] else ""
        body = (f'<ol class="breadcrumbs"><li><a href="/">Home</a></li><li><a href="{cats[p["category"]]}">{p["category"]}</a></li><li>{E(p["title"])}</li></ol><main id="main" class="productView"><img class="productView-image" src="{photo}" alt="{E(p["title"])}">'
                f'<h1 class="productView-title">{E(p["title"])}</h1>{price}<dl class="productView-info"><dt>SKU:</dt><dd>{p["style_ref"]}</dd><dt>Weight:</dt><dd>0.{3 + i % 6} kg</dd></dl>{pick("Colour", p["colors"])}{pick("Size", p["sizes"])}{stock}'
                f'<article class="productView-description"><h2>Description</h2><p>Built for wet valleys and slow mornings.</p>{fabric}</article></main><section class="related"><h2>Customers also viewed</h2><ul>{"".join(card(q) for q in neighbours(items, i))}</ul></section>')
        pages[f"/{p['slug']}/"] = make(p["title"], body, f'<script type="application/ld+json">{json.dumps(group)}</script>')
    for name, path in [*cats.items(), ("Shop all", "/shop-all/")]:
        some = [p for p in items if name in ("Shop all", p["category"])]
        for n in range(1, (len(some) - 1) // 10 + 2):
            nxt = f'<li class="pagination-item--next"><a href="{base}{path}?page={n + 1}">Next</a></li>' if n * 10 < len(some) else ""
            pages[f"{path}?page={n}"] = make(name, f'<main id="main"><h1 class="page-heading">{name}</h1><ul class="productGrid">{"".join(card(p) for p in some[(n - 1) * 10:n * 10])}</ul><ul class="pagination-list">{nxt}</ul></main>')
        pages[path] = pages[f"{path}?page=1"]
    pages["/"] = make("Home", f'<main id="main"><h2>Winter is close</h2><a class="button" href="/rainwear/">See rainwear</a><ul>{"".join(card(p) for p in items[8:12])}</ul></main>')
    pages["/shipping-returns/"], pages["/our-story/"] = make("Shipping", "<main><p>Returns within 30 days.</p></main>"), make("Our story", "<main><p>Started in a Canterbury woolshed.</p></main>")
    pages["/xmlsitemap.php"] = index([f"{base}/xmlsitemap.php?type=pages&page=1", f"{base}/xmlsitemap.php?type=products&page=1"])
    pages["/xmlsitemap.php?type=pages&page=1"] = sitemap([f"{base}/shipping-returns/", f"{base}/our-story/"])
    pages["/xmlsitemap.php?type=products&page=1"] = sitemap([f"{base}/{p['slug']}/" for p in items])
    return Store("tussocklane", host, "/shop-all/", "holdout", items, pages, robots=f"User-agent: *\nDisallow: /cart.php\nDisallow: /account.php\nSitemap: {base}/xmlsitemap.php\n")


def f4() -> Store:
    host, pages = "dzyga-toys.example", {}
    items = goods("dzyga", 45, {"Конструктори": ["Конструктор", "Будиночок"], "Каталки": ["Каталка", "Візок"], "Пазли": ["Пазл", "Мозаїка"]},
                  "Лелека Їжачок Равлик Карпати Веселка Сова Кит Журавлик Лисичка Ведмедик", ["Жовтий", "Зелений", "Синій", "Червоний", "Натуральний"],
                  {"Конструктори": ["24 деталі", "60 деталей"], "Каталки": [], "Пазли": ["20 см", "30 см"]}, [("Бук", None), ("Липа, водна фарба", None), ("Березова фанера", None)],
                  "UAH", 240, 3900, lambda x: float(round(x / 10) * 10), "{}")
    for i, p in enumerate(items):
        if i % 9 == 4:
            p["style_ref"] = None
        if i % 10 == 7:
            p["colors"] = []
    uah = lambda v: f"{v:,.0f}".replace(",", "\u00a0") + "\u00a0₴"  # noqa: E731
    cats = {c: f"/ua/{slugify(c)}/" for c in ["Конструктори", "Каталки", "Пазли"]}
    top = ('<header class="header"><div class="header__top"><a href="/ua/dostavka/">Доставка і оплата</a><a href="/ua/kontakty/">Контакти</a></div><a class="header__logo" href="/ua/">Дзиґа</a><ul class="products-menu">'
           + "".join(f'<li class="products-menu__item"><a href="{u}">{c}</a></li>' for c, u in cats.items()) + "</ul></header>")
    foot = '<footer class="footer"><p>Дерев’яні іграшки зі Львова</p><a href="/ua/dostavka/">Доставка і оплата</a></footer><section class="cookies">Ми використовуємо файли cookie.</section>'
    make = lambda t, b, h="": doc(t, b, "uk", top, foot, h, "l-")  # noqa: E731
    def card(p: dict) -> str:
        was = f'<div class="catalogCard-oldPrice">{uah(p["price_original"])}</div>' if p["price_original"] else ""
        return f'<li class="catalog-grid__item"><div class="catalogCard-title"><a href="/ua/{p["slug"]}/">{E(p["title"])}</a></div>{was}<div class="catalogCard-price">{uah(p["price"])}</div></li>'
    for i, p in enumerate(items):
        was = f'<div class="product-price__old-price">{uah(p["price_original"])}</div>' if p["price_original"] else ""
        sizes = f'<div class="modification"><div class="modification__title">Розмір</div><select><option value="">Оберіть варіант</option>{"".join(f"<option value={k}>{s}</option>" for k, s in enumerate(p["sizes"], 1))}</select></div>' if p["sizes"] else ""
        facts = [("Матеріал", p["raw"]), ("Колір", ", ".join(p["colors"])), ("Вік", f"від {1 + i % 4} років"), ("Країна виробник", "Україна")]
        body = (f'<nav class="breadcrumbs"><a href="/ua/"><span>Головна</span></a><a href="{cats[p["category"]]}"><span>{p["category"]}</span></a><span>{E(p["title"])}</span></nav><section class="product"><div class="gallery"><a href="/content/images/{i + 3}/{p["image"]}"><img src="/content/images/{i + 3}/480x480/{p["image"]}" alt="{E(p["title"])}"></a></div>'
                f'<h1 class="product-title">{E(p["title"])}</h1>' + (f'<div class="product-header__code">Артикул: {p["style_ref"]}</div>' if p["style_ref"] else "") +
                f'<div class="product-header__availability">{"В наявності" if p["available"] else "Немає в наявності"}</div>{sizes}<div class="product-price">{was}<div class="product-price__item">{uah(p["price"])}</div></div>'
                f'<a class="btn">{"Купити" if p["available"] else "Повідомити про наявність"}</a><h2>Характеристики</h2><table class="product-features__table">{"".join(f"<tr><th>{k}</th><td>{E(v)}</td></tr>" for k, v in facts if v)}</table>'
                f'<p>Безкоштовна доставка від {uah(1500)}.</p></section><section class="recommended"><h2>З цим купують</h2><ul>{"".join(card(q) for q in neighbours(items, i))}</ul></section>')
        pages[f"/ua/{p['slug']}/"] = make(p["title"], body)
    for name, path in cats.items():
        some = [p for p in items if p["category"] == name]
        for n in range(1, (len(some) - 1) // 6 + 2):
            nxt = f'<a class="pager__item pager__item--forth" href="{path}filter/page={n + 1}/">Далі</a>' if n * 6 < len(some) else ""
            pages[f"{path}filter/page={n}/"] = make(name, f'<h1>{name}</h1><ul class="catalog-grid">{"".join(card(p) for p in some[(n - 1) * 6:n * 6])}</ul><nav class="pager">{nxt}</nav>')
        pages[path] = pages[f"{path}filter/page=1/"]
    pages["/ua/"] = make("Дзиґа", '<div class="frontBrands"><h1>Іграшки, що живуть довго</h1></div>' + "".join(f'<a class="tile" href="{u}">{c}</a>' for c, u in cats.items()))
    pages["/ua/dostavka/"], pages["/ua/kontakty/"] = make("Доставка", "<p>Доставка поштою 1–3 дні, від 70 ₴.</p>"), make("Контакти", "<p>Львів, пн–пт 9:00–18:00</p>")
    return Store("dzyga", host, "/ua/", "holdout", items, pages)


def flat(value: object) -> list:
    """One array where every member is the position of another, as some frameworks ship a page's data."""
    out: list = []
    def put(v: object) -> int:
        at = len(out)
        out.append(None)
        out[at] = {k: put(x) for k, x in v.items()} if isinstance(v, dict) else [put(x) for x in v] if isinstance(v, list) else v
        return at
    put(value)
    return out


def f5() -> Store:
    host, pages = "quillaymochilas.example", {}
    items = goods("quillay", 50, {"Mochilas": ["Mochila", "Mochila Urbana"], "Bolsos": ["Bolso", "Bandolera"], "Estuches": ["Estuche", "Neceser"]},
                  "Aconcagua Baker Cochamó Elqui Futa Lonquén Maipo Ñuble Petrohué Rapel Toltén", ["Arena", "Negro", "Petróleo", "Terracota", "Verde musgo"],
                  {"Mochilas": ["18 L", "25 L", "32 L"], "Bolsos": ["Chico", "Grande"], "Estuches": []},
                  [("Exterior: 100% poliéster reciclado. Forro: 100% nylon", {"poliéster reciclado": 100}), ("60% algodón, 40% poliéster", {"algodón": 60, "poliéster": 40}), ("100% algodón", {"algodón": 100}), ("Cuero vacuno", None)],
                  "CLP", 9000, 120000, lambda x: float(round(x / 1000) * 1000 - 10), "Q{}", "webp")
    for i, p in enumerate(items):
        p["slug"] += f"-p{20410 + 3 * i}"
    clp = lambda v: f"${v:,.0f}".replace(",", ".")  # noqa: E731
    top = '<div id="__nuxt"><div><header class="sticky top-0 flex"><a href="/" class="font-bold">Quillay</a><nav><a href="/productos">Productos</a><a href="/taller">El taller</a><a href="/cambios">Cambios</a></nav></header>'
    foot = '<footer class="bg-stone-900 p-8"><p>Hecho en Valparaíso, Chile</p><a href="/cambios">Cambios y devoluciones</a></footer></div></div>'
    def make(title: str, body: str, data: object, head: str = "") -> str:
        return doc(f"{title} · Quillay", body, "es-CL", top, f'{foot}<script type="application/json" id="__NUXT_DATA__" data-ssr="true">{json.dumps(flat({"data": data, "serverRendered": True}), ensure_ascii=False)}</script>', head, "mx-")
    card = lambda p: f'<a class="group block" href="/productos/{p["slug"]}"><h3 class="text-sm">{E(p["title"])}</h3><p class="font-medium">{clp(p["price"])}</p></a>'  # noqa: E731
    for i, p in enumerate(items):
        photo, near = f"/_ipx/w_900/fotos/{p['image']}", neighbours(items, i)
        record = {"id": 20410 + 3 * i, "nombre": p["title"], "codigo": p["style_ref"], "categoria": {"nombre": p["category"]}, "moneda": "CLP", "precio": int(p["price"]), "precioNormal": int(p["price_original"]) if p["price_original"] else None,
                  "stock": 0 if not p["available"] else 3 + i % 8, "colores": p["colors"], "tallas": p["sizes"], "material": p["raw"], "imagenes": [photo]}
        cost = (f'<span class="text-2xl text-red-700">{clp(p["price"])}</span><span class="line-through text-stone-400">{clp(p["price_original"])}</span>' if p["price_original"] else f'<span class="text-2xl">{clp(p["price"])}</span>')
        colors = "".join(f'<button type="button" class="rounded-full h-8 w-8" aria-label="{c}" title="{c}"></button>' for c in p["colors"])
        sizes = f'<fieldset><legend>Tamaño</legend>{"".join(f"<button type=button class=border>{s}</button>" for s in p["sizes"])}</fieldset>' if p["sizes"] else ""
        body = (f'<main class="mx-auto max-w-6xl"><p class="text-xs"><a href="/">Inicio</a> / <span>{p["category"]}</span></p><div class="grid grid-cols-2"><img src="{photo}" alt="{E(p["title"])}"><div><h1 class="text-3xl">{E(p["title"])}</h1><div class="flex gap-2">{cost}</div>'
                f'<p class="text-xs">6 cuotas de {clp(p["price"] // 6)} sin interés</p><fieldset><legend>Color</legend>{colors}</fieldset>{sizes}<button class="w-full"{"" if p["available"] else " disabled"}>{"Agregar al carro" if p["available"] else "Agotado"}</button>'
                f'<div class="prose"><p>Material</p><p>{E(p["raw"])}</p><p>Código {p["style_ref"]}</p><p>Garantía de 2 años en costuras.</p></div></div></div><section><h2>También te puede gustar</h2>{"".join(card(q) for q in near)}</section></main>')
        pages[f"/productos/{p['slug']}"] = make(p["title"], body, {"producto": record, "relacionados": [{"nombre": q["title"], "precio": int(q["price"])} for q in near]}, '<meta property="product:price:currency" content="CLP">')
    for n in range(1, (len(items) - 1) // 12 + 2):
        part = items[(n - 1) * 12:n * 12]
        more = f'<a class="btn mx-auto" href="?page={n + 1}">Ver más productos</a>' if n * 12 < len(items) else ""
        pages[f"/productos?page={n}"] = make("Productos", f'<main><h1>Productos</h1><p>{min(n * 12, len(items))} de {len(items)}</p><div class="grid grid-cols-4">{"".join(card(p) for p in part)}</div>{more}</main>', {"total": len(items), "pagina": n})
    pages["/productos"] = pages["/productos?page=1"]
    pages["/"] = make("Mochilas y bolsos", '<main><h1>Para la micro y para el cerro</h1><a href="/productos">Ver todo</a></main>', {"aviso": "Despacho gratis sobre $50.000"})
    pages["/taller"], pages["/cambios"] = make("El taller", "<main><p>Somos seis personas y nueve máquinas.</p></main>", {}), make("Cambios", "<main><p>Tienes 30 días para cambiar tu compra.</p></main>", {})
    return Store("quillay", host, "/", "holdout", items, pages)


def f6() -> Store:
    rng, host, rows, pages = random.Random("dips"), "dipwatch.example", [], {}
    regions = {"South": ["Clare", "Cork", "Kerry"], "East": ["Louth", "Wexford", "Wicklow"], "West": ["Galway", "Mayo", "Sligo"], "North": ["Antrim", "Donegal", "Down"]}
    first, second = "Carrig Bally Inish Kil Dun Tra Knock Ross".split(), "more beg nagown lee fadda keel moyle".split()
    names = [a + b + rng.choice([" Strand", " Cove", " Pier", " Lough"]) for a in first for b in second]
    rng.shuffle(names)
    top = '<header><strong>Dipwatch</strong> <nav><a href="/">Bathing spots</a> <a href="/about/">About the tests</a></nav></header>'
    foot = '<footer>Samples are taken by volunteers. <a href="/about/">How we test</a></footer>'
    link = lambda r: "/" if r == "South" else f"/{r.lower()}/"  # noqa: E731
    for region, counties in regions.items():
        body = ""
        for county in counties:
            body += f"<h2>{county}</h2>"
            for _ in range(rng.choice([3, 4, 5])):
                r = {"name": names.pop(), "county": county, "water_quality": rng.choice(["Excellent", "Good", "Good", "Sufficient", "Poor"]), "temperature": f"{rng.randrange(80, 170) / 10} °C" if len(rows) % 8 != 5 else "",
                     "lifeguard": rng.choice(["Daily in summer", "Weekends only", "No lifeguard"])}
                rows.append(r)
                warm = f'<p>Water last measured at <span>{r["temperature"]}</span></p>' if r["temperature"] else ""
                body += f'<details class="spot"><summary>{r["name"]} <mark class="q q-{r["water_quality"].lower()}">{r["water_quality"]}</mark></summary>{warm}<p>Lifeguard: {r["lifeguard"]}</p><p>Parking: {rng.randrange(5, 60)} spaces</p></details>'
        tabs = "".join(f'<li>{r}</li>' if r == region else f'<li><a href="{link(r)}">{r}</a></li>' for r in regions)
        pages[link(region)] = doc(f"Bathing spots: {region}", f'<ul class="tabs">{tabs}</ul><main><h1>Bathing spots in the {region.lower()}</h1>{body}</main><aside><h2>Before you swim</h2><p>Never swim alone. Water under 10 °C is dangerous.</p></aside>', "en-IE", top, foot)
    pages["/about/"] = doc("About", "<main><p>Results are Excellent, Good, Sufficient or Poor.</p></main>", "en-IE", top, foot)
    return Store("dipwatch", host, "/", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="bathing spot")


def f7() -> Store:
    rng, host, rows, pages = random.Random("grants"), "smallgrantsfinder.example", [], {}
    funders = ["Ashdown Trust", "Harrow Lane Foundation", "Merrow & Sons Charity", "The Tolland Fund", "Weirside Council"]
    names = [f"{a} {b}" for a in ["Village Hall", "Youth Music", "Green Spaces", "Community Kitchen", "Local History", "First Steps", "Repair Café", "Winter Warmth"] for b in ["Fund", "Award", "Small Grants", "Start-up Grant", "Bursary", "Match Fund"]]
    rng.shuffle(names)
    for i, name in enumerate(names[:46]):
        high = rng.randrange(2, 30) * 500
        rows.append({"name": name, "funder": rng.choice(funders), "amount": f"Up to £{high:,}" if i % 3 else f"£250 to £{high:,}", "deadline": f"{rng.randrange(1, 29)} {rng.choice(['February', 'March', 'April', 'May'])} 2027" if i % 7 != 3 else "",
                     "who_can_apply": rng.choice(["Registered charities", "Any community group", "Schools and colleges", "Individuals aged 16 to 25"])})
    top = '<header class="wp-block-template-part"><p class="wp-block-site-title"><a href="/">Small Grants Finder</a></p><ul class="wp-block-navigation"><li><a href="/grants/">Grants</a></li><li><a href="/tips/">Writing tips</a></li></ul></header>'
    foot = '<footer class="wp-block-template-part"><p>We list grants, we don’t award them.</p></footer><div id="cookie-notice">We use cookies. <a href="/privacy/">Privacy</a> <button>Ok</button></div>'
    make = lambda t, b: doc(f"{t} – Small Grants Finder", b, "en-GB", top, foot, '<meta name="generator" content="WordPress 6.8">', "wp-elements-")  # noqa: E731
    for i, r in enumerate(rows):
        facts = [("Funder", r["funder"]), ("Amount", r["amount"]), ("Deadline", r["deadline"]), ("Who can apply", r["who_can_apply"])]
        if i % 2:
            facts = [facts[3], facts[1], facts[0], facts[2]]
        lines = "<br>\n".join(f"<strong>{k}:</strong> {E(v)}" for k, v in facts if v)
        near = "".join(f'<li><a href="/grants/{slugify(q["name"])}/">{E(q["name"])}</a> <em>{q["amount"]}</em></li>' for q in neighbours(rows, i))
        pages[f"/grants/{slugify(r['name'])}/"] = make(r["name"], f'<main><h1 class="wp-block-post-title">{E(r["name"])}</h1><div class="entry-content"><p>This grant helps small projects get going. Last year {rng.randrange(8, 70)} projects were helped.</p>\n<p>{lines}</p>\n'
                                                      f'<h2>How to apply</h2><p>Fill in the form and add two quotes for anything over £500.</p></div><h2>More grants</h2><ul>{near}</ul></main>')
    for n in range(1, 6):
        posts = "".join(f'<li class="wp-block-post"><h2><a href="/grants/{slugify(r["name"])}/">{E(r["name"])}</a></h2><p>{E(r["funder"])}</p></li>' for r in rows[(n - 1) * 10:n * 10])
        nxt = f'<a class="wp-block-query-pagination-next" href="/grants/page/{n + 1}/">Older entries</a>' if n < 5 else ""
        pages["/grants/" if n == 1 else f"/grants/page/{n}/"] = make("Grants", f'<main><h1>Grants</h1><ul class="wp-block-post-template">{posts}</ul><nav>{nxt}</nav></main>')
    pages["/"] = make("Home", '<main><h1>Find money for a good idea</h1><a class="wp-block-button__link" href="/grants/">Browse grants</a></main>')
    pages["/tips/"], pages["/privacy/"] = make("Tips", "<main><p>Say what changes, and for whom.</p></main>"), make("Privacy", "<main><p>We count visits.</p></main>")
    return Store("smallgrants", host, "/", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="grant")


def f8() -> Store:
    rng, host, rows, pages = random.Random("ponti"), "wikivalsorda.example", [], {}
    names = [f"Ponte {x}" for x in ("Alto|Basso|Coperto|Vecchio|Nuovo|San Rocco|San Biagio|Santa Lucia|dei Frati|dei Mugnai|del Lupo|del Maglio|della Guardia|della Lana|della Posta|delle Erbe|delle Sorelle|Gobbo|Grande|Lungo|Morto|Romano|Rosso|Storto|Verde").split("|")]
    names.sort(key=str.casefold)
    for i, name in enumerate(names):
        rows.append({"name": name, "river": rng.choice(["Sorda", "Rio Nero", "Lavina", "Torrente Alba"]), "year_built": str(rng.randrange(1290, 1930)), "length": f"{rng.randrange(9, 140)} m" if i % 9 != 4 else "",
                     "material": rng.choice(["Pietra", "Legno", "Mattoni", "Ghisa"])})
    cat = "Categoria:Ponti_della_Valsorda"
    wiki = lambda t: "/wiki/" + t.replace(" ", "_")  # noqa: E731
    top = f'<div id="mw-page-base"></div><div id="mw-navigation"><ul><li><a href="/wiki/Pagina_principale">Pagina principale</a></li><li><a href="/wiki/{cat}">Ponti</a></li><li><a href="/wiki/Aiuto">Aiuto</a></li></ul></div>'
    foot = '<div id="footer"><ul><li>Testo disponibile con licenza libera.</li><li><a href="/wiki/Aiuto">Informazioni</a></li></ul></div>'
    make = lambda t, b: doc(f"{t} - WikiValsorda", f'<div id="content" class="mw-body"><h1 id="firstHeading" class="firstHeading">{E(t)}</h1><div id="mw-content-text"><div class="mw-parser-output">{b}</div></div></div>', "it", top, foot, '<meta name="generator" content="MediaWiki 1.43.0">', "mw-")  # noqa: E731
    for i, r in enumerate(rows):
        facts = [("Attraversa", r["river"]), ("Anno di costruzione", r["year_built"]), ("Lunghezza", r["length"]), ("Materiale", r["material"])]
        box = f'<table class="infobox"><tbody><tr><th colspan="2">{E(r["name"])}</th></tr><tr><td colspan="2"><img src="/images/{r["name"].replace(" ", "_")}.jpg"></td></tr>' + "".join(f"<tr><th>{k}</th><td>{E(v)}</td></tr>" for k, v in facts if v) + "</tbody></table>"
        nav = " · ".join(f'<a href="{wiki(q["name"])}">{q["name"]}</a>' for q in rows if q is not r)
        edit = f'<span class="mw-editsection">[<a href="/index.php?title={r["name"].replace(" ", "_")}&amp;action=edit">modifica</a>]</span>'
        pages[wiki(r["name"])] = make(r["name"], f'{box}<p>Il <b>{E(r["name"])}</b> è un ponte della Valsorda.<sup class="reference"><a href="#cite_note-1">[1]</a></sup></p><h2>Storia {edit}</h2><p>Fu restaurato nel {rng.randrange(1950, 2015)}.</p>'
                                      f'<h2>Note {edit}</h2><ol><li id="cite_note-1">Archivio comunale, busta {i + 12}.</li></ol><table class="navbox"><tr><th>Ponti della Valsorda</th><td>{nav}</td></tr></table><div id="catlinks">Categoria: <a href="/wiki/{cat}">Ponti della Valsorda</a></div>')
    entry = lambda r: f'<li><a href="{wiki(r["name"])}">{r["name"]}</a></li>'  # noqa: E731
    def groups(some: list) -> str:
        initials = sorted({r["name"][6].upper() for r in some})
        return "".join(f'<div class="mw-category-group"><h3>{x}</h3><ul>{"".join(entry(r) for r in some if r["name"][6].upper() == x)}</ul></div>' for x in initials)
    follow = f"/index.php?title={cat}&pagefrom=" + rows[15]["name"].replace(" ", "_")
    pages[f"/wiki/{cat}"] = make("Categoria:Ponti della Valsorda", f'<p>Questa categoria contiene 25 pagine.</p>(pagina precedente) (<a href="{E(follow)}">pagina successiva</a>){groups(rows[:15])}')
    pages[follow] = make("Categoria:Ponti della Valsorda", f'<p>Questa categoria contiene 25 pagine.</p>(<a href="/wiki/{cat}">pagina precedente</a>) (pagina successiva){groups(rows[15:])}')
    pages["/wiki/Pagina_principale"] = pages["/"] = make("Pagina principale", f'<p>Benvenuti. Vedi i <a href="/wiki/{cat}">ponti della valle</a>.</p>')
    pages["/wiki/Aiuto"] = make("Aiuto", "<p>Tutti possono scrivere una voce.</p>")
    return Store("valsorda", host, f"/wiki/{cat}", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="bridge", robots="User-agent: *\nDisallow: /index.php?title=Speciale:\n")


def f9() -> Store:
    rng, host, rows, pages = random.Random("petitions"), "petitions-eastmarch.example", [], {}
    verbs, things = ["Reopen", "Save", "Repair", "Extend"], ["the Mill Road library", "the number 14 bus", "the riverside path", "the skate park", "the Tanner Street crossing", "the Saturday market toilets", "the outdoor pool", "the old signal box", "the school kitchen", "the allotment gate", "the seafront lights", "the bandstand"]
    titles = [f"{v} {t}" for v in verbs for t in things]
    rng.shuffle(titles)
    for i, t in enumerate(titles):
        rows.append({"title": t, "started_by": f"{rng.choice(['Ines', 'Tom', 'Priya', 'Callum', 'Rosa', 'Owen'])} {rng.choice(['Hartnell', 'Okoro', 'Pell', 'Lindqvist', 'Marsh'])}" if i % 10 != 6 else "",
                     "signatures": f"{rng.choice([rng.randrange(12, 900), rng.randrange(1000, 9800)]):,}", "status": rng.choice(["Open", "Open", "Closed", "Answered by the council"]), "opened": f"{rng.randrange(1, 29)} {rng.choice(['June', 'July', 'August', 'September'])} 2026"})
    top = '<div class="region region-header"><a href="/" rel="home">Eastmarch Council</a><nav><ul class="menu"><li><a href="/petitions">Petitions</a></li><li><a href="/petition-rules">Rules</a></li></ul></nav></div>'
    foot = '<footer class="region region-footer"><p>Eastmarch Council, Guildhall Square</p><a href="/petition-rules">Petition rules</a></footer>'
    make = lambda t, b: doc(f"{t} | Eastmarch Council", f'<div class="layout-container">{b}</div>', "en", top, foot, '<meta name="Generator" content="Drupal 10">', "layout-")  # noqa: E731
    field = lambda n, k, v: f'<div class="field field--name-field-{n} field--label-inline"><div class="field__label">{k}</div><div class="field__item">{E(v)}</div></div>' if v else ""  # noqa: E731
    top3 = sorted(rows, key=lambda r: -int(r["signatures"].replace(",", "")))[:3]
    popular = '<div class="block block-views"><h2>Most signed</h2>' + "".join(f'<div class="views-row"><a href="/petitions/{slugify(q["title"])}">{q["title"]}</a> <span>{q["signatures"]} signatures</span></div>' for q in top3) + "</div>"
    for r in rows:
        goal = f"{(int(r['signatures'].replace(',', '')) // 1000 + 1) * 1000:,}"
        pages[f"/petitions/{slugify(r['title'])}"] = make(r["title"], f'<main><h1 class="page-title"><span class="field field--name-title">{r["title"]}</span></h1><article class="node node--type-petition">{field("creator", "Started by", r["started_by"])}{field("opened", "Opened", r["opened"])}'
                                                         f'{field("count", "Signatures", r["signatures"])}{field("goal", "Goal", goal)}{field("state", "Status", r["status"])}<div class="field field--name-body"><p>We ask the council to act before next spring.</p></div></article></main><aside>{popular}</aside>')
    for n in range(4):
        teasers = "".join(f'<div class="views-row"><h3><a href="/petitions/{slugify(r["title"])}">{r["title"]}</a></h3></div>' for r in rows[n * 12:n * 12 + 12])
        nxt = f'<li class="pager__item pager__item--next"><a href="?page={n + 1}" title="Go to next page" rel="next"><span class="visually-hidden">Next page</span><span aria-hidden="true">››</span></a></li>' if n < 3 else ""
        pages[f"/petitions?page={n}"] = make("Petitions", f'<main><h1>Petitions</h1><div class="view-content">{teasers}</div><ul class="pager__items">{nxt}</ul></main><aside>{popular}</aside>')
    pages["/petitions"] = pages["/petitions?page=0"]
    pages["/"], pages["/petition-rules"] = make("Home", '<main><h1>Welcome</h1><a href="/petitions">Sign a petition</a></main>'), make("Rules", "<main><p>A petition with 5,000 signatures is debated.</p></main>")
    return Store("eastmarch", host, "/petitions", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="petition")


def f10() -> Store:
    host, old = "burrowandbeam.example", woo_items("burrow", 44)
    base, items, pages = f"http://{host}", moved_prices(old), {}
    top = '<header data-section="header"><a href="/">Burrow &amp; Beam</a><nav aria-label="Main"><a href="/shop/">Shop</a><a href="/journal/">Journal</a></nav></header>'
    foot = '<footer data-section="footer"><p>Burrow &amp; Beam, Ludlow. Free UK delivery over £75.</p></footer><dialog class="consent"><p>Cookies help us improve this shop.</p><button>Fine</button></dialog>'
    make = lambda t, b, h="": doc(f"{t} | Burrow & Beam", b, "en-GB", top, foot, h, "bb-")  # noqa: E731
    def cost(v: float) -> str:
        whole, cents = f"{v:,.2f}".split(".")
        return f'<span class="amt"><span class="amt__cur">£</span><span class="amt__int">{whole}</span><span class="amt__dec">.{cents}</span></span>'
    card = lambda p: f'<li class="tile"><a href="/product/{p["slug"]}/">{E(p["title"])}</a>{cost(p["price"])}</li>'  # noqa: E731
    for i, p in enumerate(items):
        now = f'<p class="cost cost--now"><span class="visually-hidden">Sale price</span>{cost(p["price"])}</p><p class="cost cost--before"><span class="visually-hidden">Regular price</span>{cost(p["price_original"])}</p>' if p["price_original"] else f'<p class="cost">{cost(p["price"])}</p>'
        pick = lambda n, label, values: f'<fieldset><legend>{label}</legend>{"".join(f"<input type=radio name={n} id={n}{k} value={chr(34)}{v}{chr(34)}><label for={n}{k}>{v}</label>" for k, v in enumerate(values))}</fieldset>'  # noqa: E731
        pad = "<p>Cushion pad: 100% feather</p>" if p["category"] == "Cushions" else ""
        buy = "<button>Add to basket</button>" if p["available"] else "<button disabled>Out of stock</button>"
        photo = f"{base}/wp-content/uploads/{p['image']}"
        pages[f"/product/{p['slug']}/"] = make(p["title"], (
            f'<nav aria-label="Breadcrumb"><a href="/">Home</a><a href="/shop/">{p["category"]}</a><span aria-current="page">{E(p["title"])}</span></nav><main><figure><img src="{photo}" alt="{E(p["title"])}"></figure><h1>{E(p["title"])}</h1>{now}{pick("tone", "Colour", p["colors"])}{pick("dim", "Size", p["sizes"])}{buy}'
            f'<details><summary>Materials and care</summary><p>Fabric: {E(p["raw"])}</p>{pad}<p>Cool wash, dry flat.</p></details><details><summary>Good to know</summary><p>Model {p["style_ref"]}</p><p>Leaves our workshop in 2 days.</p></details></main>'
            f'<section aria-label="Pairs well with"><ul>{"".join(card(q) for q in neighbours(items, i))}</ul></section>'), f'<meta property="og:image" content="{photo}"><meta property="product:price:currency" content="GBP">')
    for n in range(1, (len(items) - 1) // 12 + 2):
        nxt = f'<a class="next" href="/shop/?pg={n + 1}">Next page</a>' if n * 12 < len(items) else ""
        pages[f"/shop/?pg={n}"] = make("Shop", f'<main><h1>Shop</h1><p>{len(items)} pieces</p><ul class="tiles">{"".join(card(p) for p in items[(n - 1) * 12:n * 12])}</ul>{nxt}</main>')
    pages["/shop/"] = pages["/shop/?pg=1"]
    pages["/"], pages["/journal/"] = make("Home", '<main><h1>Softer rooms</h1><a href="/shop/">Shop everything</a></main>'), make("Journal", "<main><p>How to wash a wool rug.</p></main>")
    pages["/sitemap.xml"] = index([f"{base}/sitemap-pages.xml", f"{base}/sitemap-shop.xml"])
    pages["/sitemap-pages.xml"], pages["/sitemap-shop.xml"] = sitemap([f"{base}/journal/"]), sitemap([f"{base}/product/{p['slug']}/" for p in items])
    return Store("burrowbeam", host, "/", "holdout", items, pages, robots=f"User-agent: *\nDisallow: /basket/\nSitemap: {base}/sitemap.xml\n", kind="repair", old_parser=WOO_PARSER, old_truth=old,
                 correction={"slug": old[4]["slug"], "field": "composition", "value": old[4]["raw"], "why": "the cushion pad was read as the fabric"},
                 notes="Reads the product table; the cushion pad row is not the fabric.")


BUILDERS = [f1, f2, f3, f4, f5, f6, f7, f8, f9, f10]
