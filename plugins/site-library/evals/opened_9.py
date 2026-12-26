"""Made-up websites written by someone who had not seen the scraper: blind set 9, opened on 2026-12-25 and used for
tuning since. Same format as `stores.py`.
"""

from __future__ import annotations

import json
import random
import unicodedata

from stores import WOO_PARSER, E, Store, index, money, moved_prices, sitemap, woo_items


def plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower().replace("đ", "d").replace("ð", "d").replace("þ", "th").replace("æ", "ae").replace("ø", "o"))
    return "-".join("".join(c if c.isascii() and c.isalnum() else " " for c in text if not unicodedata.combining(c)).split())


def goods(seed: str, n: int, types: dict, names: str, palette: list[str], blends: list, currency: str, span: tuple, ref: str, ending: float = 0) -> list[dict]:
    """`types`: category -> (noun, sizes); `span`: lowest, highest and step of the prices; `ending` is added to each."""
    rng, out, words = random.Random(seed), [], names.split()
    order = {c: rng.sample(words, len(words)) for c in types}
    for i in range(n):
        category = list(types)[i % len(types)]
        noun, sizes = types[category]
        title = f"{noun} {order[category].pop()}"
        low, high, step = span
        full = rng.randrange(low, high, step) + ending
        sale = rng.random() < 0.28
        raw, fibres = rng.choice(blends)
        out.append({"slug": plain(title), "title": title, "category": category, "currency": currency,
                    "price": round((full - ending) * 0.75 / step) * step + ending if sale else full, "price_original": full if sale else None,
                    "colors": sorted(rng.sample(palette, rng.randint(1, 3))), "sizes": list(sizes), "available": rng.random() > 0.13,
                    "raw": raw, "fibres": fibres, "style_ref": ref.format(2040 + 13 * i), "image": f"{plain(title)}-1.jpg"})
    return out


def doc(lang: str, head: str, body: str) -> str:
    return f'<!DOCTYPE html>\n<html lang="{lang}">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width">\n{head}\n</head>\n{body}\n</html>'


def chunks(items: list, size: int) -> list[list]:
    return [items[i:i + size] for i in range(0, len(items), size)]


# --- stores ---------------------------------------------------------------

def f1() -> Store:
    host = "hrncirnalipka.example"
    items = goods("lipka", 54, {"Hrnky": ("Hrnek", ["250 ml", "400 ml"]), "Misky": ("Miska", ["malá", "střední", "velká"]), "Vázy": ("Váza", [])},
                  "Bára Dorka Ema Františka Hedvika Ida Julie Klára Lída Magda Nela Olina Pavla Rozálie Sára Tereza Uršula Věra Zdena Žofie",
                  ["bílá", "modrá", "okrová", "šedá", "zelená"], [("kamenina", None), ("porcelán", None), ("glazovaná hlína", None)], "CZK", (190, 2900, 10), "HL-{}")
    kc = lambda v: f"{v:,}".replace(",", "&nbsp;") + "&nbsp;Kč"  # noqa: E731

    def shell(title: str, body: str) -> str:
        return doc("cs", f"<title>{E(title)} | Hrnčírna Lipka</title><link rel='stylesheet' href='/css/main.css'>", (
            '<body class="desktop"><div id="cookies">Používáme cookies, aby web fungoval. <button>Souhlasím</button></div>'
            '<header id="header"><a href="/" class="site-name">Hrnčírna Lipka</a><ul class="menu-level-1"><li><a href="/e-shop/"><b>E-shop</b></a></li>'
            '<li><a href="/o-nas/"><b>O nás</b></a></li><li><a href="/doprava/"><b>Doprava a platba</b></a></li></ul>'
            '<a href="/cart">Košík <span class="cart-price">0&nbsp;Kč</span></a></header>' + body +
            '<footer id="footer"><h4>Kontakt</h4><p>Lipka 12, tel. 555 010 220</p><p>Doprava zdarma od 1&nbsp;500&nbsp;Kč</p></footer></body>'))
    pages = {"/": shell("Domů", '<div class="welcome"><h1>Keramika z Lipky</h1><p>Točíme od roku 1994.</p><a class="btn" href="/e-shop/">Do e-shopu</a></div>'),
             "/o-nas/": shell("O nás", "<h1>O nás</h1><p>Malá dílna pod lesem.</p>"), "/doprava/": shell("Doprava", "<h1>Doprava a platba</h1><p>Balík 99&nbsp;Kč, 2 dny.</p>")}
    for i, p in enumerate(items):
        was = f'<div class="price-line"><span class="price-standard"><span>{kc(p["price_original"])}</span></span><span class="price-save">&ndash;25&nbsp;%</span></div>' if p["price_original"] else ""
        label = "Objem" if p["category"] == "Hrnky" else "Velikost"
        choose = (f'<tr><th>{label}</th><td><select name="v"><option value="">Zvolte variantu</option>' + "".join(f'<option value="{n}">{s}</option>' for n, s in enumerate(p["sizes"])) + "</select></td></tr>") if p["sizes"] else ""
        rows = [("Kategorie", f'<a href="/e-shop/">{p["category"]}</a>'), ("Materiál", p["raw"]), ("Barva", ", ".join(p["colors"])), ("Do myčky", "ano" if i % 3 else "ne"), ("Záruka", "2 roky")]
        near = "".join(f'<div class="product"><a href="/{q["slug"]}/"><img src="/user/shop/related/{q["image"]}" alt=""><span>{q["title"]}</span></a><div class="prices"><strong>{kc(q["price"])}</strong></div></div>'
                       for q in (items[(i + 5) % 54], items[(i + 22) % 54]))
        pages[f"/{p['slug']}/"] = shell(p["title"], (
            f'<div class="breadcrumbs"><a href="/">Domů</a> / <a href="/e-shop/">{p["category"]}</a> / <span>{p["title"]}</span></div>'
            f'<div class="p-detail"><h1>{p["title"]}</h1><div class="p-image"><a href="/user/shop/big/{p["image"]}"><img src="/user/shop/big/{p["image"]}" alt="{p["title"]}"></a></div>'
            f'<div class="p-info">{was}<strong class="price-final">{kc(p["price"])}</strong><span class="tax">včetně DPH</span>'
            f'<div class="availability"><span>{"Skladem" if p["available"] else "Vyprodáno"}</span></div><table class="variants">{choose}</table>'
            f'<div class="p-code"><span class="p-code-label">Kód:</span> <span>{p["style_ref"]}</span></div></div>'
            '<div id="description"><h3>Detailní popis</h3><p>Každý kus točíme ručně, drobné odchylky jsou znakem řemesla.</p>'
            '<table class="detail-parameters"><tbody>' + "".join(f"<tr><th><span>{k}<span>:</span></span></th><td>{v}</td></tr>" for k, v in rows) + "</tbody></table></div></div>"
            f'<h2 class="products-related-header">Související zboží</h2><div class="products-related">{near}</div>'))
    parts = chunks(items, 14)
    where = lambda n: "/e-shop/" if n == 1 else f"/e-shop/strana-{n}/"  # noqa: E731
    for n, part in enumerate(parts, 1):
        tiles = "".join(f'<div class="product"><a class="name" href="/{p["slug"]}/"><span>{p["title"]}</span></a><div class="prices"><strong>{kc(p["price"])}</strong></div></div>' for p in part)
        pager = "".join(f'<strong class="current">{k}</strong>' if k == n else f'<a href="{where(k)}">{k}</a>' for k in range(1, len(parts) + 1))
        pager += f'<a href="{where(n + 1)}" class="next">Další</a>' if n < len(parts) else ""
        pages[where(n)] = shell("E-shop", f'<h1>E-shop</h1><div id="products">{tiles}</div><div class="pagination">{pager}</div><p>{len(items)} položek celkem</p>')
    return Store("lipka", host, "/e-shop/", "dev", items, pages)


