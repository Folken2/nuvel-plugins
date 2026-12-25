"""Ten made-up websites the scraper has not been tuned on: five shops, four sites that sell nothing, one redesign.

Written blind, from the format in stores.py alone. Once their results have been used to change the
scraper they are no longer a holdout: move them to an opened file and write new ones.
"""

from __future__ import annotations

import json
import random
import re
import unicodedata
from collections.abc import Callable

from stores import WOO_PARSER, E, Store, index, money, moved_prices, sitemap, woo_items

Draw = Callable[..., str]


# --- helpers ---------------------------------------------------------------

def plain(text: str) -> str:
    """An address-safe form of a name."""
    flat = unicodedata.normalize("NFKD", text.replace("ı", "i")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", flat.lower()).strip("-")


def whole(value: float, sep: str) -> str:
    return f"{round(value):,}".replace(",", sep)


def goods(seed: str, kinds: list[tuple[str, str, list[str]]], words: str, palette: list[str], materials: list[tuple[str, dict | None]], currency: str,
          low: int, high: int, step: int, ref: str, end: float = 0.0, title: str = "{word} {noun}") -> list[dict]:
    """One product for each word and kind (category, noun, sizes). A few have no material or no model number."""
    rng, out = random.Random(seed), []
    for i, (word, (category, noun, sizes)) in enumerate((w, k) for w in words.split() for k in kinds):
        name = title.format(word=word, noun=noun)
        full = rng.randrange(low, high, step)
        now = round(full * rng.choice([0.6, 0.7, 0.8]) / step) * step if rng.random() < 0.3 else full
        raw, fibres = ("", None) if i % 17 == 9 else rng.choice(materials)
        slug = plain(name) or ref.format(1040 + 7 * i).lower()
        out.append({"slug": slug, "title": name, "category": category, "currency": currency, "price": round(now - end, 2), "price_original": round(full - end, 2) if now < full else None,
                    "colors": rng.sample(palette, rng.randint(1, 3)), "sizes": list(sizes), "available": rng.random() > 0.12, "raw": raw, "fibres": fibres,
                    "style_ref": None if i % 19 == 6 else ref.format(1040 + 7 * i), "image": f"{slug}-01.jpg"})
    return out


def shell(name: str, lang: str, nav: dict[str, str], cookie: str, about: str, foot: str, menu: str = "ul") -> tuple[Draw, dict[str, str | bytes]]:
    """The frame every page of a site shares, and its information pages."""
    css = "<style>" + "".join(f".c{i}{{padding:{i % 9}px;order:{i}}}" for i in range(90)) + "</style>"
    if menu == "ul":
        top = '<nav><ul class="menu">' + "".join(f'<li><a href="{h}">{E(t)}</a></li>' for h, t in nav.items()) + "</ul></nav>"
    else:
        top = '<div class="topbar">' + " ".join(f'<a class="topbar-link" href="{h}"><span>{E(t)}</span></a>' for h, t in nav.items()) + "</div>"
    bottom = "".join(f'<a href="{h}">{E(t)}</a> ' for h, t in list(nav.items())[-3:])

    def draw(title: str, body: str, head: str = "") -> str:
        return (f'<!DOCTYPE html>\n<html lang="{lang}">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>{E(title)} | {E(name)}</title>\n{css}{head}\n</head>\n'
                f'<body>\n<header><a class="logo" href="/"><img src="/static/logo.svg" alt="{E(name)}"></a>{top}</header>\n{body}\n'
                f'<footer>{bottom}<p>{E(foot)}</p></footer>\n<div class="cookie-bar" role="dialog"><p>{E(cookie)}</p><button>OK</button></div>\n</body>\n</html>')

    return draw, {h: draw(t, f"<main><h1>{E(t)}</h1><p>{E(about)}</p></main>") for h, t in nav.items()}


def near(items: list[dict], i: int, *steps: int) -> list[dict]:
    return [items[(i + s) % len(items)] for s in steps]


# --- shops -----------------------------------------------------------------

def yunkapi() -> Store:
    host, beden, tek = "yunkapi.example", ["S", "M", "L", "XL"], ["Standart"]
    items = goods("yunkapi", [("Kazaklar", "Kazak", beden), ("Hırkalar", "Hırka", beden), ("Atkılar", "Atkı", tek)], "Bulut Defne Rüzgar Toprak Sahil Yaprak Çınar Kuzey Güneş Deniz Pamukkale Yayla Kumsal Orman Nehir Kar",
                  ["Bej", "Lacivert", "Haki", "Bordo", "Siyah"], [("%100 Yün", {"yün": 100}), ("%70 Pamuk %30 Akrilik", {"pamuk": 70, "akrilik": 30}), ("Dış: %55 Yün %45 Polyamid, Astar: %100 Polyester", {"yün": 55, "polyamid": 45})],
                  "TRY", 450, 3200, 50, "YK-{}", 0.1)
    draw, pages = shell("Yün Kapı", "tr", {"/triko": "Tüm Ürünler", "/hakkimizda": "Hakkımızda", "/kargo-ve-iade": "Kargo ve İade", "/iletisim": "Bize Ulaşın"},
                        "Size daha iyi hizmet verebilmek için çerez kullanıyoruz.", "750 TL üzeri siparişlerde kargo ücretsizdir. Ürünleri 14 gün içinde iade edebilirsiniz.", "© 2026 Yün Kapı. Tüm hakları saklıdır.")
    rng = random.Random("stok")

    def cost(p: dict) -> str:
        old = f'<span class="discountedOld">{money(p["price_original"])} TL</span>' if p["price_original"] else ""
        return f'<div class="productPrice">{old}<span class="currentPrice">{money(p["price"])} TL</span></div>'

    def card(p: dict) -> str:
        return f'<div class="productItem"><a href="/urun/{p["slug"]}" title="{E(p["title"])}"><img data-src="/resim/k/{p["image"]}" alt=""><div class="productName">{E(p["title"])}</div></a>{cost(p)}</div>'

    for i, p in enumerate(items):
        variants = [{"renk": c, "beden": s, "stokAdedi": rng.randrange(0, 9) if p["available"] else 0} for c in p["colors"] for s in p["sizes"]]
        if p["available"]:
            variants[0]["stokAdedi"] = 3
        model = {"productId": 88000 + i, "productName": p["title"], "stockCode": p["style_ref"], "category": p["category"], "currency": "TRY", "vatRate": 10, "productPrice": p["price"], "variants": variants}
        renk = "".join(f'<a class="renkKutu" title="{c}"><i></i>{c}</a>' for c in p["colors"])
        olcu = "".join(f'<span class="bedenKutu{"" if any(v["stokAdedi"] for v in variants if v["beden"] == s) else " tukendi"}">{s}</span>' for s in p["sizes"])
        buy = '<button class="sepeteEkle">Sepete Ekle</button>' if p["available"] else '<div class="tukendiUyari">Tükendi</div><button>Gelince Haber Ver</button>'
        code = f'<div class="stokKodu">Stok Kodu: <span>{p["style_ref"]}</span></div>' if p["style_ref"] else ""
        fabric = f"<li>Kumaş: {p['raw']}</li>" if p["raw"] else ""
        pages[f"/urun/{p['slug']}"] = draw(p["title"], (
            f'<div class="breadcrumb"><a href="/">Ana Sayfa</a> / <a href="/triko">Triko</a> / <a href="/triko">{p["category"]}</a></div><div class="urunDetay"><div class="galeri"><img src="/resim/b/{p["image"]}">'
            f'<img src="/resim/b/{p["slug"]}-02.jpg"></div><h1>{E(p["title"])}</h1>{code}{cost(p)}<div class="secenek"><b>Renk</b>{renk}</div><div class="secenek"><b>Beden</b>{olcu}</div>{buy}'
            f'<div class="aciklama"><h3>Ürün Özellikleri</h3><ul>{fabric}<li>Elde yıkayınız</li><li>Mankenin boyu 178 cm</li></ul></div></div>'
            f'<div class="benzer"><h3>Benzer Ürünler</h3>{"".join(card(q) for q in near(items, i, 3, 10, 21))}</div>'),
            f'<script>var productDetailModel = {json.dumps(model, ensure_ascii=False)};</script>')
    last = (len(items) - 1) // 16 + 1
    for n in range(1, last + 1):
        pager = "".join(f'<a href="/triko?sayfa={k}"{" class=active" if k == n else ""}>{k}</a>' for k in range(1, last + 1))
        pages[f"/triko?sayfa={n}"] = draw("Triko", f'<h1>Triko</h1><p>Toplam {len(items)} ürün</p><div class="urunListe">{"".join(card(p) for p in items[(n - 1) * 16:n * 16])}</div><div class="sayfalama">{pager}</div>')
    pages["/triko"] = pages["/triko?sayfa=1"]
    pages["/"] = draw("Ana Sayfa", '<div class="slider"><h2>Kış koleksiyonu geldi</h2><a href="/triko">Keşfet</a></div>')
    return Store("yunkapi", host, "/triko", "holdout", items, pages)


def korongos() -> Store:
    host = "korongos-muhely.example"
    items = goods("korongos", [("Bögrék", "bögre", ["2 dl", "3 dl", "5 dl"]), ("Tálak", "tál", ["18 cm", "24 cm"]), ("Kancsók", "kancsó", ["1 l", "1,5 l"]), ("Vázák", "váza", ["20 cm"])],
                  "Balaton Bükk Mátra Tisza Őrség Zemplén Mecsek Hortobágy Bakony Kiskunság Cserhát Vértes Pilis", ["Fehér", "Kékeszöld", "Mustár", "Szürke"],
                  [("samottos agyag", None), ("kőagyag, ólommentes máz", None), ("porcelán", None)], "HUF", 2900, 38000, 100, "KM{}", 10)
    draw, pages = shell("Korongos Műhely", "hu", {"/kinalat": "Kínálat", "/muhely": "A műhely", "/szallitas": "Szállítás és fizetés", "/kapcsolat": "Kapcsolat"},
                        "Az oldal sütiket használ a jobb élmény érdekében.", "Csomagjainkat futárral küldjük, a szállítás díja 1 990 Ft.", "Korongos Műhely © 2026", "div")
    ft = lambda v: whole(v, "\u00a0") + " Ft"  # noqa: E731
    for i, p in enumerate(items):
        price = (f'<div class="ar-regi">Eredeti ár: <s>{ft(p["price_original"])}</s></div><div class="ar-akcios">Akciós ár: <strong>{ft(p["price"])}</strong></div>'
                 f'<div class="ar-30">Az elmúlt 30 nap legalacsonyabb ára: {ft(p["price"] + 100)}</div>') if p["price_original"] else f'<div class="ar">Ár: <strong>{ft(p["price"])}</strong></div>'
        rows = [("Cikkszám", p["style_ref"]), ("Anyag", p["raw"]), ("Választható színek", ", ".join(p["colors"])), ("Választható méretek", " / ".join(p["sizes"])), ("Mosogatógépben mosható", "igen")]
        table = "".join(f'<tr><td class="param">{k}</td><td>{E(v)}</td></tr>' for k, v in rows if v)
        stock = '<span class="zold">Raktáron</span>' if p["available"] else '<span class="piros">Elfogyott</span>'
        more = "".join(f'<li><a href="/termek/{q["slug"]}">{E(q["title"])}</a><br><strong>{ft(q["price"])}</strong></li>' for q in near(items, i, 1, 14))
        pages[f"/termek/{p['slug']}"] = draw(p["title"], (
            f'<div id="morzsa"><a href="/">Főoldal</a> &raquo; <a href="/kinalat">{p["category"]}</a> &raquo; {E(p["title"])}</div><div id="termek"><h1>{E(p["title"])}</h1><img id="fokep" src="/kepek/{p["image"]}" alt="{E(p["title"])}">'
            f'{price}<p>Elérhetőség: {stock}</p><p>Kézzel korongozott darab, apró eltérések előfordulhatnak.</p><table class="parameterek">{table}</table></div><div id="ajanlott"><h2>Ezek is érdekelhetnek</h2><ul>{more}</ul></div>'),
            f'<meta property="og:image" content="http://{host}/kepek/{p["image"]}"><meta property="product:price:currency" content="HUF">')
    last = (len(items) - 1) // 10 + 1
    for n in range(1, last + 1):
        rows_html = "".join(f'<tr><td><a href="/termek/{p["slug"]}"><img src="/kepek/kicsi/{p["image"]}"></a></td><td><a href="/termek/{p["slug"]}">{E(p["title"])}</a></td><td>{ft(p["price"])}</td></tr>' for p in items[(n - 1) * 10:n * 10])
        nav = (f'<a href="/kinalat/{n - 1}-oldal">« Előző</a> ' if n > 1 else "") + f"{n}. oldal, összesen {last}" + (f' <a href="/kinalat/{n + 1}-oldal">Következő »</a>' if n < last else "")
        pages[f"/kinalat/{n}-oldal"] = draw("Kínálat", f'<h1>Kínálat</h1><table class="lista">{rows_html}</table><p class="lapozo">{nav}</p>')
    pages["/kinalat"] = pages["/kinalat/1-oldal"]
    pages["/"] = draw("Főoldal", '<h1>Kerámia a kemencéből</h1><p><a href="/kinalat">Nézze meg a kínálatot</a></p>')
    return Store("korongos", host, "/kinalat", "holdout", items, pages)


def neemthread() -> Store:
    host, sizes = "neemandthread.example", ["XS", "S", "M", "L", "XL"]
    base = f"http://{host}"
    items = goods("neem", [("Kurtas", "Kurta", sizes), ("Dresses", "Dress", sizes), ("Dupattas", "Dupatta", ["Free Size"])], "Amaltas Bela Champa Devi Gulmohar Indu Juhi Kamal Leela Mogra Nargis Palash Rohini Sarus Tara Usha Vanya",
                  ["Indigo", "Madder Red", "Turmeric", "Off White", "Leaf Green"], [("100% Cotton", {"cotton": 100}), ("Shell: 60% Silk, 40% Cotton; Lining: 100% Cotton", {"silk": 60, "cotton": 40}), ("85% Linen, 15% Viscose", {"linen": 85, "viscose": 15})],
                  "INR", 1200, 14900, 100, "NT/{}", 1)
    draw, pages = shell("Neem & Thread", "en-IN", {"/shop/kurtas/": "Kurtas", "/shop/dresses/": "Dresses", "/shop/dupattas/": "Dupattas", "/our-weavers/": "Our Weavers", "/returns/": "Returns", "/contact/": "Contact"},
                        "We use cookies to remember your bag. By browsing you agree to this.", "Free shipping within India on orders above ₹2,999. Returns are accepted within 10 days.", "Neem & Thread, handloom since 2011. All prices include GST.")
    rng, path = random.Random("bags"), lambda p: f"/shop/{plain(p['category'])}/{p['slug']}/"
    rupees = lambda v: "₹" + whole(v, ",")  # noqa: E731
    for i, p in enumerate(items):
        pairs = [(c, s) for c in p["colors"] for s in p["sizes"]]
        live = [p["available"] and (k == 0 or rng.random() > 0.2) for k in range(len(pairs))]
        group = {"@context": "https://schema.org/", "@type": "ProductGroup", "name": p["title"], "url": base + path(p), "brand": {"@type": "Brand", "name": "Neem & Thread"}, "variesBy": ["https://schema.org/color", "https://schema.org/size"],
                 "hasVariant": [{"@type": "Product", "name": f"{p['title']} - {c} / {s}", "color": c, "size": s, "image": f"{base}/media/catalog/{p['image']}",
                                 "offers": {"@type": "Offer", "price": p["price"], "priceCurrency": "INR", "availability": f"https://schema.org/{'InStock' if ok else 'OutOfStock'}"}} for (c, s), ok in zip(pairs, live)]}
        if p["style_ref"]:
            group["productGroupID"] = p["style_ref"]
        mrp = f'<span class="price__mrp">MRP <s>{rupees(p["price_original"])}</s></span> <span class="price__off">{round(100 - 100 * p["price"] / p["price_original"])}% off</span>' if p["price_original"] else ""
        fabric = f"<details open><summary>Fabric &amp; Care</summary><p>{E(p['raw'])}</p><p>Dry clean for the first wash.</p></details>" if p["raw"] else "<details open><summary>Fabric &amp; Care</summary><p>Dry clean for the first wash.</p></details>"
        ref = f"<p>Style no. {p['style_ref']}</p>" if p["style_ref"] else ""
        swatches = "".join(f'<label><input type="radio" name="colour"><span>{c}</span></label>' for c in p["colors"])
        chips = "".join(f'<label><input type="radio" name="size"><span>{s}</span></label>' for s in p["sizes"])
        also = "".join(f'<article class="tile"><a href="{path(q)}">{E(q["title"])}</a><span class="price__now">{rupees(q["price"])}</span></article>' for q in near(items, i, 6, 12))
        pages[path(p)] = draw(p["title"], (
            f'<main><ol class="crumbs"><li><a href="/">Home</a></li><li><a href="/shop/{plain(p["category"])}/">{p["category"]}</a></li><li aria-current="page">{E(p["title"])}</li></ol>'
            f'<div class="pdp"><img src="/media/catalog/{p["image"]}" alt="{E(p["title"])}"><h1>{E(p["title"])}</h1><p class="price"><span class="price__now">{rupees(p["price"])}</span> {mrp}</p><p class="emi">or 3 payments of {rupees(p["price"] / 3)}</p>'
            f'<fieldset><legend>Colour</legend>{swatches}</fieldset><fieldset><legend>Size</legend>{chips}</fieldset><button{"" if p["available"] else " disabled"}>{"Add to bag" if p["available"] else "Sold out"}</button>{ref}{fabric}'
            f'<details><summary>Shipping</summary><p>Dispatched in 2 to 4 days.</p></details></div><section class="also"><h2>Pairs well with</h2>{also}</section></main>'),
            f'<meta property="og:image" content="{base}/media/catalog/{p["image"]}"><script type="application/ld+json">{json.dumps(group)}</script>')
    tile = lambda p: f'<article class="tile"><a href="{path(p)}"><img src="/media/catalog/{p["image"]}" loading="lazy" alt=""><h3>{E(p["title"])}</h3></a><span class="price__now">{rupees(p["price"])}</span></article>'  # noqa: E731
    for name in ("Kurtas", "Dresses", "Dupattas"):
        pages[f"/shop/{plain(name)}/"] = draw(name, f'<main><h1>{name}</h1><div class="tiles">{"".join(tile(p) for p in items if p["category"] == name)}</div></main>')
    pages["/"] = draw("Handloom clothing", f'<main><section class="hero"><h2>The monsoon edit</h2><p>Up to 40% off</p></section><h2>New in</h2><div class="tiles">{"".join(tile(p) for p in items[:4])}</div></main>')
    pages["/sitemap.xml"] = sitemap([base + h for h in pages if h != "/sitemap.xml"])
    return Store("neemthread", host, "/", "holdout", items, pages, robots=f"User-agent: *\nDisallow: /bag\nDisallow: /account\n\nSitemap: {base}/sitemap.xml\n")


def podgorie() -> Store:
    host, nr = "ghetepodgorie.example", ["36", "37", "38", "39", "40", "41"]
    base = f"http://{host}"
    items = goods("podgorie", [("Ghete", "Ghete", nr), ("Pantofi", "Pantofi", nr), ("Sandale", "Sandale", nr[:4])], "Bucegi Cerna Doina Făgăraș Ialomița Luncă Mureș Olt Poiana Retezat Siret Târnava Vrancea Zimbru",
                  ["Negru", "Maro", "Vișiniu", "Crem"], [("Exterior: 100% piele naturală. Căptușeală: 100% textil", {"piele naturală": 100}), ("Exterior: 60% piele întoarsă, 40% bumbac. Căptușeală: 100% piele naturală", {"piele întoarsă": 60, "bumbac": 40})],
                  "RON", 180, 1600, 10, "GP{}", 0.01, "{noun} {word}")
    draw, pages = shell("Ghete de Podgorie", "ro", {"/incaltaminte.html": "Încălțăminte", "/despre-noi": "Despre noi", "/livrare": "Livrare și retur", "/magazin": "Magazinul nostru"},
                        "Folosim cookie-uri pentru analiză și personalizare.", "Livrarea costă 19,99 lei și durează 2 zile lucrătoare.", "© Ghete de Podgorie SRL")
    lei = lambda v: money(v) + " lei"  # noqa: E731

    def box(p: dict, i: int) -> str:
        now = f'<span id="product-price-{i}" data-price-amount="{p["price"]}" data-price-type="finalPrice" class="price-wrapper"><span class="price">{lei(p["price"])}</span></span>'
        if not p["price_original"]:
            return f'<div class="price-box price-final_price">{now}</div>'
        return (f'<div class="price-box price-final_price"><span class="special-price"><span class="price-label">Preț special</span>{now}</span><span class="old-price"><span class="price-label">Preț întreg</span>'
                f'<span id="old-price-{i}" data-price-amount="{p["price_original"]}" data-price-type="oldPrice" class="price-wrapper"><span class="price">{lei(p["price_original"])}</span></span></span></div>')

    def tile(p: dict) -> str:
        i = items.index(p) + 500
        return f'<li class="item product product-item"><a class="product-item-link" href="{base}/{p["slug"]}.html">{E(p["title"])}</a>{box(p, i)}</li>'

    for i, p in enumerate(items):
        options = lambda values, at: [{"id": str(at + k), "label": v, "products": [str(9000 + i * 20 + k)] if p["available"] else []} for k, v in enumerate(values)]  # noqa: E731, B023
        swatch = {"[data-role=swatch-options]": {"Magento_Swatches/js/swatch-renderer": {"jsonConfig": {"attributes": {
            "93": {"id": "93", "code": "color", "label": "Culoare", "options": options(p["colors"], 50)}, "142": {"id": "142", "code": "marime", "label": "Mărime", "options": options(p["sizes"], 160)}},
            "currencyFormat": "%s lei", "productId": str(500 + i)}}}}
        gallery = {"[data-gallery-role=gallery-placeholder]": {"mage/gallery/gallery": {"data": [{"img": f"{base}/media/catalog/product/{f}", "isMain": f == p["image"], "type": "image"} for f in (p["image"], f"{p['slug']}-02.jpg")]}}}
        rows = "".join(f'<tr><th class="col label" scope="row">{k}</th><td class="col data" data-th="{k}">{E(v)}</td></tr>' for k, v in [("Material", p["raw"]), ("Talpă", "Cauciuc"), ("Înălțime toc", "3 cm")] if v)
        sku = f'<div class="product attribute sku"><strong class="type">Cod produs</strong><div class="value">{p["style_ref"]}</div></div>' if p["style_ref"] else ""
        stock = '<div class="stock available"><span>În stoc</span></div>' if p["available"] else '<div class="stock unavailable"><span>Stoc epuizat</span></div>'
        pages[f"/{p['slug']}.html"] = draw(p["title"], (
            f'<div class="breadcrumbs"><ul class="items"><li class="item home"><a href="{base}/">Acasă</a></li><li class="item category"><a href="{base}/incaltaminte.html">Încălțăminte</a></li><li class="item category">{p["category"]}</li><li class="item product"><strong>{E(p["title"])}</strong></li></ul></div>'
            f'<main id="maincontent"><h1 class="page-title"><span class="base">{E(p["title"])}</span></h1><div class="product-info-price">{box(p, 500 + i)}<meta itemprop="priceCurrency" content="RON">{stock}{sku}</div>'
            f'<div class="swatch-opt" data-role="swatch-options"></div><script type="text/x-magento-init">{json.dumps(swatch)}</script><div class="gallery-placeholder"><img src="{base}/media/catalog/product/{p["image"]}" alt="main product photo"></div><script type="text/x-magento-init">{json.dumps(gallery)}</script>'
            f'<div class="additional-attributes-wrapper"><table class="data table additional-attributes"><caption>Mai multe informații</caption><tbody>{rows}</tbody></table></div>'
            f'<div class="block related"><strong>Produse similare</strong><ol class="products">{"".join(tile(q) for q in near(items, i, 2, 9, 15))}</ol></div></main>'), '<meta name="robots" content="INDEX,FOLLOW">')
    for at in range(0, len(items), 12):
        more = f'<div class="toolbar"><a class="action more" href="{base}/incaltaminte.html?start={at + 12}">Încarcă mai multe</a></div>' if at + 12 < len(items) else ""
        pages[f"/incaltaminte.html?start={at}"] = draw("Încălțăminte", f'<main id="maincontent"><h1>Încălțăminte</h1><p>{len(items)} produse</p><ol class="products list items">{"".join(tile(p) for p in items[at:at + 12])}</ol>{more}</main>')
    pages["/incaltaminte.html"] = pages["/incaltaminte.html?start=0"]
    pages["/"] = draw("Acasă", f'<main><h2>Reduceri de iarnă</h2><a href="{base}/incaltaminte.html">Vezi colecția</a></main>')
    return Store("podgorie", host, "/incaltaminte.html", "holdout", items, pages)


def onbit() -> Store:
    host, jar = "onbitcandle.example", ["120g", "200g", "400g"]
    kinds = {"24": "캔들", "25": "디퓨저", "26": "왁스타블렛"}
    items = goods("onbit", [("캔들", "캔들", jar), ("디퓨저", "디퓨저", ["100ml", "200ml"]), ("왁스타블렛", "왁스타블렛", ["1개입", "3개입"])], "새벽 솔숲 첫눈 달빛 들꽃 노을 이슬 바다 유자 모과 단풍 안개 봄비 오후 서재 골목 여름밤 정원 온기",
                  ["아이보리", "그레이", "핑크", "올리브"], [("소이왁스, 향료", None), ("비즈왁스, 천연 향료", None), ("식물성 원료, 향료", None)], "KRW", 9000, 78000, 1000, "HC-{}", 100)
    for i, p in enumerate(items):
        p["style_ref"] = p["style_ref"] or f"HC-{1040 + 7 * i}"   # the address carries it, so it is never missing here
    nav = {f"/product/list?cate={k}&page=1": v for k, v in kinds.items()}
    draw, pages = shell("온빛", "ko", {h.replace("&", "&amp;"): t for h, t in nav.items()} | {"/shopinfo/guide": "이용안내", "/shopinfo/company": "회사소개", "/board/faq": "자주 묻는 질문"},
                        "본 사이트는 쿠키를 사용합니다.", "배송비는 3,000원이며 50,000원 이상 구매 시 무료배송입니다.", "온빛 | 통신판매업신고 제2026-0000호", "div")
    won = lambda v: whole(v, ",") + "원"  # noqa: E731
    for i, p in enumerate(items):
        cate = next(k for k, v in kinds.items() if v == p["category"])
        select = lambda label, values: f'<tr><th>{label}</th><td><select><option value="*">- [필수] 옵션을 선택해 주세요 -</option><option value="**">-------------------</option>{"".join(f"<option>{v}</option>" for v in values)}</select></td></tr>'  # noqa: E731
        facts = [("소비자가", f'<span style="text-decoration:line-through">{won(p["price_original"])}</span>')] if p["price_original"] else []
        facts += [("판매가", f'<strong id="price_text">{won(p["price"])}</strong>'), ("상품코드", p["style_ref"])] + ([("소재", p["raw"])] if p["raw"] else []) + [("배송비", "3,000원 (50,000원 이상 구매 시 무료)")]
        table = "".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in facts)
        buy = '<a class="btnSubmit">바로 구매하기</a><a class="btnNormal">장바구니</a>' if p["available"] else '<span class="btnSoldout">품절</span>'
        more = "".join(f'<li><a href="/product/detail/{q["slug"]}">{q["title"]}</a><p>{won(q["price"])}</p></li>' for q in near(items, i, 4, 17))
        pages[f"/product/detail/{p['slug']}"] = draw(p["title"], (
            f'<div class="path"><ol><li><a href="/">홈</a></li><li><a href="/product/list?cate={cate}&amp;page=1">{p["category"]}</a></li></ol></div><div class="detailArea"><div class="keyImg"><img src="/web/product/big/{p["image"]}" alt=""></div>'
            f'<div class="infoArea"><h2>{p["title"]}</h2><table><caption>기본 정보</caption><tbody>{table}</tbody></table><table><caption>상품 옵션</caption><tbody>{select("색상", p["colors"])}{select("용량", p["sizes"])}</tbody></table>'
            f'<div class="totalPrice">총 상품금액(수량) : <em>0</em> (0개)</div><div class="action">{buy}</div></div></div><div class="cont"><p>서울 작업실에서 소량으로 만듭니다.</p></div><div class="relation"><h3>관련상품</h3><ul>{more}</ul></div>'),
            f'<meta property="og:title" content="{p["title"]}"><meta property="og:image" content="http://{host}/web/product/big/{p["image"]}"><meta property="product:price:currency" content="KRW">')
    for cate, name in kinds.items():
        mine = [p for p in items if p["category"] == name]
        last = (len(mine) - 1) // 8 + 1
        for n in range(1, last + 1):
            cards = "".join(f'<li id="anchorBoxId_{p["slug"]}"><a href="/product/detail/{p["slug"]}"><img src="/web/product/medium/{p["image"]}" alt=""></a><strong><a href="/product/detail/{p["slug"]}">{p["title"]}</a></strong><p>{won(p["price"])}</p>{"" if p["available"] else "<em>품절</em>"}</li>' for p in mine[(n - 1) * 8:n * 8])
            pager = "".join(f'<li><a href="/product/list?cate={cate}&amp;page={k}">{k}</a></li>' for k in range(1, last + 1))
            pages[f"/product/list?cate={cate}&page={n}"] = draw(name, f'<h2>{name}</h2><p>총 {len(mine)}개의 상품이 있습니다.</p><ul class="prdList">{cards}</ul><ol class="paginate">{pager}</ol>')
    pages = {k.replace("&amp;", "&"): v for k, v in pages.items() if "&amp;" not in k or k.replace("&amp;", "&") not in pages}
    pages["/"] = draw("향이 머무는 시간", '<div class="mainBanner"><h2>겨울 신상품</h2><p>신규회원 10% 할인</p></div>')
    return Store("onbit", host, "/", "holdout", items, pages)


