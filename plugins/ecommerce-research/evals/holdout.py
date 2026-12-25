"""A second held-out set: made-up websites written by someone who has not seen the scraper.

Same format as `stores.py`. Do not read these sites, or the runs on them, while tuning.
"""

from __future__ import annotations

import json
import random
import re

from stores import WOO_PARSER, E, Store, catalogue, index, money, moved_prices, sitemap, woo_items

NBSP = "\u00a0"


def shell(title: str, top: str, main: str, foot: str, lang: str, head: str = "") -> str:
    return (f'<!DOCTYPE html>\n<html lang="{lang}">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{E(title)}</title>\n{head}\n</head>\n<body>\n{top}\n{main}\n{foot}\n</body>\n</html>\n")


def links(some: list[tuple[str, str]], cls: str = "") -> str:
    attr = f' class="{cls}"' if cls else ""
    return "".join(f'<li{attr}><a href="{href}">{E(label)}</a></li>' for href, label in some)


def gaps(items: list[dict], no_ref: int, no_fabric: int) -> list[dict]:
    """A few products whose owner forgot the reference or the fabric."""
    return [{**p, "style_ref": None if i % no_ref == no_ref - 1 else p["style_ref"],
             **({"raw": "", "fibres": None} if i % no_fabric == no_fabric - 1 else {})} for i, p in enumerate(items)]


def chunks(rows: list, size: int) -> list[list]:
    return [rows[i:i + size] for i in range(0, len(rows), size)]


def f1() -> Store:
    host = "szafanawislana.example"
    base, pages = f"http://{host}", {}
    items = gaps(catalogue("wisla", 52, {"Sukienki": "Sukienka", "Koszule": "Koszula", "Marynarki": "Marynarka", "Spódnice": "Spódnica"},
                           ["Biały", "Czarny", "Granatowy", "Zielony"], ["34", "36", "38", "40"],
                           [("Materiał: 70% wełna, 30% poliester. Podszewka: 100% wiskoza", {"wełna": 70, "poliester": 30}), ("100% bawełna", {"bawełna": 100}),
                            ("Materiał: 55% len, 45% bawełna", {"len": 55, "bawełna": 45})], "PLN", 119, 1690, "SN-{}"), 13, 17)
    cats = {"Sukienki": "10-sukienki", "Koszule": "11-koszule", "Marynarki": "12-marynarki", "Spódnice": "13-spodnice"}
    info = [("/content/1-dostawa", "Dostawa"), ("/content/2-regulamin", "Regulamin"), ("/content/4-o-nas", "O nas")]
    top = (f'<header id="header"><a href="/"><img class="logo img-fluid" src="{base}/img/logo-1700.jpg" alt="Szafa"></a><ul class="top-menu" id="top-menu">'
           + links([(f"/{path}", name) for name, path in cats.items()], "category") + '</ul><div class="blockcart">Koszyk (0) 0,00 zł</div></header>')
    foot = ('<footer id="footer"><ul>' + links(info) + '</ul><p>Darmowa dostawa od 299,00 zł</p></footer><div id="cookies">Ta strona używa plików cookie. <button>Zgadzam się</button></div>')
    zl = lambda v: money(v, NBSP) + NBSP + "zł"  # noqa: E731
    path = {p["slug"]: f"/{cats[p['category']].split('-')[1]}/{210 + i}-{p['slug']}.html" for i, p in enumerate(items)}

    def card(p: dict) -> str:
        was = f'<span class="regular-price" aria-label="Cena podstawowa">{zl(p["price_original"])}</span>' if p["price_original"] else ""
        return (f'<div class="js-product product"><article class="product-miniature js-product-miniature"><a href="{base}{path[p["slug"]]}" class="thumbnail product-thumbnail">'
                f'<img src="{base}/img/home/{p["image"]}" alt=""></a><h2 class="h3 product-title"><a href="{base}{path[p["slug"]]}">{E(p["title"])}</a></h2>'
                f'<div class="product-price-and-shipping">{was}<span class="price">{zl(p["price"])}</span></div></article></div>')

    for i, p in enumerate(items):
        sale = p["price_original"]
        crumbs = "".join(f'<li><a href="{h}"><span>{E(n)}</span></a></li>' for h, n in [("/", "Strona główna"), (f"/{cats[p['category']]}", p["category"])])
        price = (f'<div class="product-discount"><span class="regular-price">{zl(sale)}</span></div>' if sale else "") + (
            f'<div class="current-price"><span class="current-price-value" content="{p["price"]}">{zl(p["price"])}</span>'
            + ('<span class="discount discount-percentage">Oszczędzasz 30%</span>' if sale else "") + '</div><div class="tax-shipping-delivery-label">Brutto</div>'
            + (f'<p class="lowest-price">Najniższa cena z 30 dni przed obniżką: {zl(round(sale * 0.9, 2))}</p>' if sale else ""))
        colors = "".join(f'<li class="float-xs-left input-container"><label aria-label="{c}"><input class="input-color" type="radio" name="group[2]" value="{8 + n}" title="{c}"><span class="color"></span></label></li>'
                         for n, c in enumerate(p["colors"]))
        sizes = "".join(f'<option value="{n}" title="{s}">{s}</option>' for n, s in enumerate(p["sizes"], 1))
        stock = '<i class="material-icons rtl-no-flip product-available">&#xE5CA;</i> W magazynie' if p["available"] else '<i class="material-icons product-unavailable">&#xE14B;</i> Obecnie brak na stanie'
        ref = f'<div class="product-reference"><label class="label">Indeks</label> <span>{p["style_ref"]}</span></div>' if p["style_ref"] else ""
        sheet = "".join(f'<dt class="name">{k}</dt><dd class="value">{E(v)}</dd>' for k, v in [("Skład", p["raw"]), ("Pielęgnacja", "Prać w 30°C"), ("Fason", "Regularny")] if v)
        ld = {"@context": "https://schema.org/", "@type": "Product", "name": p["title"], "category": p["category"], "image": f"{base}/img/large/{p['image']}", "offers": {
            "@type": "Offer", "priceCurrency": "PLN", "price": p["price"], "availability": "https://schema.org/" + ("InStock" if p["available"] else "OutOfStock")}}
        others = "".join(card(items[(i + k) % len(items)]) for k in (4, 9, 14))
        pages[path[p["slug"]]] = shell(f"{p['title']} - Szafa nad Wisłą", top, (
            f'<nav class="breadcrumb"><ol>{crumbs}<li><span>{E(p["title"])}</span></li></ol></nav><section id="main"><div class="product-cover"><img class="js-qv-product-cover" src="{base}/img/large/{p["image"]}"></div>'
            f'<h1 class="h1">{E(p["title"])}</h1><div class="product-prices js-product-prices">{price}</div><div class="product-variants"><div class="clearfix product-variants-item"><span class="control-label">Kolor</span><ul id="group_2">{colors}</ul></div>'
            f'<div class="clearfix product-variants-item"><span class="control-label">Rozmiar</span><select id="group_1" name="group[1]">{sizes}</select></div></div><span id="product-availability">{stock}</span>'
            f'<div class="tab-pane" id="product-details">{ref}<section class="product-features"><p class="h6">Opis</p><dl class="data-sheet">{sheet}</dl></section></div>'
            f'<section class="featured-products"><h2>Klienci kupili również:</h2><div class="products">{others}</div></section></section>'), foot, "pl", f'<script type="application/ld+json">{json.dumps(ld)}</script>')
    for name, cat in cats.items():
        parts = chunks([p for p in items if p["category"] == name], 5)
        for n, part in enumerate(parts, 1):
            numbers = "".join(f'<li{" class=current" if k == n else ""}><a rel="nofollow" href="{base}/{cat}?page={k}" class="js-search-link">{k}</a></li>' for k in range(1, len(parts) + 1))
            after = f'<li><a rel="next" href="{base}/{cat}?page={n + 1}" class="next js-search-link">Następny</a></li>' if n < len(parts) else ""
            pages[f"/{cat}?page={n}"] = shell(name, top, f'<section id="products"><h1>{name}</h1><p>Liczba produktów: {sum(map(len, parts))}.</p><div class="products row">{"".join(map(card, part))}</div>'
                                              f'<nav class="pagination"><ul class="page-list">{numbers}{after}</ul></nav></section>', foot, "pl")
        pages[f"/{cat}"] = pages[f"/{cat}?page=1"]
    pages["/"] = shell("Szafa nad Wisłą", top, '<section id="content"><div class="carousel"><h2>Zimowa wyprzedaż do -30%</h2></div><h2>Popularne produkty</h2>' + "".join(map(card, items[:4])) + "</section>", foot, "pl")
    for href, label in info:
        pages[href] = shell(label, top, f"<section><h1>{label}</h1><p>Zwroty przyjmujemy przez 30 dni.</p></section>", foot, "pl")
    return Store("szafa", host, "/", "holdout", items, pages, robots="User-agent: *\nDisallow: /koszyk\nDisallow: /*?order=\n")


def f2() -> Store:
    host = "fjallsida.example"
    base, pages = f"http://{host}", {}
    items = gaps(catalogue("fjall", 48, {"Klänningar": "Klänning", "Koftor": "Kofta", "Skjortor": "Skjorta"}, ["Blå", "Grön", "Svart", "Vit"], ["XS", "S", "M", "L"],
                           [("Yttertyg: 100% ull. Foder: 100% viskos", {"ull": 100}), ("60% bomull, 40% lin", {"bomull": 60, "lin": 40}),
                            ("Yttertyg: 75% ull, 25% polyamid. Foder: 100% polyester", {"ull": 75, "polyamid": 25})], "SEK", 349, 3290, "FS{}"), 15, 19)
    menu = [("/alla-klader.html", "Alla kläder"), ("/kundservice", "Kundservice"), ("/hitta-butik", "Hitta butik")]
    top = ('<div class="page-wrapper"><header class="page-header"><div class="panel header"><ul class="header links"><li class="greet welcome">Fri frakt över 499,00 kr</li></ul></div>'
           '<nav class="navigation"><ul>' + links(menu, "level0 nav-1 level-top") + "</ul></nav></header>")
    foot = '<footer class="page-footer"><small class="copyright"><span>© Fjällsida AB</span></small></footer></div><div class="message global cookie"><p>Vi använder kakor för att förbättra din upplevelse.</p></div>'
    kr = lambda v: f'<span class="price">{money(v, NBSP)}{NBSP}kr</span>'  # noqa: E731

    def box(p: dict, n: int) -> str:
        now = f'<span id="product-price-{n}" data-price-amount="{p["price"]}" data-price-type="finalPrice" class="price-wrapper">{kr(p["price"])}</span>'
        if not p["price_original"]:
            return f'<div class="price-box price-final_price" data-product-id="{n}">{now}</div>'
        return (f'<div class="price-box price-final_price" data-product-id="{n}"><span class="special-price"><span class="price-label">Specialpris</span>{now}</span><span class="old-price"><span class="price-label">Ordinarie pris</span>'
                f'<span id="old-price-{n}" data-price-amount="{p["price_original"]}" data-price-type="oldPrice" class="price-wrapper">{kr(p["price_original"])}</span></span></div>')

    def tile(p: dict) -> str:
        return (f'<li class="item product product-item"><div class="product-item-info"><a href="{base}/{p["slug"]}.html" class="product photo product-item-photo"><img class="product-image-photo" src="{base}/media/catalog/product/cache/s/{p["image"]}" alt="{E(p["title"])}"></a>'
                f'<strong class="product name product-item-name"><a class="product-item-link" href="{base}/{p["slug"]}.html">{E(p["title"])}</a></strong>{box(p, 500 + items.index(p))}</div></li>')

    for i, p in enumerate(items):
        ids = [str(9000 + i * 10 + k) for k in range(3)] if p["available"] else []
        config = {"[data-role=swatch-options]": {"Magento_Swatches/js/swatch-renderer": {"jsonConfig": {"attributes": {
            "93": {"id": "93", "code": "color", "label": "Färg", "options": [{"id": str(50 + n), "label": c, "products": ids} for n, c in enumerate(p["colors"])]},
            "144": {"id": "144", "code": "size", "label": "Storlek", "options": [{"id": str(160 + n), "label": s, "products": ids} for n, s in enumerate(p["sizes"])]}},
            "currencyFormat": "%s\u00a0kr", "productId": str(500 + i)}}}}
        gallery = {"[data-gallery-role=gallery-placeholder]": {"mage/gallery/gallery": {"data": [{"full": f"{base}/media/catalog/product/{p['image']}", "isMain": True, "type": "image"}]}}}
        sku = f'<div class="product attribute sku"><strong class="type">Artikelnr</strong><div class="value" itemprop="sku">{p["style_ref"]}</div></div>' if p["style_ref"] else ""
        more = "".join(f'<tr><th class="col label" scope="row">{k}</th><td class="col data" data-th="{k}">{E(v)}</td></tr>' for k, v in [("Material", p["raw"]), ("Skötselråd", "Handtvätt 30°"), ("Passform", "Normal")] if v)
        stock = '<div class="stock available" title="Tillgänglighet"><span>I lager</span></div>' if p["available"] else '<div class="stock unavailable" title="Tillgänglighet"><span>Slut i lager</span></div>'
        related = "".join(tile(items[(i + k) % len(items)]) for k in (5, 11))
        pages[f"/{p['slug']}.html"] = shell(p["title"], top, (
            f'<div class="breadcrumbs"><ul class="items"><li class="item home"><a href="/">Hem</a></li><li class="item category"><a href="/alla-klader.html">Alla kläder</a></li><li class="item category7"><strong>{E(p["category"])}</strong></li><li class="item product"><strong>{E(p["title"])}</strong></li></ul></div>'
            f'<main id="maincontent" class="page-main"><div class="product-info-main"><h1 class="page-title"><span class="base" data-ui-id="page-title-wrapper">{E(p["title"])}</span></h1>{box(p, 500 + i)}'
            f'<span class="price-excluding-tax" data-label="Exkl. moms"><span data-price-amount="{p["price"] * 0.8:.2f}" data-price-type="basePrice" class="price-wrapper">{kr(p["price"] * 0.8)}</span></span>{stock}{sku}'
            f'<div class="swatch-opt" data-role="swatch-options"></div><script type="text/x-magento-init">{json.dumps(config)}</script></div><div class="product media"><script type="text/x-magento-init">{json.dumps(gallery)}</script></div>'
            f'<div class="additional-attributes-wrapper"><table class="data table additional-attributes" id="product-attribute-specs-table"><caption>Mer information</caption><tbody>{more}</tbody></table></div>'
            f'<div class="block related"><strong>Relaterade produkter</strong><ol class="products list items product-items">{related}</ol></div></main>'), foot, "sv", '<meta property="og:type" content="product"><meta property="product:price:currency" content="SEK">')
    parts = chunks(items, 9)
    for n, part in enumerate(parts, 1):
        pager = "".join(f'<li class="item current"><strong class="page"><span>{k}</span></strong></li>' if k == n else f'<li class="item"><a href="{base}/alla-klader.html?p={k}" class="page"><span>{k}</span></a></li>'
                        for k in range(max(1, n - 1), min(len(parts), n + 1) + 1))
        after = f'<li class="item pages-item-next"><a class="action next" href="{base}/alla-klader.html?p={n + 1}" title="Nästa"></a></li>' if n < len(parts) else ""
        pages[f"/alla-klader.html?p={n}"] = shell("Alla kläder", top, f'<main id="maincontent"><h1>Alla kläder</h1><p class="toolbar-amount" id="toolbar-amount"><span class="toolbar-number">{(n - 1) * 9 + 1}</span>-<span class="toolbar-number">{(n - 1) * 9 + len(part)}</span> av '
                                                  f'<span class="toolbar-number">{len(items)}</span></p><ol class="products list items product-items">{"".join(map(tile, part))}</ol><div class="pages"><ul class="items pages-items">{pager}{after}</ul></div></main>', foot, "sv")
    pages["/alla-klader.html"] = pages["/alla-klader.html?p=1"]
    pages["/"] = shell("Fjällsida", top, '<main><div class="widget block"><h2>Vinterrean är här</h2><a href="/alla-klader.html">Handla nu</a></div></main>', foot, "sv")
    for href, label in menu[1:]:
        pages[href] = shell(label, top, f"<main><h1>{label}</h1><p>Öppet vardagar 9-17.</p></main>", foot, "sv")
    return Store("fjallsida", host, "/alla-klader.html", "holdout", items, pages, robots="User-agent: *\nDisallow: /checkout/\nDisallow: /customer/\nDisallow: /catalogsearch/\n")


def f3() -> Store:
    host, pages = "redesdamare.example", {}
    items = gaps(catalogue("mare", 45, {"Redes": "Rede", "Almofadas": "Almofada", "Mantas": "Manta"}, ["Amarelo", "Azul", "Branco", "Vermelho"], ["P", "M", "G"],
                           [("Tecido 100% algodão.", {"algodão": 100}), ("Tecido 80% algodão, 20% poliéster. Forro 100% viscose.", {"algodão": 80, "poliéster": 20})], "BRL", 60, 1450), 9, 16)
    top = ('<table width="960" align="center" cellpadding="4"><tr><td colspan="2"><a href="/index.html"><img src="/imagens/topo.gif" border="0" alt="Redes da Maré"></a></td></tr><tr><td width="160" valign="top" bgcolor="#eeeeee"><b>Menu</b><br>'
           '<a href="/index.html">Início</a><br><a href="/loja/pag1.html">Loja</a><br><a href="/quem-somos.html">Quem somos</a><br><a href="/contato.html">Contato</a><br><br><small>Frete fixo R$ 25,00</small></td><td valign="top">')
    foot = '</td></tr><tr><td colspan="2" align="center"><font size="1">Ateliê Redes da Maré. Usamos cookies para contar visitas.</font></td></tr></table>'
    rs = lambda v: f"R$ {money(v)}"  # noqa: E731
    parts = chunks(items, 8)
    for i, p in enumerate(items):
        price = f'De <strike>{rs(p["price_original"])}</strike> por <b>{rs(p["price"])}</b>' if p["price_original"] else f'<b>{rs(p["price"])}</b>'
        colors = p["colors"][0] if len(p["colors"]) == 1 else ", ".join(p["colors"][:-1]) + " e " + p["colors"][-1]
        ref = f'Código da peça: {p["style_ref"]}<br>' if p["style_ref"] else ""
        stock = "Pronta entrega" if p["available"] else '<font color="red"><b>ESGOTADO</b></font>'
        others = "".join(f'<td align="center"><a href="{o["slug"]}.html"><img src="/fotos/mini/{o["image"]}" width="80"></a><br><font size="2">{E(o["title"])}<br>{rs(o["price"])}</font></td>' for o in (items[(i + 7) % 45], items[(i + 20) % 45]))
        pages[f"/loja/{p['slug']}.html"] = shell(f"{p['title']} | Redes da Maré", top, (
            f'<font size="2"><a href="pag{i // 8 + 1}.html">Loja</a> &raquo; {p["category"]} &raquo; {E(p["title"])}</font><h1>{E(p["title"])}</h1><table><tr><td><a href="/fotos/{p["image"]}"><img src="/fotos/{p["image"]}" width="380" border="0"></a></td>'
            f'<td valign="top"><p>{price}<br><small>ou 3x de {rs(p["price"] / 3)} sem juros</small></p><p>{ref}Cores: {colors}<br>Tamanhos: {" / ".join(p["sizes"])}<br>{stock}</p></td></tr></table>'
            f'<p>Peça feita à mão no tear, por isso cada uma sai um pouco diferente. {p["raw"]} Lavar com água fria.</p><hr><b>Veja também</b><table><tr>{others}</tr></table>'), foot, "pt-BR")
    for n, part in enumerate(parts, 1):
        numbers = " | ".join(f"<b>{k}</b>" if k == n else f'<a href="pag{k}.html">{k}</a>' for k in range(1, len(parts) + 1))
        rows = "".join(f'<tr><td><img src="/fotos/mini/{p["image"]}" width="80"></td><td><a href="{p["slug"]}.html">{E(p["title"])}</a></td><td align="right">{rs(p["price"])}</td></tr>' for p in part)
        pages[f"/loja/pag{n}.html"] = shell("Loja | Redes da Maré", top, f"<h2>Nossa loja</h2><p>{len(items)} peças</p><table border=\"0\">{rows}</table><p>Página: {numbers}</p>", foot, "pt-BR")
    pages["/index.html"] = pages["/"] = shell("Redes da Maré", top, '<h1>Bem-vindo!</h1><p>Promoção de verão: peças com 30% de desconto.</p><p><a href="/loja/pag1.html">Entrar na loja</a></p>', foot, "pt-BR")
    pages["/quem-somos.html"] = shell("Quem somos", top, "<h1>Quem somos</h1><p>Tecemos desde 1987.</p>", foot, "pt-BR")
    pages["/contato.html"] = shell("Contato", top, "<h1>Contato</h1><p>Escreva para o ateliê.</p>", foot, "pt-BR")
    return Store("mare", host, "/", "holdout", items, pages, robots="User-agent: *\nDisallow: /admin/\n")


def f4() -> Store:
    host = "gurtundgrat.example"
    base, pages = f"http://{host}", {}
    items = gaps(catalogue("grat", 46, {"Rucksäcke": "Rucksack", "Taschen": "Tasche", "Gürtel": "Gürtel"}, ["Anthrazit", "Cognac", "Olive", "Schwarz"], ["Klein", "Mittel", "Gross"],
                           [("Aussenmaterial: 100% Rindsleder, Innenfutter: 100% Baumwolle", {"rindsleder": 100}), ("Aussenmaterial: 65% Baumwolle, 35% Polyester, Innenfutter: 100% Nylon", {"baumwolle": 65, "polyester": 35})],
                           "CHF", 39, 1390, "GG-{}"), 14, 12)
    chf = lambda v: f"CHF {money(v, '’', '.')}"  # noqa: E731
    cent = lambda v: {"type": "centPrecision", "currencyCode": "CHF", "centAmount": round(v * 100), "fractionDigits": 2}  # noqa: E731
    top = '<header class="sticky top-0 z-50 flex px-6"><a class="font-semibold" href="/">Gurt &amp; Grat</a><nav class="flex gap-4"><a href="/shop">Shop</a><a href="/journal/lederpflege">Journal</a><a href="/versand">Versand</a></nav></header>'
    foot = '<footer class="px-6 py-12 text-sm"><p>Versand gratis ab CHF 100.00</p><p>© Gurt &amp; Grat</p></footer><div role="dialog" class="fixed bottom-0">Wir verwenden Cookies. <button>Alle akzeptieren</button></div>'

    def flight(*lines: object) -> str:
        return "<script>(self.__next_f=self.__next_f||[]).push([0])</script>" + "".join(
            f"<script>self.__next_f.push([1,{json.dumps(f'{n + 4:x}:' + json.dumps(['$', f'$L{n + 9:x}', None, x], ensure_ascii=False) + chr(10), ensure_ascii=False)}])</script>" for n, x in enumerate(lines))

    def brief(p: dict) -> dict:
        return {"name": p["title"], "slug": p["slug"], "price": {"value": cent(p["price_original"] or p["price"]), "discounted": {"value": cent(p["price"])} if p["price_original"] else None}}

    def tile(p: dict) -> str:
        return f'<a class="group block" href="/p/{p["slug"]}"><h3 class="mt-2 text-sm">{E(p["title"])}</h3><p class="text-sm text-neutral-500">{chf(p["price"])}</p></a>'

    for i, p in enumerate(items):
        others = [items[(i + k) % len(items)] for k in (2, 6, 13)]
        product = {**brief(p), "key": p["style_ref"], "categories": [{"name": "Alle Produkte", "slug": "shop"}, {"name": p["category"], "slug": "c"}], "images": [{"url": f"{base}/_media/{p['image']}", "dimensions": {"w": 1600, "h": 2000}}],
                   "variants": [{"id": n + 1, "attributes": {"farbe": c, "groesse": s}, "availability": {"isOnStock": p["available"], "availableQuantity": 6 if p["available"] else 0}} for n, (c, s) in enumerate((c, s) for c in p["colors"] for s in p["sizes"])],
                   "details": {"material": p["raw"] or None, "pflege": "Mit feuchtem Tuch reinigen", "garantie": "5 Jahre"}}
        cost = f'<span class="text-red-700">{chf(p["price"])}</span> <span class="line-through">{chf(p["price_original"])}</span>' if p["price_original"] else f"<span>{chf(p['price'])}</span>"
        pages[f"/p/{p['slug']}"] = shell(f"{p['title']} | Gurt & Grat", top, f'<main class="mx-auto grid max-w-7xl"><h1 class="text-3xl">{E(p["title"])}</h1><div class="text-xl">{cost}</div><!--$?--><template id="B:0"></template><div class="h-96 animate-pulse"></div><!--/$-->'
                                         f'<section><h2>Passt dazu</h2><div class="grid grid-cols-3">{"".join(map(tile, others))}</div></section></main>',
                                         foot + flight({"locale": "de-CH", "messages": {"addToCart": "In den Warenkorb", "soldOut": "Ausverkauft"}}, {"product": product}, {"title": "Passt dazu", "products": [brief(o) for o in others]}), "de-CH")
    pages["/shop"] = shell("Shop | Gurt & Grat", top, f'<main><h1>Alle Produkte</h1><p>{len(items)} Artikel</p><div class="grid grid-cols-4">{"".join(map(tile, items[:12]))}</div><button type="button">Mehr laden</button></main>',
                           foot + flight({"total": len(items), "limit": 12, "offset": 0, "results": [brief(p) for p in items[:12]]}), "de-CH")
    pages["/"] = shell("Gurt & Grat", top, '<main><section><h2>Gemacht für den Berg</h2><a href="/shop">Zum Shop</a></section></main>', foot, "de-CH")
    pages["/journal/lederpflege"] = shell("Lederpflege", top, "<main><article><h1>Leder richtig pflegen</h1><p>Zweimal im Jahr fetten.</p></article></main>", foot, "de-CH")
    pages["/versand"] = shell("Versand", top, "<main><h1>Versand</h1><p>Lieferung in 2 Tagen.</p></main>", foot, "de-CH")
    pages["/sitemap.xml"] = sitemap([f"{base}{x}" for x in ("/", "/shop", "/versand", "/journal/lederpflege")] + [f"{base}/p/{p['slug']}" for p in items])
    return Store("grat", host, "/shop", "holdout", items, pages, robots=f"User-Agent: *\nAllow: /\nDisallow: /api/\n\nSitemap: {base}/sitemap.xml\n")


def f5() -> Store:
    rng, host, rows, pages = random.Random("lettings"), "quaysidelets.example", [], {}
    streets, towns = ["Harbour Row", "Mill Lane", "Chapel Street", "Orchard Road", "Weir View"], ["Ballinore", "Castlemoy", "Dunrea", "Kilfinnan"]
    for i in range(50):
        rows.append({"address": f"{'Flat ' + str(i % 7 + 1) + ', ' if i % 3 == 0 else ''}{i + 3} {streets[i % 5]}", "town": rng.choice(towns), "rent": rng.randrange(84, 198) * 5, "bedrooms": rng.randrange(1, 5),
                     "area": rng.randrange(32, 140), "furnishing": rng.choice(["Furnished", "Unfurnished", "Part furnished"]), "energy_rating": "" if i % 8 == 5 else rng.choice(["A3", "B1", "B3", "C2", "D1", "E2"])})
    path = [f"/to-rent/{re.sub('[^a-z0-9]+', '-', (r['address'] + ' ' + r['town']).lower())}/{77000 + i * 13}" for i, r in enumerate(rows)]
    top = '<div class="topbar">Call us on 01 555 0148</div><header><a class="brand" href="/">Quayside Lets</a><nav><a href="/to-rent">To rent</a> <a href="/landlords">Landlords</a> <a href="/fees">Fees</a></nav></header>'
    foot = '<footer><p>Quayside Lets, 2 Pier Road, Dunrea. Licence 004411.</p></footer><div class="consent"><p>We value your privacy.</p><button>Accept</button><button>Reject</button></div>'
    for i, r in enumerate(rows):
        near = "".join(f'<div class="mini-card"><a href="{path[j]}">{E(rows[j]["address"])}, {rows[j]["town"]}</a><strong>€{rows[j]["rent"]}</strong> pcm, {rows[j]["bedrooms"]} bed</div>' for j in ((i + 3) % 50, (i + 17) % 50, (i + 31) % 50))
        reduced = f' <em class="reduced">Reduced from €{r["rent"] + 60}</em>' if i % 9 == 2 else ""
        ber = f'<div class="spec"><img src="/icons/ber.svg" alt=""><span class="spec-name">Energy rating</span><span class="spec-val">{r["energy_rating"]}</span></div>' if r["energy_rating"] else ""
        specs = "".join(f'<div class="spec"><img src="/icons/{k}.svg" alt=""><span class="spec-name">{n}</span><span class="spec-val">{v}</span></div>' for k, n, v in
                        [("bed", "Bedrooms", r["bedrooms"]), ("bath", "Bathrooms", 1 + i % 2), ("ruler", "Floor area", f"{r['area']} m²"), ("sofa", "Furnishing", r["furnishing"])])
        pages[path[i]] = shell(f"{r['address']}, {r['town']} to rent", top, f'<div class="listing"><h1>{E(r["address"])}</h1><h2 class="locality">{r["town"]}</h2><div class="asking"><strong>€{r["rent"]}</strong> per month{reduced}</div><div class="specs">{specs}{ber}</div>'
                               f'<h3>Description</h3><p>A bright home close to shops and the 14 bus. Deposit of €{r["rent"] + 100} applies.</p></div><section class="nearby"><h3>More like this</h3>{near}</section>', foot, "en-IE")
    parts = chunks(list(range(50)), 12)
    for n, part in enumerate(parts, 1):
        cards = "".join(f'<article class="property"><a class="property-photo" href="{path[i]}"><img src="/photos/{77000 + i * 13}/main.jpg" alt=""></a><div><a href="{path[i]}"><h3>{E(rows[i]["address"])}, {rows[i]["town"]}</h3></a><p>€{rows[i]["rent"]} pcm</p></div></article>' for i in part)
        before = f'<a class="btn" href="/to-rent?pg={n - 1}">&larr; Previous</a>' if n > 1 else ""
        after = f'<a class="btn" href="/to-rent?pg={n + 1}">Next &rarr;</a>' if n < len(parts) else ""
        pages[f"/to-rent?pg={n}"] = shell("Homes to rent", top, f'<h1>Homes to rent</h1><p>50 homes, page {n} of {len(parts)}</p><div class="results">{cards}</div><div class="paging">{before}{after}</div>', foot, "en-IE")
    pages["/to-rent"] = pages["/to-rent?pg=1"]
    for href, label in [("/", "Quayside Lets"), ("/landlords", "Landlords"), ("/fees", "Fees")]:
        pages[href] = shell(label, top, f'<h1>{label}</h1><p>Talk to our team about letting.</p><a href="/to-rent">See homes</a>', foot, "en-IE")
    return Store("lettings", host, "/to-rent", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="home to rent")


def f6() -> Store:
    rng, host, rows, pages = random.Random("biblioteca"), "biblioteca-valdemora.example", [], {}
    subjects = {"Botánica": ["los helechos", "el olivo", "los musgos", "las orquídeas"], "Historia": ["los faros", "la imprenta", "los molinos", "el ferrocarril"], "Cocina": ["el pan", "los quesos", "el arroz", "las conservas"]}
    forms = ["Atlas de {}", "Breve tratado sobre {}", "Cuaderno de campo: {}", "La vida secreta de {}", "Todo sobre {}"]
    for subject, topics in subjects.items():
        for title in sorted(f.format(t).replace(" de el ", " del ") for f in forms for t in topics)[:18]:
            author = f"{rng.choice(['Arribas', 'Belmonte', 'Cifuentes', 'Montalbo', 'Quiroga'])}, {rng.choice(['Elvira', 'Julián', 'Nuria', 'Tomás'])}"
            rows.append({"title": title, "author": "" if len(rows) % 11 == 6 else author, "publisher": rng.choice(["Ediciones Tejo", "Prensa del Páramo", "Vado"]), "year": rng.randrange(1951, 2025), "subject": subject,
                         "shelfmark": f"{subject[:3].upper()} {rng.randrange(100, 999)} {author[:3].upper()}", "copies": rng.randrange(1, 7)})
    top = '<header role="banner"><h2><a href="/">Biblioteca Municipal de Valdemora</a></h2><ul class="accesos">' + links([("/catalogo", "Catálogo"), ("/horarios", "Horarios"), ("/hazte-socio", "Hazte socio")]) + "</ul></header>"
    foot = '<footer><p>Plaza del Pósito, 1. Abierto de 9:00 a 20:30.</p><p class="cookies">Usamos cookies propias. <a href="/horarios">Más información</a></p></footer>'
    popular = "".join(f"<li><cite>{E(r['title'])}</cite> ({rng.randrange(9, 40)} préstamos)</li>" for r in rng.sample(rows, 4))
    for n, part in enumerate(chunks(rows, 20)):
        body, last = "", None
        for r in part:
            if r["subject"] != last:
                body, last = body + ("</ol>" if last else "") + f'<h3 class="materia">{r["subject"]}</h3><ol class="registros">', r["subject"]
            by = f'<span class="autor">{r["author"]}</span>. ' if r["author"] else ""
            body += (f'<li class="registro"><p class="titulo"><b>{E(r["title"])}</b></p><p class="pie">{by}<span class="editorial">{r["publisher"]}</span>, <span class="anio">{r["year"]}</span></p>'
                     f'<p class="signatura">Signatura: <code>{r["shelfmark"]}</code> · Ejemplares: {r["copies"]}</p></li>')
        nav = (f'<a href="/catalogo?desde={n * 20 - 20}"><img src="/img/izq.png" alt="Anterior"></a>' if n else "") + (f'<a href="/catalogo?desde={n * 20 + 20}"><img src="/img/der.png" alt="Siguiente"></a>' if (n + 1) * 20 < len(rows) else "")
        pages[f"/catalogo?desde={n * 20}"] = shell("Catálogo", top, f'<div class="contenido"><h1>Catálogo</h1><p>Registros {n * 20 + 1} a {n * 20 + len(part)} de {len(rows)}</p>{body}</ol><div class="flechas">{nav}</div></div><div class="lateral"><h4>Lo más prestado</h4><ul>{popular}</ul></div>', foot, "es")
    pages["/catalogo"] = pages["/catalogo?desde=0"]
    for href, label in [("/", "Biblioteca Municipal de Valdemora"), ("/horarios", "Horarios"), ("/hazte-socio", "Hazte socio")]:
        pages[href] = shell(label, top, f'<h1>{label}</h1><p>El carné es gratuito.</p><a href="/catalogo">Ver el catálogo</a>', foot, "es")
    return Store("biblioteca", host, "/catalogo", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="book")


def f7() -> Store:
    rng, host, rows, pages = random.Random("vets"), "vetfinder.example", [], {}
    counties = {"Eastmarch": ["Holmby", "Sedgeford Vale"], "Northwold": ["Ardle", "Cray Bridge"], "Southmere": ["Pelham Cross", "Wickenby"], "Westfold": ["Ottery Down", "Thornleigh"]}
    animals, kinds = ["Badger", "Heron", "Otter", "Kestrel", "Hare", "Wren", "Fox"], ["Veterinary Centre", "Vets", "Animal Clinic", "Pet Surgery"]
    for i in range(26):
        county = list(counties)[i % 4]
        rows.append({"name": f"{animals[i % 7]} {kinds[i // 7]}", "street": f"{rng.randrange(1, 90)} {rng.choice(['High Street', 'Station Road', 'Bridge Street', 'The Green'])}", "town": rng.choice(counties[county]), "county": county,
                     "postcode": f"ZZ{i % 9 + 1} {rng.randrange(1, 9)}{rng.choice('ABDEF')}{rng.choice('GHJLN')}", "phone": "" if i % 10 == 7 else f"01632 960{rng.randrange(100, 999)}", "lead_vet": f"Dr {rng.choice(['Amara', 'Colin', 'Ines', 'Rhys'])} {rng.choice(['Ashdown', 'Bellweather', 'Okoro', 'Tran'])}"})
    path = [f"/practice/{re.sub('[^a-z]+', '-', r['name'].lower())}" for r in rows]
    top = '<div id="skip"><a href="#content">Skip to content</a></div><div class="masthead"><a href="/">VetFinder</a><form action="/search"><input name="q" placeholder="Town or postcode"></form><ul>' + links([("/", "Find a vet"), ("/advice", "Advice"), ("/about", "About")]) + "</ul></div>"
    foot = '<div class="site-foot"><p>VetFinder helpline: 01632 960000, 1 Registry House, ZZ99 9ZZ</p></div><div class="cookie-bar">This site uses cookies. <a href="/about">Read more</a></div>'
    for i, r in enumerate(rows):
        tel = f'<p>Tel: <a href="tel:+44{r["phone"].replace(" ", "")[1:]}">{r["phone"]}</a></p>' if r["phone"] else "<p><a href=\"/about\">Contact through VetFinder</a></p>"
        same = "".join(f'<li><a href="{path[j]}">{rows[j]["name"]}</a>, {rows[j]["town"]}</li>' for j in range(26) if j != i and rows[j]["county"] == r["county"])
        pages[path[i]] = shell(f"{r['name']} - VetFinder", top, f'<div id="content"><p class="trail"><a href="/">Counties</a> / <a href="/county/{r["county"].lower()}">{r["county"]}</a></p><h1>{r["name"]}</h1><address>{r["street"]}<br>{r["town"]}<br>{r["county"]}<br>{r["postcode"]}</address>{tel}'
                               f'<h2>The team</h2><p>Lead vet: {r["lead_vet"]}</p><p>{rng.randrange(2, 9)} nurses</p><h2>Opening hours</h2><table><tr><th>Mon to Fri</th><td>8:30 to 18:30</td></tr><tr><th>Sat</th><td>9:00 to 12:00</td></tr></table></div><div class="also"><h2>Other practices in {r["county"]}</h2><ul>{same}</ul></div>', foot, "en-GB")
    for county in counties:
        some = [i for i in range(26) if rows[i]["county"] == county]
        pages[f"/county/{county.lower()}"] = shell(f"Vets in {county}", top, f'<div id="content"><h1>Vets in {county}</h1><p>{len(some)} practices</p><ul class="practice-list">' + "".join(f'<li><h2><a href="{path[i]}">{rows[i]["name"]}</a></h2><p>{rows[i]["town"]}</p></li>' for i in some) + "</ul></div>", foot, "en-GB")
    pages["/"] = shell("VetFinder", top, '<div id="content"><h1>Find a vet</h1><p>26 practices in 4 counties</p><ul class="counties">' + links([(f"/county/{c.lower()}", c) for c in counties]) + "</ul></div>", foot, "en-GB")
    for href, label in [("/advice", "Advice"), ("/about", "About")]:
        pages[href] = shell(label, top, f'<div id="content"><h1>{label}</h1><p>In an emergency, ring your own practice first.</p></div>', foot, "en-GB")
    return Store("vets", host, "/", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="veterinary practice")


def f8() -> Store:
    host, old = "wrenandwarp.example", woo_items("warp", 48)
    base, pages, items = f"http://{host}", {}, moved_prices(old)
    gbp = lambda v: f'<span class="woocommerce-Price-amount amount"><bdi><span class="woocommerce-Price-currencySymbol">&pound;</span>{money(v, ",", ".")}</bdi></span>'  # noqa: E731
    cost = lambda p: f'<del aria-hidden="true">{gbp(p["price_original"])}</del> <ins>{gbp(p["price"])}</ins>' if p["price_original"] else gbp(p["price"])  # noqa: E731
    top = '<div class="wp-site-blocks"><header class="wp-block-template-part"><p class="wp-block-site-title"><a href="/">Wren &amp; Warp</a></p><ul class="wp-block-navigation__container">' + links([("/shop/", "Shop"), ("/our-weavers/", "Our weavers"), ("/delivery/", "Delivery")], "wp-block-navigation-item") + "</ul></header>"
    foot = '<footer class="wp-block-template-part"><p>Free UK delivery over £75.00</p></footer></div><div class="cookie-notice">We use cookies to keep your basket. <button>OK</button></div>'
    tile = lambda p: (f'<li class="wp-block-post product type-product"><a href="{base}/product/{p["slug"]}/"><img src="{base}/wp-content/uploads/{p["image"]}?w=300" alt=""></a><h3 class="wp-block-post-title"><a href="{base}/product/{p["slug"]}/">{E(p["title"])}</a></h3>'  # noqa: E731
                      f'<div class="wc-block-components-product-price">{cost(p)}</div></li>')
    for i, p in enumerate(items):
        pick = lambda name, values: f'<fieldset class="wc-block-variation-selector"><legend>{name}</legend>' + "".join(f'<label class="pill"><input type="radio" name="{name.lower()}" value="{v}"><span>{v}</span></label>' for v in values) + "</fieldset>"  # noqa: E731
        stock = '<p class="stock in-stock">In stock</p>' if p["available"] else '<p class="stock out-of-stock">Sold out, back soon</p>'
        related = "".join(tile(items[(i + k) % len(items)]) for k in (3, 7, 10))
        pages[f"/product/{p['slug']}/"] = shell(f"{p['title']} – Wren & Warp", top, (
            f'<main class="wp-block-group"><div class="wp-block-columns"><figure class="wp-block-image"><img src="{base}/wp-content/uploads/{p["image"]}" class="wp-post-image" alt="{E(p["title"])}"></figure><div class="wp-block-column"><h1 class="wp-block-post-title">{E(p["title"])}</h1>'
            f'<div class="wp-block-woocommerce-product-price"><div class="wc-block-components-product-price">{cost(p)}</div></div>{stock}{pick("Colour", p["colors"])}{pick("Size", p["sizes"])}'
            f'<div class="wp-block-post-terms taxonomy-product_cat"><span class="wp-block-post-terms__prefix">Category: </span><a href="/shop/" rel="tag">{p["category"]}</a></div></div></div>'
            f'<details class="wp-block-details" open><summary>What it is made of</summary><ul class="wp-block-list"><li><strong>Material:</strong> {E(p["raw"])}</li><li><strong>Cushion pad:</strong> 100% feather</li></ul></details>'
            f'<details class="wp-block-details"><summary>Good to know</summary><p>Model {p["style_ref"]}. Made in small batches; returns within 30 days.</p></details>'
            f'<div class="wp-block-woocommerce-related-products"><h2>You may also like</h2><ul class="wc-block-product-template">{related}</ul></div></main>'), foot, "en-GB", '<meta property="og:site_name" content="Wren &amp; Warp">')
    parts = chunks(items, 10)
    for n, part in enumerate(parts, 1):
        after = f'<a href="{base}/shop/page/{n + 1}/" class="wp-block-query-pagination-next">Next Page</a>' if n < len(parts) else ""
        pages[f"/shop/page/{n}/"] = shell("Shop", top, f'<main><h1>Shop</h1><p class="wc-block-product-results-count">Showing {len(items)} results</p><ul class="wc-block-product-template">{"".join(map(tile, part))}</ul><nav class="wp-block-query-pagination">{after}</nav></main>', foot, "en-GB")
    pages["/shop/"] = pages["/shop/page/1/"]
    pages["/"] = shell("Wren & Warp", top, '<main><div class="wp-block-cover"><h2>A new look, the same looms</h2><a class="wp-block-button__link" href="/shop/">Browse the shop</a></div></main>', foot, "en-GB")
    for slug, label in [("our-weavers", "Our weavers"), ("delivery", "Delivery")]:
        pages[f"/{slug}/"] = shell(label, top, f"<main><h1>{label}</h1><p>Two to four working days.</p></main>", foot, "en-GB")
    pages["/sitemap_index.xml"] = index([f"{base}/page-sitemap.xml", f"{base}/product-sitemap.xml"])
    pages["/page-sitemap.xml"] = sitemap([f"{base}{x}" for x in ("/", "/shop/", "/our-weavers/", "/delivery/")])
    pages["/product-sitemap.xml"] = sitemap([f"{base}/shop/"] + [f"{base}/product/{p['slug']}/" for p in items])
    return Store("wren", host, "/", "holdout", items, pages, robots=f"User-agent: *\nDisallow: /basket/\nDisallow: /*?add-to-cart=\n\nSitemap: {base}/sitemap_index.xml\n", kind="repair", old_parser=WOO_PARSER, old_truth=old,
                 correction={"slug": old[4]["slug"], "field": "composition", "value": old[4]["raw"], "why": "the cushion pad was read as the fabric"},
                 notes="Reads the product table; the cushion pad row is not the fabric.")


BUILDERS = [f1, f2, f3, f4, f5, f6, f7, f8]