def f2() -> Store:
    host = "lanariabucovina.example"
    base = f"http://{host}"
    blends = [("100% lână", {"lână": 100}), ("70% lână, 30% alpaca", {"lână": 70, "alpaca": 30}), ("Exterior: 85% lână, 15% poliamidă. Căptușeală: 100% viscoză", {"lână": 85, "poliamidă": 15}),
              ("55% bumbac, 45% in", {"bumbac": 55, "in": 45})]
    items = goods("bucovina", 48, {"Pulovere": ("Pulover", ["S", "M", "L", "XL"]), "Cardigane": ("Cardigan", ["S/M", "L/XL"]), "Căciuli": ("Căciulă", ["Mărime unică"])},
                  "Ancuța Brândușa Crina Doina Floarea Ilinca Lăcrămioara Măriuca Narcisa Otilia Paraschiva Ruxandra Smaranda Tudora Voica Zamfira Sânziana",
                  ["Albastru", "Bej", "Gri", "Roșu", "Verde"], blends, "RON", (90, 1450, 10), "LB{}", 9.99)
    for p in items[7::12]:
        p["raw"], p["fibres"] = "", None

    def shell(title: str, body: str, head: str = "") -> str:
        return doc("ro", f"<title>{title}</title><script>var BASE_URL = '{base}/'; var require = {{\"baseUrl\": \"{base}/static/frontend/ro_RO\"}};</script>{head}", (
            '<body data-container="body" class="page-layout-1column"><div class="page-wrapper"><header class="page-header"><div class="panel"><ul class="header links"><li><a href="/customer-service">Relații clienți</a></li></ul></div>'
            '<nav class="navigation"><ul><li class="level0"><a href="/tricotaje.html"><span>Tricotaje</span></a></li><li class="level0"><a href="/poveste"><span>Povestea noastră</span></a></li></ul></nav></header>'
            f'<main id="maincontent" class="page-main">{body}</main><footer class="page-footer"><p>Transport gratuit la comenzi peste 300,00 lei. Retur în 30 de zile.</p></footer></div></body>'))
    pages = {"/": shell("Lânăria Bucovina", '<div class="hero"><h1>Tricotat în Bucovina</h1><a href="/tricotaje.html">Vezi colecția</a></div>'),
             "/customer-service": shell("Relații clienți", "<h1>Relații clienți</h1><p>Luni–vineri, 9–17.</p>"), "/poveste": shell("Povestea", "<h1>Povestea noastră</h1><p>Trei generații de tricoteze.</p>")}
    box = lambda v, kind, no: (f'<span id="{kind}-{no}" data-price-amount="{v:.2f}" data-price-type="{kind}" class="price-wrapper"><span class="price">{money(v)} lei</span></span>')  # noqa: E731
    for i, p in enumerate(items):
        no = 811 + i
        old = f'<span class="old-price"><span class="price-label">Preț obișnuit</span> {box(p["price_original"], "oldPrice", no)}</span>' if p["price_original"] else ""
        attrs = {str(a): {"id": str(a), "code": code, "label": label, "options": [{"id": str(a * 10 + k), "label": v, "products": [str(no * 10 + k)]} for k, v in enumerate(vals)]}
                 for a, code, label, vals in [(93, "color", "Culoare", p["colors"]), (142, "size", "Mărime", p["sizes"])]}
        init = {"[data-role=swatch-options]": {"Magento_Swatches/js/swatch-renderer": {"jsonConfig": {"attributes": attrs, "currencyFormat": "%s lei", "productId": str(no)}}}}
        rows = "".join(f'<tr><th class="col label" scope="row">{k}</th><td class="col data" data-th="{k}">{E(v)}</td></tr>'
                       for k, v in [("Compoziție", p["raw"]), ("Îngrijire", "Spălare manuală la 30°"), ("Țara de origine", "România")] if v)
        q = items[(i + 10) % 48]
        pages[f"/{p['slug']}.html"] = shell(p["title"], (
            f'<div class="breadcrumbs"><ul class="items"><li class="item home"><a href="/">Acasă</a></li><li class="item category"><a href="/tricotaje.html">{p["category"]}</a></li><li class="item product"><strong>{p["title"]}</strong></li></ul></div>'
            f'<div class="product-info-main"><h1 class="page-title"><span class="base" data-ui-id="page-title-wrapper">{p["title"]}</span></h1><div class="price-box price-final_price"><span class="special-price">{box(p["price"], "finalPrice", no)}</span>{old}</div>'
            f'<div class="stock {"available" if p["available"] else "unavailable"}"><span>{"În stoc" if p["available"] else "Stoc epuizat"}</span></div><div class="product attribute sku"><strong class="type">Cod produs</strong> <div class="value">{p["style_ref"]}</div></div>'
            f'<div class="swatch-opt" data-role="swatch-options"></div><script type="text/x-magento-init">{json.dumps(init, ensure_ascii=False)}</script></div>'
            f'<div class="product media"><img class="gallery-placeholder__image" alt="main product photo" src="{base}/media/catalog/product/{p["image"]}"></div>'
            f'<div class="additional-attributes-wrapper"><table class="data table additional-attributes" id="product-attribute-specs-table"><caption>Mai multe informații</caption><tbody>{rows}</tbody></table></div>'
            f'<div class="block upsell"><strong>V-ar putea plăcea</strong><a class="product-item-link" href="/{q["slug"]}.html">{q["title"]}</a> {box(q["price"], "finalPrice", 811 + (i + 10) % 48)}</div>'))
    parts = chunks(items, 12)
    for n, part in enumerate(parts, 1):
        tiles = "".join(f'<li class="item product product-item"><a class="product photo" href="{base}/{p["slug"]}.html"><img src="/media/small/{p["image"]}" alt=""></a><strong class="product name"><a class="product-item-link" href="{base}/{p["slug"]}.html">{p["title"]}</a></strong>'
                        f'<span class="price">{money(p["price"])} lei</span></li>' for p in part)
        after = f'<li class="item pages-item-next"><a class="action next" title="Următorul" href="{base}/tricotaje.html?p={n + 1}"><span>Pagina următoare</span></a></li>' if n < len(parts) else ""
        pages[f"/tricotaje.html?p={n}"] = shell("Tricotaje", f'<h1>Tricotaje</h1><p class="toolbar-amount">Produsele {n * 12 - 11}-{n * 12 - 12 + len(part)} din {len(items)}</p><ol class="products list items">{tiles}</ol><div class="pages"><ul class="items pages-items">{after}</ul></div>')
    pages["/tricotaje.html"] = pages["/tricotaje.html?p=1"]
    return Store("bucovina", host, "/tricotaje.html", "dev", items, pages)