# --- sites that sell nothing -----------------------------------------------

def thornmere() -> Store:
    """Everything is in the list, under a heading for each county."""
    rng, host, rows = random.Random("thornmere"), "thornmere-markets.example", []
    towns = [a + b for b in ("combe", "field", "bridge", "wick", "stow", "ley", "mouth") for a in ("Alder", "Birch", "Culver", "Dun", "Elm", "Fen", "Gos", "Hazel")]
    counties = ["Eastmarch", "Lowdale", "Northfell", "Saltshire", "Thornmere", "Westwold", "Wyeland"]
    for i, town in enumerate(towns):
        start = rng.choice([8, 9, 10])
        rows.append({"market": f"{town} {rng.choice(['Farmers’ Market', 'Producers’ Market', 'Country Market'])}", "county": counties[i // 8], "day": rng.choice(["Every Saturday", "Every Friday", "First Sunday of the month", "Second Saturday of the month", "Every Wednesday"]),
                     "hours": f"{start}am to {rng.choice([1, 2, 3])}pm", "venue": rng.choice(["Market Square", "Corn Exchange", "Station Car Park", "Village Hall", "Church Green"]), "stalls": rng.randrange(9, 70),
                     "parking": "" if i % 9 == 4 else rng.choice(["Free on site", "Pay and display", "Street parking only"])})
    draw, pages = shell("Thornmere Markets Network", "en-GB", {"/markets": "Find a market", "/become-a-stallholder": "Become a stallholder", "/news": "News", "/contact": "Contact us"},
                        "This website uses cookies to count visits.", "Our members sell only what they grow, rear or bake themselves.", "Thornmere Markets Network is a not-for-profit company.")
    groups = [counties[0:2], counties[2:4], counties[4:6], counties[6:]]
    for n, group in enumerate(groups):
        body = ""
        for county in group:
            body += f'<h2 id="{county.lower()}">{county}</h2>\n'
            for r in (r for r in rows if r["county"] == county):
                park = f"<br><b>Parking:</b> {r['parking']}" if r["parking"] else ""
                body += f'<div class="market"><h3>{r["market"]}</h3><p class="when"><span class="day">{r["day"]}</span>, <span class="time">{r["hours"]}</span></p><p><b>Venue:</b> {r["venue"]}<br><b>Stalls:</b> {r["stalls"]}{park}</p></div>\n'
        after = f'<p class="pages"><a href="/markets?p={n + 2}">Next: {" and ".join(groups[n + 1])}</a></p>' if n < 3 else ""
        pages[f"/markets?p={n + 1}"] = draw("Find a market", f'<main><h1>Find a market</h1><p>{len(rows)} member markets, by county.</p>{body}{after}</main><aside><h2>Tip of the month</h2><p>Bring your own bags and come early for bread.</p></aside>')
    pages["/markets"] = pages["/markets?p=1"]
    pages["/"] = draw("Home", '<main><h1>Local food, sold by the people who make it</h1><a href="/markets">Find a market</a></main>')
    return Store("thornmere", host, "/markets", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="farmers' market")


def huettenblick() -> Store:
    rng, host, rows = random.Random("huetten"), "huettenblick.example", []
    first = "Aelpli Birchi Chalet Dürren Eggli Firn Gletsch Horn Jöchli Kessel Lauch".split()
    for i in range(44):
        rows.append({"hut": f"{first[i % 11]}{['bodenhütte', 'mattenhütte', 'seehütte', 'grathütte'][i // 11]}", "canton": rng.choice(["Uri", "Wallis", "Graubünden", "Glarus", "Bern"]), "altitude": f"{rng.randrange(1480, 3100)} m", "beds": rng.randrange(12, 130),
                     "season": rng.choice(["Mitte Juni bis Ende September", "Juli bis Oktober", "ganzjährig", "März bis Mai und Juli bis September"]), "warden": f"{rng.choice(['Annina', 'Beat', 'Corina', 'Reto', 'Ursina'])} {rng.choice(['Caduff', 'Imhof', 'Zgraggen', 'Tschudi'])}",
                     "phone": "" if i % 8 == 5 else f"+41 00 555 {rng.randrange(10, 99)} {rng.randrange(10, 99)}"})
    draw, pages = shell("Hüttenblick", "de-CH", {"/huetten/": "Alle Hütten", "/tourenplanung/": "Tourenplanung", "/hausregeln/": "Hausregeln", "/verein/": "Der Verein"},
                        "Wir verwenden Cookies. Mehr dazu in der Datenschutzerklärung.", "Bitte reservieren Sie Ihren Schlafplatz mindestens zwei Tage im Voraus.", "Verein Hüttenblick, Postfach, 6000 Musterdorf")
    link = lambda r: f"/huette/{plain(r['hut'])}/"  # noqa: E731
    for i, r in enumerate(rows):
        facts = [("Kanton", r["canton"]), ("Höhe", r["altitude"]), ("Schlafplätze", r["beds"]), ("Bewartet", r["season"]), ("Hüttenwart/in", r["warden"]), ("Telefon", r["phone"])]
        text = "<br>\n".join(f"<strong>{k}:</strong> {v}" for k, v in facts if v)
        close = "".join(f'<li><a href="{link(q)}">{q["hut"]}</a> ({q["altitude"]}, {q["canton"]})</li>' for q in near(rows, i, 5, 13, 30))
        pages[link(r)] = draw(r["hut"], (f'<article class="post type-huette"><h1 class="entry-title">{r["hut"]}</h1><p class="posted-on">Aktualisiert am {rng.randrange(1, 28)}. November 2026</p><div class="entry-content"><p>Einfache Unterkunft mit Holzofen und {rng.randrange(2, 6)} Zimmern.</p>\n<p>{text}</p>\n'
                                         f'<p>Halbpension für Erwachsene: CHF 78.–</p><h3>Hütten in der Nähe</h3><ul>{close}</ul></div></article>'))
    for n in range(4):
        teasers = "".join(f'<article class="teaser"><h2><a href="{link(r)}">{r["hut"]}</a></h2><p>{r["canton"]}</p><a class="more-link" href="{link(r)}">Weiterlesen</a></article>' for r in rows[n * 12:n * 12 + 12])
        older = f'<a class="next page-numbers" href="/huetten/seite/{n + 2}/">Weitere Hütten</a>' if n < 3 else ""
        pages["/huetten/" if n == 0 else f"/huetten/seite/{n + 1}/"] = draw("Alle Hütten", f'<h1 class="archive-title">Alle Hütten</h1>{teasers}<nav class="pagination">{older}</nav>')
    pages["/"] = draw("Start", '<h1>Übernachten in den Bergen</h1><p><a href="/huetten/">Zu den Hütten</a></p>')
    return Store("huettenblick", host, "/huetten/", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="mountain hut")


def kilbracken() -> Store:
    rng, host, rows = random.Random("kilbracken"), "kilbracken-dogs.example", []
    names = "Biscuit Bramble Conker Dora Finn Ginger Hector Juno Kipper Lottie Mabel Nettle Otis Pepper Quill Rosie Scout Tansy Toby Una Wilf Willow Yogi Ziggy Archie".split()
    for i, name in enumerate(names):
        months = rng.random() < 0.25
        rows.append({"name": name, "breed": rng.choice(["Collie cross", "Lurcher", "Jack Russell Terrier", "Greyhound", "Labrador", "Spaniel cross"]), "sex": rng.choice(["Male", "Female"]), "age": f"{rng.randrange(5, 11)} months" if months else f"{rng.randrange(2, 12)} years",
                     "weight": f"{rng.randrange(6, 38)} kg", "centre": rng.choice(["Kilbracken", "Lisnamore", "Port Eden"]), "good_with_cats": "" if i % 6 == 2 else rng.choice(["Yes", "No", "With training"]), "status": "Reserved" if i % 7 == 3 else "Looking for a home"})
    draw, pages = shell("Kilbracken Dog Rescue", "en-IE", {"/dogs": "Our dogs", "/how-to-adopt": "How to adopt", "/volunteer": "Volunteer", "/donate": "Donate"},
                        "Cookies help us see which dogs people look at.", "Every dog leaves us neutered, vaccinated and microchipped. The adoption fee is €180.", "Kilbracken Dog Rescue, registered charity.", "div")
    link = lambda r: f"/dogs/{r['name'].lower()}"  # noqa: E731
    for i, r in enumerate(rows):
        facts = [("Breed", r["breed"]), ("Sex", r["sex"]), ("Age", r["age"]), ("Weight", r["weight"]), ("Centre", r["centre"]), ("Good with cats", r["good_with_cats"])]
        grid = "".join(f'<div class="flex flex-col py-2"><span class="text-xs uppercase text-stone-500">{k}</span><span class="text-lg font-medium">{v}</span></div>' for k, v in facts if v)
        tone = "bg-amber-100" if r["status"] == "Reserved" else "bg-green-100"
        others = "".join(f'<a class="block rounded-xl p-4" href="{link(q)}"><span class="font-bold">{q["name"]}</span><span class="text-sm">{q["breed"]}, {q["age"]}</span></a>' for q in near(rows, i, 1, 2, 3))
        pages[link(r)] = draw(f"{r['name']} the {r['breed']}", (f'<main class="mx-auto max-w-5xl"><a class="text-sm" href="/dogs">Back to all dogs</a><div class="grid md:grid-cols-2"><img class="rounded-2xl" src="/photos/{r["name"].lower()}.webp" alt="{r["name"]}"><div><h1 class="text-4xl font-bold">{r["name"]}</h1>'
                                                              f'<span class="inline-block rounded-full px-3 {tone}">{r["status"]}</span><div class="grid grid-cols-2">{grid}</div><p class="mt-6">{r["name"]} loves a walk, a warm bed and {rng.choice(["cheese", "tennis balls", "long naps", "muddy puddles"])}.</p></div></div>'
                                                              f'<section class="mt-12"><h2 class="text-2xl">More dogs to meet</h2><div class="grid grid-cols-3">{others}</div></section></main>'))
    cards = "".join(f'<a class="group rounded-2xl shadow" href="{link(r)}"><img src="/photos/{r["name"].lower()}.webp" alt=""><div class="p-4"><h2 class="font-bold">{r["name"]}</h2><p class="text-stone-500">{r["breed"]}</p></div></a>' for r in rows)
    pages["/dogs"] = draw("Our dogs", f'<main class="mx-auto"><h1 class="text-4xl">Our dogs</h1><p>{len(rows)} dogs are with us today.</p><div class="grid gap-6 md:grid-cols-3">{cards}</div></main>')
    pages["/"] = draw("Give a dog a home", '<main><h1>Give a dog a home</h1><a href="/dogs">Meet our dogs</a></main>')
    return Store("kilbracken", host, "/dogs", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="dog for adoption")


def aulavespre() -> Store:
    rng, host, rows = random.Random("vespre"), "aulavespre.example", []
    subjects = "Ceràmica,Fotografia,Anglès,Costura,Cuina de mercat,Dibuix,Guitarra,Ioga,Informàtica,Francès,Fusteria,Escriptura,Jardineria".split(",")
    for i in range(52):
        rows.append({"course": f"{subjects[i % 13]} {['per a principiants', 'els dilluns', 'de tardor', 'intensiu'][i // 13]}", "teacher": f"{rng.choice(['Marta', 'Oriol', 'Neus', 'Pau', 'Laia', 'Quim'])} {rng.choice(['Ferrer', 'Soler', 'Vidal', 'Roca', 'Bosch'])}",
                     "start_date": f"{rng.randrange(8, 29)} de {rng.choice(['gener', 'febrer', 'març'])} de 2027", "time": f"{rng.choice([17, 18, 19])}:{rng.choice(['00', '30'])} h", "fee": "Gratuït" if i % 10 == 7 else f"{rng.randrange(35, 240, 5)} €",
                     "room": rng.choice(["Aula 1", "Aula 2", "Taller", "Sala polivalent"]), "level": "" if i % 7 == 4 else rng.choice(["Inicial", "Mitjà", "Avançat"]), "places": rng.randrange(6, 25)})
    draw, pages = shell("Aula Vespre", "ca", {"/cursos": "Cursos", "/matricula": "Matrícula", "/professorat": "Professorat", "/on-som": "On som"},
                        "Fem servir galetes pròpies per recordar la vostra llengua.", "La matrícula es fa a secretaria, de dilluns a dijous de 16:00 h a 20:00 h.", "Aula Vespre, escola municipal d'adults")
    link = lambda i: f"/curs/{plain(rows[i]['course'])}"  # noqa: E731
    for i, r in enumerate(rows):
        facts = [("docent", "Docent", r["teacher"]), ("inici", "Data d'inici", r["start_date"]), ("horari", "Hora", r["time"]), ("preu", "Preu", r["fee"]), ("espai", "Espai", r["room"]), ("nivell", "Nivell", r["level"]), ("places", "Places", r["places"])]
        fields = "\n".join(f'<div class="field field--name-field-{k} field--label-inline clearfix"><div class="field__label">{E(label)}</div><div class="field__item">{E(str(v))}</div></div>' for k, label, v in facts if v)
        views = "".join(f'<div class="views-row"><span class="field-content"><a href="{link((i + s) % 52)}">{E(rows[(i + s) % 52]["course"])}</a></span> <span class="field-content">{rows[(i + s) % 52]["fee"]}</span></div>' for s in (13, 27))
        pages[link(i)] = draw(r["course"], (f'<div role="main" class="layout-content"><h1 class="page-header"><span class="field field--name-title">{E(r["course"])}</span></h1><div class="node node--type-curs"><div class="field field--name-body"><p>Un trimestre de classes en grup reduït. El material no està inclòs.</p></div>\n{fields}</div>'
                                            f'<div class="block block-views"><h2>Altres cursos</h2>{views}</div></div>'), '<meta name="Generator" content="Drupal 10 (https://www.drupal.org)">')
    for n in range(4):
        lines = "".join(f'<div class="views-row"><h3 class="node__title"><a href="{link(i)}" rel="bookmark">{E(rows[i]["course"])}</a></h3></div>' for i in range(n * 15, min(52, n * 15 + 15)))
        pager = "".join(f'<li class="pager__item"><a href="?page={k}" title="Pàgina {k + 1}">{k + 1}</a></li>' for k in range(4)) + (f'<li class="pager__item pager__item--next"><a href="?page={n + 1}" rel="next">Següent ›</a></li>' if n < 3 else "")
        pages[f"/cursos?page={n}"] = draw("Cursos", f'<div role="main"><h1 class="page-header">Cursos</h1><div class="view-content">{lines}</div><nav class="pager"><ul>{pager}</ul></nav></div>')
    pages["/cursos"] = pages["/cursos?page=0"]
    pages["/"] = draw("Inici", '<div role="main"><h1>Aprendre no té edat</h1><a href="/cursos">Consulta els cursos</a></div>')
    return Store("aulavespre", host, "/cursos", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="evening course")


# --- a redesign ------------------------------------------------------------

def tarnteasel() -> Store:
    """The parser saved for the old look reads a sitemap and structured data that the new theme no longer has."""
    host, old = "tarnandteasel.example", woo_items("teasel", 45)
    base, items = f"http://{host}", moved_prices(old)
    draw, pages = shell("Tarn & Teasel", "en-GB", {"/shop/": "Shop", "/our-story/": "Our story", "/delivery/": "Delivery", "/stockists/": "Stockists"},
                        "We use cookies to keep your basket.", "UK delivery is £4.95, or free over £75.", "© 2026 Tarn & Teasel. Website refreshed in November 2026.")
    amount = lambda v: f'<span class="woocommerce-Price-amount amount"><bdi><span class="woocommerce-Price-currencySymbol">&pound;</span>{money(v, ",", ".")}</bdi></span>'  # noqa: E731

    def cost(p: dict) -> str:
        if not p["price_original"]:
            return amount(p["price"])
        return f'<del aria-hidden="true">{amount(p["price_original"])}</del> <span class="screen-reader-text">Original price was: &pound;{money(p["price_original"], ",", ".")}.</span><ins>{amount(p["price"])}</ins>'

    def tile(p: dict) -> str:
        return f'<li class="wc-block-product"><a href="{base}/product/{p["slug"]}/"><img src="{base}/wp-content/uploads/{p["image"]}" alt=""><h3>{E(p["title"])}</h3></a><div class="wc-block-components-product-price">{cost(p)}</div></li>'

    for i, p in enumerate(items):
        pick = lambda label, values: f'<div class="variation"><label for="pa_{label.lower()}">{label}</label><select id="pa_{label.lower()}"><option value="">Choose an option</option>{"".join(f"<option>{v}</option>" for v in values)}</select></div>'  # noqa: E731
        made = [("Material", p["raw"])] + ([("Cushion pad", "100% feather")] if p["category"] == "Cushions" else []) + [("Care", "Cool gentle wash")]
        spec = "".join(f'<li><span class="spec__name">{k}</span><span class="spec__value">{E(v)}</span></li>' for k, v in made)
        stock = '<p class="stock in-stock">In stock</p><button class="single_add_to_cart_button">Add to basket</button>' if p["available"] else '<p class="stock out-of-stock">Out of stock</p>'
        pages[f"/product/{p['slug']}/"] = draw(p["title"], (
            f'<main class="wp-block-group"><div class="wp-block-columns"><figure class="wp-block-post-featured-image"><img src="{base}/wp-content/uploads/{p["image"]}" alt="{E(p["title"])}"></figure><div class="wp-block-column"><h1 class="wp-block-post-title">{E(p["title"])}</h1>'
            f'<div class="wp-block-woocommerce-product-price">{cost(p)}</div><p>Made in small batches.</p>{pick("Colour", p["colors"])}{pick("Size", p["sizes"])}{stock}'
            f'<div class="product_meta"><span class="sku_wrapper">Model: <span class="sku">{p["style_ref"]}</span></span> <span class="posted_in">Category: <a href="{base}/shop/" rel="tag">{p["category"]}</a></span></div></div></div>'
            f'<section class="spec"><h2>What it is made of</h2><ul>{spec}</ul></section><section class="wp-block-woocommerce-related-products"><h2>Related products</h2><ul>{"".join(tile(q) for q in near(items, i, 3, 7, 16))}</ul></section></main>'),
            f'<link rel="canonical" href="{base}/product/{p["slug"]}/">')
    for n in range(0, 3):
        after = f'<a class="wp-block-query-pagination-next" href="{base}/shop/page/{n + 2}/">Next Page</a>' if n < 2 else ""
        pages[f"/shop/page/{n + 1}/"] = draw("Shop", f'<main><h1>Shop</h1><ul class="wc-block-product-template">{"".join(tile(p) for p in items[n * 15:n * 15 + 15])}</ul><nav>{after}</nav></main>')
    pages["/shop/"] = pages["/shop/page/1/"]
    pages["/"] = draw("Home", f'<main><h2>Soft things for cold houses</h2><a class="wp-block-button__link" href="{base}/shop/">Shop now</a></main>')
    pages["/sitemap_index.xml"] = index([f"{base}/page-sitemap.xml", f"{base}/product-sitemap.xml"])
    pages["/page-sitemap.xml"] = sitemap([f"{base}{h}" for h in ("/", "/shop/", "/our-story/", "/delivery/", "/stockists/")])
    pages["/product-sitemap.xml"] = sitemap([f"{base}/product/{p['slug']}/" for p in items])
    return Store("tarnteasel", host, "/", "holdout", items, pages, robots=f"User-agent: *\nDisallow: /basket/\nSitemap: {base}/sitemap_index.xml\n", kind="repair", old_parser=WOO_PARSER, old_truth=old,
                 correction={"slug": old[4]["slug"], "field": "composition", "value": old[4]["raw"], "why": "the cushion pad was read as the fabric"},
                 notes="Reads the product sitemap, JSON-LD and the attribute table; the cushion pad row is not the fabric.")


BUILDERS = [yunkapi, korongos, neemthread, podgorie, onbit, thornmere, huettenblick, kilbracken, aulavespre, tarnteasel]