def f3() -> Store:
    host = "holtogheidi.example"
    blends = [("100% ull", {"ull": 100}), ("80% ull, 20% nælon", {"ull": 80, "nælon": 20}), ("Áklæði: 60% hör, 40% bómull. Bakhlið: 100% bómull", {"hör": 60, "bómull": 40})]
    items = goods("heidi", 42, {"Teppi": ("Teppi", ["130 × 200 cm", "150 × 220 cm"]), "Púðar": ("Púði", ["40 × 40 cm", "50 × 50 cm"]), "Mottur": ("Motta", ["80 × 150 cm", "120 × 180 cm", "170 × 240 cm"])},
                  "Askja Birta Dimma Eldey Freyja Hekla Katla Lóa Mjöll Rjúpa Saga Sunna Tinna Vala Ylfa Þoka", ["Blár", "Grár", "Hvítur", "Mosagrænn", "Svartur"], blends, "ISK", (8900, 189900, 1000), "HH-{}")
    kr = lambda v: f"{v:,}".replace(",", ".")  # noqa: E731

    def shell(title: str, body: str, props: dict) -> str:
        flight = "7:" + json.dumps(["$", "$L1f", None, props], ensure_ascii=False) + "\n"
        return doc("is", f'<link rel="preload" as="script" href="/_next/static/chunks/webpack-91ab.js"><title>{title}</title><meta name="description" content="Íslensk hönnun fyrir heimilið">', (
            '<body class="antialiased"><header class="sticky top-0 flex justify-between px-6"><a class="text-xl" href="/">Holt &amp; Heiði</a><nav class="flex gap-4"><a href="/vorur">Vörur</a><a href="/um-okkur">Um okkur</a></nav></header>'
            f'<main class="mx-auto max-w-7xl">{body}</main><footer class="mt-24 grid grid-cols-2"><p>Frí heimsending yfir 15.000 kr.</p><p>Opið 11–18</p></footer>'
            '<script>(self.__next_f=self.__next_f||[]).push([0])</script><script>self.__next_f.push([1,"1f:I[\\"4821\\",[\\"821\\",\\"static/chunks/821.js\\"],\\"default\\"]\\n"])</script>'
            f"<script>self.__next_f.push({json.dumps([1, flight], ensure_ascii=False)})</script></body>"))
    pages = {"/um-okkur": shell("Um okkur", "<h1>Um okkur</h1><p>Verslun og vinnustofa.</p>", {"page": "about"}),
             "/": shell("Holt & Heiði".replace("&", "&amp;"), '<section class="h-screen"><h2 class="text-6xl">Vetrarútsala</h2><a class="btn" href="/vorur">Skoða vörur</a></section>', {"hero": "Vetrarútsala"})}
    for i, p in enumerate(items):
        was = f'<span class="text-neutral-400 line-through">{kr(p["price_original"])}<!-- --> <!-- -->kr.</span>' if p["price_original"] else ""
        near = items[(i + 7) % 42]
        colors = "".join(f'<button type="button" class="rounded-full border px-3">{c}</button>' for c in p["colors"])
        sizes = "".join(f'<button type="button" class="border px-4 py-2">{s}</button>' for s in p["sizes"])
        buy = '<button class="bg-black text-white w-full">Setja í körfu</button>' if p["available"] else '<button class="bg-neutral-300 w-full" disabled="">Uppselt</button>'
        body = (f'<nav aria-label="Brauðmolar" class="text-sm"><a href="/">Forsíða</a><span>/</span><a href="/vorur">{p["category"]}</a></nav><div class="grid md:grid-cols-2"><img class="aspect-square object-cover" alt="{p["title"]}" src="/images/vorur/{p["image"]}"/>'
                f'<div class="space-y-6"><h1 class="text-3xl">{p["title"]}</h1><p class="text-2xl"><span>{kr(p["price"])}<!-- --> <!-- -->kr.</span>{was}</p><div><p class="text-xs uppercase">Litur</p>{colors}</div><div><p class="text-xs uppercase">Stærð</p>{sizes}</div>{buy}'
                f'<details><summary>Efni</summary><p>{E(p["raw"])}</p></details><details><summary>Umhirða</summary><p>Viðrið reglulega. Má ekki þvo í vél.</p></details><p class="text-xs">Vörunúmer: <!-- -->{p["style_ref"]}</p></div></div>'
                f'<section><h2>Passar vel með</h2><a href="/vorur/{near["slug"]}"><p>{near["title"]}</p><p>{kr(near["price"])}<!-- --> <!-- -->kr.</p></a></section>')
        pages[f"/vorur/{p['slug']}"] = shell(p["title"], body, {"product": {
            "_id": f"p{i:03d}", "slug": {"current": p["slug"]}, "title": p["title"], "category": {"title": p["category"]}, "price": p["price"], "compareAtPrice": p["price_original"], "currency": "ISK", "soldOut": not p["available"],
            "colors": p["colors"], "sizes": p["sizes"], "material": p["raw"], "sku": p["style_ref"], "images": [f"/images/vorur/{p['image']}"]}, "related": [{"title": near["title"], "price": near["price"]}]})
    parts = chunks(items, 12)
    for n, part in enumerate(parts, 1):
        cards = "".join(f'<a class="group block" href="/vorur/{p["slug"]}"><img loading="lazy" alt="" src="/images/thumb/{p["image"]}"/><h3>{p["title"]}</h3><p>{kr(p["price"])}<!-- --> <!-- -->kr.</p></a>' for p in part)
        more = f'<div class="text-center"><a class="underline" href="/vorur?sida={n + 1}">Sýna fleiri</a></div>' if n < len(parts) else ""
        pages[f"/vorur?sida={n}"] = shell("Vörur", f'<h1>Allar vörur</h1><p>{len(items)}<!-- --> vörur</p><div class="grid grid-cols-2 md:grid-cols-4">{cards}</div>{more}', {"total": len(items), "page": n})
    pages["/vorur"] = pages["/vorur?sida=1"]
    return Store("holtheidi", host, "/vorur", "dev", items, pages)


def f4() -> Store:
    host = "suoimay.example"
    base = f"http://{host}"
    blends = [("100% lanh", {"lanh": 100}), ("65% cotton, 35% lanh", {"cotton": 65, "lanh": 35}), ("100% tơ tằm", {"tơ tằm": 100}), ("Lớp ngoài: 90% cotton, 10% spandex. Lớp lót: 100% polyester", {"cotton": 90, "spandex": 10})]
    items = goods("suoi", 51, {"Áo": ("Áo", ["S", "M", "L"]), "Đầm": ("Đầm", ["S", "M", "L", "XL"]), "Quần": ("Quần", ["26", "27", "28", "29"])},
                  "An Bình Cúc Diệp Giang Hoa Khánh Lam Mai Nguyệt Oanh Phương Quỳnh Sen Thảo Uyên Vân Xuân Yến", ["Be", "Đen", "Nâu", "Trắng", "Xanh rêu"], blends, "VND", (250000, 2450000, 10000), "SM{}")
    dong = lambda v: f"{v:,}".replace(",", ".") + "₫"  # noqa: E731

    def shell(title: str, body: str, head: str = "") -> str:
        return doc("vi", f"<title>{title} – Suối Mây</title>{head}", (
            '<body class="template"><div class="topbar">Miễn phí vận chuyển cho đơn từ 500.000₫</div><header class="site-header"><a href="/" class="logo">SUỐI MÂY</a><ul class="main-menu"><li><a href="/hang-moi">Hàng mới</a></li>'
            f'<li><a href="/blogs/tin-tuc/cach-giat-lanh">Tin tức</a></li><li><a href="/pages/cua-hang">Cửa hàng</a></li></ul></header>{body}'
            '<footer><p>Hotline 1900 0000 (8:00–21:00)</p><p>Đổi hàng trong 7 ngày</p></footer></body>'))
    tile = lambda p: f'<div class="product-loop"><a href="/products/{p["slug"]}">{p["title"]}</a><span class="price">{dong(p["price"])}</span></div>'  # noqa: E731
    pages = {"/": shell("Trang chủ", '<div class="slider"><img src="/files/banner-tet.jpg" alt="Sale Tết"></div><h2>Bán chạy</h2>' + "".join(map(tile, items[3:9]))),
             "/hang-moi": shell("Hàng mới", "<h1>Hàng mới</h1>" + "".join(map(tile, items[20:28])) + '<div id="load-more" data-infinite="true"></div>'),
             "/blogs/tin-tuc/cach-giat-lanh": shell("Cách giặt lanh", "<h1>Cách giặt lanh</h1><p>Giặt nước lạnh, phơi trong bóng râm.</p>"), "/pages/cua-hang": shell("Cửa hàng", "<h1>Cửa hàng</h1><p>12 phố Mây, mở cửa mỗi ngày.</p>")}
    for i, p in enumerate(items):
        url, variants = f"{base}/products/{p['slug']}", []
        for a, c in enumerate(p["colors"]):
            for b, s in enumerate(p["sizes"]):
                live = p["available"] and (a + b + i) % 4 != 3
                variants.append({"@type": "Product", "name": f"{p['title']} - {c} / {s}", "sku": f"{p['style_ref']}-{a}{b}", "color": c, "size": s, "image": f"{base}/cdn/{p['image']}",
                                 "offers": {"@type": "Offer", "url": f"{url}?variant={5000 + i * 20 + a * 5 + b}", "priceCurrency": "VND", "price": str(p["price"]), "availability": "https://schema.org/" + ("InStock" if live else "OutOfStock")}})
        ld = {"@context": "https://schema.org/", "@type": "ProductGroup", "productGroupID": p["style_ref"], "name": p["title"], "image": f"{base}/cdn/{p['image']}", "variesBy": ["https://schema.org/color", "https://schema.org/size"], "hasVariant": variants}
        was = f'<del>{dong(p["price_original"])}</del> <span class="sale-tag">-25%</span>' if p["price_original"] else ""
        pages[f"/products/{p['slug']}"] = shell(p["title"], (
            f'<div class="breadcrumb"><a href="/">Trang chủ</a> &gt; <span>{p["category"]}</span> &gt; <strong>{p["title"]}</strong></div><div class="row"><div class="gallery"><img src="/cdn/{p["image"]}" alt="{p["title"]}"></div>'
            f'<div class="detail"><h1>{p["title"]}</h1><p>Mã sản phẩm: <b>{p["style_ref"]}</b></p><p class="pro-price"><ins>{dong(p["price"])}</ins> {was}</p><p>Màu sắc: {" | ".join(p["colors"])}</p><p>Kích thước: {" | ".join(p["sizes"])}</p>'
            f'<button{"" if p["available"] else " disabled"}>{"Thêm vào giỏ" if p["available"] else "Hết hàng"}</button><div class="description"><p>Dáng suông, dễ mặc mỗi ngày.</p><ul><li>Chất liệu: {p["raw"]}</li><li>May tại Việt Nam</li><li>Người mẫu cao 1m68, mặc size S</li></ul></div></div></div>'
            f'<div class="related"><h3>Sản phẩm liên quan</h3>{tile(items[(i + 4) % 51])}{tile(items[(i + 31) % 51])}</div>'), f'<link rel="canonical" href="{url}"><script type="application/ld+json">{json.dumps(ld, ensure_ascii=False, indent=1)}</script>')
    pages["/sitemap.xml"] = index([f"{base}/sitemap_products_1.xml", f"{base}/sitemap_pages_1.xml", f"{base}/sitemap_blogs_1.xml"])
    pages["/sitemap_products_1.xml"] = sitemap([f"{base}/products/{p['slug']}" for p in items])
    pages["/sitemap_pages_1.xml"] = sitemap([f"{base}/hang-moi", f"{base}/pages/cua-hang"])
    pages["/sitemap_blogs_1.xml"] = sitemap([f"{base}/blogs/tin-tuc/cach-giat-lanh"])
    return Store("suoimay", host, "/", "dev", items, pages, robots=f"User-agent: *\nDisallow: /cart\nDisallow: /search\nSitemap: {base}/sitemap.xml\n")


def f5() -> Store:
    host = "tidalfork.example"
    base = f"http://{host}"
    items = goods("tidal", 57, {"Dry Bags": ("Dry Bag", ["10 L", "20 L", "35 L"]), "Paddles": ("Paddle", ["210 cm", "220 cm", "230 cm"]), "Buoyancy Vests": ("Vest", ["XS/S", "M/L", "XL"])},
                  "Awa Breaker Current Drift Eddy Fathom Gull Headland Inlet Jetty Kelp Lagoon Mooring Narrows Offing Petrel Reef Sandbar Tarn Undertow", ["Charcoal", "Lime", "Orange", "Red", "Teal"],
                  [("TPU-coated nylon", None), ("Fibreglass", None), ("Recycled ripstop", None)], "NZD", (29, 1490, 10), "TF-{}", 0.5)
    made = {"Dry Bags": "TPU-coated nylon", "Paddles": "Fibreglass", "Buoyancy Vests": "Recycled ripstop"}
    for i, p in enumerate(items):
        p["raw"], p["style_ref"] = made[p["category"]], None if i % 14 == 5 else p["style_ref"]
    cash = lambda v: f"NZ${v:,.2f}"  # noqa: E731

    def shell(title: str, body: str, head: str = "") -> str:
        menu = "".join(f'<li class="navPages-item"><a class="navPages-action" href="{base}/{plain(c)}/">{c}</a></li>' for c in made)
        return doc("en-NZ", f"<title>{title} - Tidal Fork</title>{head}", (
            f'<body><header class="header" role="banner"><h2 class="header-logo"><a href="{base}/">Tidal Fork</a></h2><nav class="navPages"><ul>{menu}<li><a href="{base}/returns/">Returns</a></li></ul></nav></header>'
            f'<div class="body"><div class="container">{body}</div></div><footer class="footer"><h5>Need a hand?</h5><p>Ring us on 0800 555 010. All prices include GST.</p></footer></body>'))
    card = lambda p: (f'<article class="card"><figure><a href="{base}/{p["slug"]}/"><img class="lazyload" data-src="/images/stencil/300x300/{p["image"]}" alt=""></a></figure><h4 class="card-title"><a href="{base}/{p["slug"]}/">{p["title"]}</a></h4>'  # noqa: E731
                      f'<span class="price price--withTax">{cash(p["price"])}</span></article>')
    pages = {"/": shell("Paddling gear", '<section class="heroCarousel"><h1>Summer on the water</h1></section><h2>Staff picks</h2>' + "".join(map(card, items[:4]))),
             "/returns/": shell("Returns", "<h1>Returns</h1><p>Send it back within 60 days.</p>")}
    for i, p in enumerate(items):
        opts = "".join(f'<div class="form-field" data-product-attribute="{kind}"><label class="form-label">{name}: <small>Required</small></label>' + "".join(
            f'<input class="form-radio" type="radio" name="attribute[{name}]" id="a{name[0]}{k}" value="{100 + k}"><label class="form-option" for="a{name[0]}{k}"><span class="form-option-variant" title="{v}">{v}</span></label>' for k, v in enumerate(vals)) + "</div>"
            for name, kind, vals in [("Colour", "swatch", p["colors"]), ("Size", "set-rectangle", p["sizes"])])
        was = f'<div class="price-section non-sale-price--withTax">Was: <span class="price price--non-sale">{cash(p["price_original"])}</span></div>' if p["price_original"] else ""
        sku = f'<dt class="productView-info-name">SKU:</dt><dd class="productView-info-value" data-product-sku>{p["style_ref"]}</dd>' if p["style_ref"] else ""
        act = '<input id="form-action-addToCart" class="button button--primary" type="submit" value="Add to Cart">' if p["available"] else '<div class="alertBox alertBox--error"><p class="alertBox-message">Sold out. Check back soon.</p></div>'
        pages[f"/{p['slug']}/"] = shell(p["title"], (
            f'<ol class="breadcrumbs"><li><a href="{base}/">Home</a></li><li><a href="{base}/{plain(p["category"])}/">{p["category"]}</a></li><li class="is-active"><a href="{base}/{p["slug"]}/">{p["title"]}</a></li></ol>'
            f'<div class="productView"><section class="productView-images"><img src="{base}/images/stencil/1280x1280/{p["image"]}" alt="{p["title"]}"></section><section class="productView-details"><h1 class="productView-title">{p["title"]}</h1>'
            f'<div class="productView-price">{was}<div class="price-section"><span class="price price--withTax">{cash(p["price"])}</span></div></div><dl class="productView-info">{sku}<dt>Shipping:</dt><dd>Calculated at checkout</dd></dl><form>{opts}{act}</form></section>'
            f'<article class="productView-description"><h2>Description</h2><p>Tested on the coast by people who paddle every week.</p><ul><li><strong>Material:</strong> {p["raw"]}</li><li><strong>Warranty:</strong> 5 years</li></ul></article></div>'
            f'<h2>Customers also viewed</h2>{card(items[(i + 8) % 57])}{card(items[(i + 30) % 57])}'),
            f'<meta property="og:type" content="product"><meta property="og:title" content="{p["title"]}"><meta property="og:image" content="{base}/images/stencil/1280x1280/{p["image"]}"><meta property="product:price:amount" content="{p["price"]:.2f}">'
            f'<meta property="product:price:currency" content="NZD"><meta property="og:availability" content="{"instock" if p["available"] else "oos"}">')
    for c in made:
        parts = chunks([p for p in items if p["category"] == c], 8)
        for n, part in enumerate(parts, 1):
            links = "".join(f'<li class="pagination-item"><a class="pagination-link" href="{base}/{plain(c)}/?page={k}">{k}</a></li>' for k in range(1, len(parts) + 1))
            ahead = f'<link rel="next" href="{base}/{plain(c)}/?page={n + 1}">' if n < len(parts) else ""
            pages[f"/{plain(c)}/?page={n}"] = shell(c, f'<h1 class="page-heading">{c}</h1><ul class="productGrid">{"".join(f"<li>{card(p)}</li>" for p in part)}</ul><ul class="pagination-list">{links}</ul>', ahead)
        pages[f"/{plain(c)}/"] = pages[f"/{plain(c)}/?page=1"]
    return Store("tidalfork", host, "/", "dev", items, pages)


# --- sites that sell nothing ----------------------------------------------

def f6() -> Store:
    rng, host, rows, pages = random.Random("skyfall"), "skyfallcatalogue.example", [], {}
    names = [a + b for a in "Arn Bel Cor Dun Esk Fal Gar Hol Ister Jor".split() for b in "vik mere stad dorf by ham".split()]
    lands = ["Austria", "Chile", "Finland", "Mali", "Namibia", "Oman", "Poland"]
    for i, name in enumerate(rng.sample(names, 58)):
        rows.append({"name": name, "country": lands[i * len(lands) // 58], "year": str(rng.randrange(1802, 2021)), "class": rng.choice(["Iron IIAB", "Iron IVA", "H5", "L6", "LL4", "Eucrite", "Pallasite"]),
                     "mass": "" if i % 13 == 6 else rng.choice([f"{rng.randrange(40, 990)} g", f"{rng.randrange(11, 940) / 10} kg"])})
    parts = chunks(rows, 20)
    where = lambda n: "/list/index.html" if n == 1 else f"/list/index{n}.html"  # noqa: E731
    for n, part in enumerate(parts, 1):
        body = ""
        for land in lands:
            lines = "".join(f'<div class="ln"><div class="c1"><i>{r["name"]}</i></div><div class="c2">{r["year"]}</div><div class="c3">{r["class"]}</div><div class="c4">{r["mass"]}</div></div>' for r in part if r["country"] == land)
            body += f'<h2 class="land">{land}</h2><div class="ln hd"><div class="c1">Meteorite</div><div class="c2">Year found</div><div class="c3">Class</div><div class="c4">Total mass</div></div>{lines}' if lines else ""
        around = " | ".join(f"<b>{k}</b>" if k == n else f'<a href="{where(k)[6:]}">{k}</a>' for k in range(1, len(parts) + 1))
        pages[where(n)] = doc("en", "<title>Skyfall Catalogue: full list</title><style>.ln{display:flex}.c1{width:14em}</style>", (
            '<body bgcolor="#ffffff"><div id="top"><a href="/">Skyfall Catalogue</a> - <a href="/about.html">About</a> - <a href="/list/index.html">Full list</a></div><h1>Full list, by country</h1>'
            f'<p>The catalogue holds {len(rows)} meteorites. Last revised 3 May 2026.</p><p>Pages: {around}</p>{body}<p>Pages: {around}</p>'
            '<div id="side"><h3>Classes in short</h3><ul><li>H, L, LL: ordinary chondrites</li><li>Iron: metal throughout</li></ul></div><address>Kept by volunteers</address></body>'))
    pages["/"] = doc("en", "<title>Skyfall Catalogue</title>", '<body><h1>Skyfall Catalogue</h1><p>Stones and irons that fell from the sky.</p><a href="/list/index.html">Full list</a> <a href="/about.html">About</a></body>')
    pages["/about.html"] = doc("en", "<title>About</title>", '<body><h1>About</h1><p>Started in 1998 as a card index.</p><a href="/">Home</a></body>')
    return Store("skyfall", host, "/list/index.html", "dev", rows, pages, kind="records", columns=list(rows[0]), what="meteorite")


def f7() -> Store:
    rng, host, rows, pages = random.Random("lowmark"), "lowmark-trials.example", [], {}
    ills = ["asthma", "migraine", "eczema", "gout", "insomnia", "psoriasis", "tinnitus", "sciatica", "hay fever"]
    ways = ["Breathing exercises for", "Low-dose melorin in", "Weekly coaching for", "Diet and", "A phone app for", "Early treatment of"]
    pairs = rng.sample([(w, c) for w in ways for c in ills], 52)
    for i, (way, ill) in enumerate(pairs):
        rows.append({"title": f"{way} {ill}", "condition": ill.capitalize(), "phase": f"Phase {rng.randrange(1, 5)}" if i % 5 else "", "status": rng.choice(["Recruiting", "Recruiting", "Not yet recruiting", "Completed", "Suspended"]),
                     "participants": rng.randrange(24, 880), "sponsor": rng.choice(["Lowmark University Hospital", "Eastfen Health Trust", "Corran Institute", "Ashby Medical School"]),
                     "start_date": f"{rng.randrange(1, 29)} {rng.choice(['February', 'May', 'June', 'October'])} {rng.randrange(2023, 2028)}"})
    codes = [f"LMR{100300 + 17 * i}" for i in range(52)]

    def shell(title: str, body: str) -> str:
        return doc("en-GB", f"<title>{title} : Lowmark Trials Register</title>", (
            '<body><a class="skip-link" href="#main">Skip to main content</a><div class="cookie-banner" role="region"><p>We use essential cookies only.</p></div><header><a href="/">Lowmark Trials Register</a>'
            '<form action="/studies" role="search"><input name="q" type="search"><button>Search</button></form><nav><a href="/studies">Browse studies</a> <a href="/taking-part">Taking part</a></nav></header>'
            f'<div id="main">{body}</div><footer><p>Funded by the Lowmark Research Board. Updated nightly.</p></footer></body>'))
    pages["/"] = shell("Home", '<h1>Find a clinical trial</h1><p>52 studies are registered.</p><a href="/studies">Browse studies</a>')
    pages["/taking-part"] = shell("Taking part", "<h1>Taking part</h1><p>Ask your doctor before you apply.</p>")
    for i, r in enumerate(rows):
        field = lambda k, v: f'<div class="field"><div class="field__label" id="{plain(k)}">{k}</div><div class="field__item" aria-labelledby="{plain(k)}">{v}</div></div>'  # noqa: E731
        others = "".join(f'<li><a href="/studies/{codes[j]}">{rows[j]["title"]}</a><br><span class="tag">{rows[j]["status"]}</span> {rows[j]["sponsor"]}</li>' for j in ((i + 3) % 52, (i + 17) % 52, (i + 40) % 52))
        design = field("Phase", r["phase"]) if r["phase"] else ""
        pages[f"/studies/{codes[i]}"] = shell(r["title"], (
            f'<p class="back"><a href="/studies">Back to results</a></p><article><p class="ref">{codes[i]}</p><h1>{r["title"]}</h1><p><span class="tag">{r["status"]}</span></p>'
            f'<h2>Overview</h2>{field("Condition", r["condition"])}{field("Sponsor", r["sponsor"])}<h2>Study design</h2>{design}{field("Target number of participants", r["participants"])}{field("Age range", "18 to 75")}'
            f'<h2>Dates</h2>{field("Registered", f"{i % 27 + 1} January 2023")}{field("Start date", r["start_date"])}<h2>Contact</h2><p>Trials office, 01632 960 {100 + i}</p></article><aside><h2>Studies you may also want</h2><ul>{others}</ul></aside>'))
    for start in range(0, 52, 10):
        found = "".join(f'<div class="search-result"><h3><a href="/studies/{codes[i]}">{rows[i]["title"]}</a></h3><p>{codes[i]} &middot; {rows[i]["status"]}</p></div>' for i in range(start, min(52, start + 10)))
        before = f'<a href="/studies?start={start - 10}">Previous 10</a>' if start else ""
        after = f'<a href="/studies?start={start + 10}">Next 10</a>' if start + 10 < 52 else ""
        pages[f"/studies?start={start}"] = shell("Browse studies", f'<h1>Browse studies</h1><p>Showing {start + 1} to {min(52, start + 10)} of 52</p>{found}<nav aria-label="Results">{before} {after}</nav>')
    pages["/studies"] = pages["/studies?start=0"]
    return Store("lowmark", host, "/studies", "dev", rows, pages, kind="records", columns=list(rows[0]), what="clinical trial")


def f8() -> Store:
    rng, host, rows, pages = random.Random("embruns"), "festival-embruns.example", [], {}
    titles = ["Avant la marée", "Autour du phare", "Brume légère", "Berceuse pour un port", "Ce que dit le vent", "Carnet de pluie", "Dernier bac", "Demain les îles", "Entre deux digues", "Encre bleue", "Fenêtre sur cale",
              "Grand large", "Hiver à quai", "Le pêcheur d'ombres", "La maison de sel", "Marcher sur l'eau", "Minuit au chantier", "Nos étés courts", "Petite houle", "Quatre voiles", "Retour à Kerloc", "Sous la jetée", "Sept vagues", "Tempête douce", "Une île de trop"]
    first, last = "Anouk Basile Clémence Elias Inès Jonas Maud Naïm Oriane Théo".split(), "Arvel Brossec Calvenn Dorval Ferrand Kermadec Lisoire Morvane Pellan Tissier".split()
    for i, t in enumerate(titles):
        rows.append({"title": t, "director": f"{rng.choice(first)} {rng.choice(last)}", "country": rng.choice(["France", "Belgique", "Canada", "Islande", "Sénégal", "Portugal"]), "year": str(rng.randrange(2024, 2027)),
                     "length": f"{rng.randrange(62, 148)} min", "award": {2: "Grand Prix", 9: "Prix du public", 14: "Prix du jury", 21: "Mention spéciale"}.get(i, "")})
    letters = sorted({t[0] for t in titles})
    abc = "".join(f'<a href="/films/lettre/{x.lower()}">{x}</a>' if x in letters else f"<span>{x}</span>" for x in "ABCDEFGHIJKLMNOPQRSTUVWXYZ")

    def shell(title: str, body: str) -> str:
        return doc("fr", f"<title>{E(title)} — Festival des Embruns</title><style>:root{{--mer:#024}}</style>", (
            '<body><div class="bandeau">Du 4 au 9 mai 2027 · 12 € la séance, 60 € le pass</div><header><a href="/">Festival des Embruns</a><nav><ul><li><a href="/films">Films</a></li><li><a href="/infos">Infos pratiques</a></li></ul></nav></header>'
            f'{body}<footer><p>Association Les Embruns, 3 quai du Bac</p></footer></body>'))
    pages.update({"/": shell("Accueil", '<h1>11<sup>e</sup> édition</h1><p>25 films, 6 jours.</p><a href="/films">Tous les films</a>'), "/infos": shell("Infos pratiques", "<h1>Infos pratiques</h1><p>Billetterie ouverte dès 10 h.</p>"),
                  "/films": shell("Films", f'<h1>Films de A à Z</h1><p>Choisissez une lettre.</p><div class="abecedaire">{abc}</div>')})
    for x in letters:
        some = "".join(f'<li><a href="/film/{plain(r["title"])}"><em>{E(r["title"])}</em></a> <small>{r["director"]}</small></li>' for r in rows if r["title"][0] == x)
        pages[f"/films/lettre/{x.lower()}"] = shell(f"Films : {x}", f'<div class="abecedaire">{abc}</div><h1>Films : {x}</h1><ul class="films">{some}</ul>')
    for i, r in enumerate(rows):
        near = rows[(i + 6) % 25]
        prize = f'<p class="palme">★ <span>{r["award"]}</span></p>' if r["award"] else ""
        pages[f"/film/{plain(r['title'])}"] = shell(r["title"], (
            f'<main class="film"><img src="/affiches/{plain(r["title"])}.jpg" alt="Affiche">{prize}<h1>{E(r["title"])}</h1><p class="de">Un film de <strong>{r["director"]}</strong></p>'
            f'<ul class="fiche"><li>{r["country"]}</li><li>{r["year"]}</li><li>{r["length"]}</li><li>VO sous-titrée français</li></ul><div class="synopsis"><p>Dans un port hors saison, une rencontre change le cours de l\'hiver.</p></div>'
            f'<h2>Séances</h2><table><tr><td>{4 + i % 6} mai</td><td>{14 + i % 7} h 30</td><td>Salle {i % 3 + 1}</td></tr><tr><td>9 mai</td><td>10 h</td><td>Le Môle</td></tr></table></main>'
            f'<aside><h2>À voir aussi</h2><a href="/film/{plain(near["title"])}">{E(near["title"])}</a><p>{near["director"]}, {near["country"]}, {near["length"]}</p></aside>'))
    return Store("embruns", host, "/films", "dev", rows, pages, kind="records", columns=list(rows[0]), what="film")


def f9() -> Store:
    rng, host, rows, pages = random.Random("harrowmere"), "harrowmere-college.example", [], {}
    units = ["Botany", "Economics", "Fine Art", "History", "Mathematics", "Music"]
    first, last = "Ada Bram Celia Dov Edda Femi Gwen Hal Isla Joss Kit Leda".split(), "Abbot Birch Crane Dray Elwin Frost Garrow Hythe".split()
    for i, (a, b) in enumerate(rng.sample([(a, b) for a in first for b in last], 47)):
        rows.append({"name": f"{a} {b}", "role": rng.choice(["Professor", "Senior Lecturer", "Lecturer", "Research Fellow", "Technician", "Department Manager"]), "department": units[i % 6],
                     "office": f"{rng.choice(['Orchard House', 'Mill Building', 'North Wing'])} {rng.randrange(1, 4)}.{rng.randrange(10, 40)}", "phone": "" if i % 8 == 3 else f"01632 960{rng.randrange(200, 999)}"})

    def shell(title: str, crumbs: list, body: str) -> str:
        trail = " <span>›</span> ".join(f'<a href="{u}">{t}</a>' if u else f"<span>{t}</span>" for t, u in [("Home", "/"), *crumbs])
        return doc("en-GB", f"<title>{title} | Harrowmere College</title>", (
            '<body class="no-js"><div class="masthead"><a href="/">Harrowmere College</a><ul><li><a href="/study">Study</a></li><li><a href="/people">Our people</a></li></ul></div>'
            f'<div class="trail">{trail}</div>{body}<div class="colophon"><p>Switchboard 01632 960100</p><p>Harrowmere College, Mill Lane</p></div></body>'))
    pages["/"] = shell("Home", [], '<h1>Harrowmere College</h1><p>Open day on 6 March.</p><a href="/people">Our people</a>')
    pages["/study"] = shell("Study", [("Study", "")], "<h1>Study</h1><p>Applications close in January.</p>")
    pages["/people"] = shell("Our people", [("Our people", "")], "<h1>Our people</h1><p>Choose a department.</p><ul>" + "".join(f'<li><a href="/people/{plain(u)}">{u}</a> ({sum(r["department"] == u for r in rows)})</li>' for u in units) + "</ul>")
    for u in units:
        staff = [r for r in rows if r["department"] == u]
        people = "".join(f'<a class="person" href="/people/{plain(u)}/{plain(r["name"])}"><img src="/portraits/blank.svg" alt=""><span>{r["name"]}</span><span>{r["role"]}</span></a>' for r in staff)
        pages[f"/people/{plain(u)}"] = shell(u, [("Our people", "/people"), (u, "")], f"<h1>{u}</h1><p>The department office is open from 9 to 4.</p><section>{people}</section>")
        for k, r in enumerate(staff):
            mate = staff[(k + 1) % len(staff)]
            phone = f'<li><svg class="icon"><use href="#phone"/></svg><a class="p-tel" href="tel:+44{r["phone"][1:].replace(" ", "")}">{r["phone"]}</a></li>' if r["phone"] else ""
            pages[f"/people/{plain(u)}/{plain(r['name'])}"] = shell(r["name"], [("Our people", "/people"), (u, f"/people/{plain(u)}"), (r["name"], "")], (
                f'<div class="h-card"><h1 class="p-name">{r["name"]}</h1><p class="lead"><span class="p-job-title">{r["role"]}</span>, <span class="p-org">{u}</span></p><ul class="contact">'
                f'<li><svg class="icon"><use href="#pin"/></svg><span class="visually-hidden">Office</span> <span class="p-locality">{r["office"]}</span></li>{phone}</ul><h2>About</h2><p>Joined the college in {1995 + k * 3}. Office hours by appointment.</p></div>'
                f'<div class="colleagues"><h2>Colleagues</h2><p><a href="/people/{plain(u)}/{plain(mate["name"])}">{mate["name"]}</a>, {mate["role"]}</p></div>'))
    return Store("harrowmere", host, "/people", "dev", rows, pages, kind="records", columns=list(rows[0]), what="staff member")


# --- a store that changed its look ----------------------------------------

def f10() -> Store:
    host, old = "wickandweft.example", woo_items("wick", 45)
    base, new = f"http://{host}", moved_prices(old)
    gbp = lambda v: f"£{v:,.2f}"  # noqa: E731

    def shell(title: str, body: str) -> str:
        return doc("en-GB", f"<title>{title} · Wick &amp; Weft</title><link rel='stylesheet' href='/wp-content/themes/hearth/style.css'>", (
            '<body class="wp-site-blocks"><header class="wp-block-group"><p class="wp-block-site-title"><a href="/">Wick &amp; Weft</a></p><nav><a href="/shop/">Shop</a><a href="/journal/">Journal</a></nav></header>'
            f'{body}<footer class="wp-block-group"><p>Free UK delivery over £75.00</p></footer></body>'))
    pages = {"/": shell("Home", '<div class="wp-block-cover"><h2>A new look, the same looms</h2><a href="/shop/">Shop everything</a></div>'), "/journal/": shell("Journal", "<h1>Journal</h1><p>We moved to a bigger mill.</p>")}
    for i, p in enumerate(new):
        q = new[(i + 11) % 45]
        was = f'<small>was <s>{gbp(p["price_original"])}</s></small>' if p["price_original"] else ""
        chips = lambda name, vals: f'<fieldset><legend>{name}</legend>' + "".join(f'<label class="chip"><input type="radio" name="{name.lower()}" value="{v}"> {v}</label>' for v in vals) + "</fieldset>"  # noqa: E731
        pages[f"/product/{p['slug']}/"] = shell(p["title"], (
            f'<main><p class="eyebrow"><a href="/shop/">Shop</a> → <a href="/shop/" rel="tag">{p["category"]}</a></p><figure class="wp-block-image"><img src="{base}/wp-content/uploads/{p["image"]}" alt="{p["title"]}"></figure>'
            f'<h1 class="wp-block-post-title">{p["title"]}</h1><div class="cost"><data value="{p["price"]:.2f}">{gbp(p["price"])}</data> {was}</div>{chips("Colour", p["colors"])}{chips("Size", p["sizes"])}'
            f'<p class="state">{"In stock, ships in two days" if p["available"] else "Sold out"}</p><div class="wp-block-columns"><div><h3>Made of</h3><p>{p["raw"]}</p></div><div><h3>Cushion pad</h3><p>100% feather</p></div>'
            f'<div><h3>Model</h3><p>{p["style_ref"]}</p></div></div></main><section class="pairs"><h2>Pairs well with</h2><a href="/product/{q["slug"]}/">{q["title"]}</a> <data value="{q["price"]:.2f}">{gbp(q["price"])}</data></section>'))
    parts = chunks(new, 18)
    for n, part in enumerate(parts, 1):
        links = "".join(f'<li class="wp-block-post"><h2><a href="/product/{p["slug"]}/">{p["title"]}</a></h2><p>{gbp(p["price"])}</p></li>' for p in part)
        after = f'<a class="wp-block-query-pagination-next" href="/shop/?query-page={n + 1}">Next page</a>' if n < len(parts) else ""
        pages[f"/shop/?query-page={n}"] = shell("Shop", f'<main><h1>Everything we weave</h1><ul class="wp-block-post-template">{links}</ul>{after}</main>')
    pages["/shop/"] = pages["/shop/?query-page=1"]
    pages["/sitemap_index.xml"] = index([f"{base}/page-sitemap.xml", f"{base}/product-sitemap.xml"])
    pages["/page-sitemap.xml"] = sitemap([f"{base}/", f"{base}/shop/", f"{base}/journal/"])
    pages["/product-sitemap.xml"] = sitemap([f"{base}/product/{p['slug']}/" for p in new])
    return Store("wickweft", host, "/", "dev", new, pages, kind="repair", robots=f"User-agent: *\nDisallow: /cart/\nSitemap: {base}/sitemap_index.xml\n", old_parser=WOO_PARSER, old_truth=old,
                 correction={"slug": old[4]["slug"], "field": "composition", "value": old[4]["raw"], "why": "the cushion pad was read as the fabric"},
                 notes="Reads the product table; the cushion pad row is not the fabric.")


BUILDERS = [f1, f2, f3, f4, f5, f6, f7, f8, f9, f10]
