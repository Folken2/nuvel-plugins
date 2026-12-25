"""Made-up websites written by someone who had not seen the scraper: the third held-out set, opened on 2026-12-25
and used for tuning since. Same format as `stores.py`.
"""

from __future__ import annotations

import json
import random
import re
import unicodedata

from stores import WOO_PARSER, E, Store, index, money, moved_prices, sitemap, woo_items

NB = chr(0xA0)


def handle(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


def goods(seed: str, n: int, types: dict, names: str, palette: list[str], sizes: dict, blends: list, currency: str, low: int, high: int,
          ending: float, ref: str) -> list[dict]:
    """`sizes` is by category. Whole-unit currencies pass ending 0 and get prices in tens."""
    rng, out, pool = random.Random(seed), [], [(c, w) for w in names.split() for c in types]
    for i, (category, word) in enumerate(pool[:n]):
        full = float(rng.randrange(low, high) // 10 * 10) + ending
        sale = rng.random() < 0.3
        cut = full * rng.choice([0.6, 0.75, 0.8])
        price = (round(cut, 2) if ending else float(round(cut / 10) * 10)) if sale else full
        raw, fibres = rng.choice(blends)
        title = f"{types[category]} {word}"
        out.append({"slug": handle(title), "title": title, "category": category, "currency": currency, "price": price, "price_original": full if sale else None,
                    "colors": rng.sample(palette, rng.randint(1, 3)), "sizes": list(sizes.get(category, [])), "available": rng.random() > 0.12,
                    "raw": raw, "fibres": fibres, "style_ref": ref.format(2045 + 13 * i), "image": f"{handle(title)}-1.jpg"})
    rng.shuffle(out)
    return out


def others(items: list, i: int, k: int = 3) -> list:
    return [items[(i + 5 * j + 1) % len(items)] for j in range(k)]


def shell(title: str, body: str, nav: dict, lang: str, cookies: str, foot: str, head: str = "") -> str:
    menu = "".join(f'<li><a href="{href}">{E(text)}</a></li>' for text, href in nav.items())
    css = "<style>" + "".join(f".g-{i}{{flex:0 0 {i}%}}.m-{i}{{margin:{i}px}}" for i in range(90)) + "</style>"
    return (f'<!DOCTYPE html>\n<html lang="{lang}">\n<head><meta charset="utf-8"><title>{E(title)}</title>{css}{head}</head>\n<body>\n'
            f'<div class="cookie-notice" role="dialog"><p>{cookies}</p><button>OK</button></div>\n<header><nav><ul>{menu}</ul></nav></header>\n{body}\n<footer>{foot}</footer>\n</body></html>')


# --- stores ---------------------------------------------------------------

def dijkhuis() -> Store:
    host, pages = "kledingkamer-dijkhuis.example", {}
    fabrics = [("Buitenstof: 70% wol, 30% polyamide. Voering: 100% polyester.", {"wol": 70, "polyamide": 30}), ("100% katoen", {"katoen": 100}),
               ("Buitenstof: 52% viscose, 48% linnen", {"viscose": 52, "linnen": 48}), ("96% katoen, 4% elastaan", {"katoen": 96, "elastaan": 4}), ("", None)]
    items = goods("dijk", 48, {"Jurken": "Jurk", "Truien": "Trui", "Broeken": "Broek", "Jassen": "Jas"}, "Anouk Bente Fenna Hanneke Jorinde Lotte Maartje Nienke Roos Sanne Tess Wende",
                  ["Zwart", "Donkerblauw", "Ecru", "Roest", "Olijfgroen"], dict.fromkeys(["Jurken", "Truien", "Broeken", "Jassen"], ["34", "36", "38", "40", "42"]),
                  fabrics, "EUR", 40, 330, 9.95, "KD{}")
    for p in items:
        p["slug"] = f"{p['slug']}-{p['style_ref']}"
    link = lambda p: f"/nl/dames/{p['category'].lower()}/{p['slug']}.html"  # noqa: E731
    euro = lambda v: f"€{NB}{money(v)}"  # noqa: E731
    nav = {"Dames": "/nl/dames/", "Winkels": "/nl/winkels", "Klantenservice": "/nl/klantenservice", "Winkelmand": "/nl/cart"}
    def wrap(title: str, body: str, head: str = "") -> str:
        return shell(title, body, nav, "nl", "Wij gebruiken cookies om je winkelervaring te verbeteren.", "Gratis verzending vanaf € 75,00 · Kledingkamer Dijkhuis", head)
    def cost(p: dict) -> str:
        was = f'<del><span class="strike-through list"><span class="value" content="{p["price_original"]:.2f}"><span class="sr-only">Prijs verlaagd van</span> {euro(p["price_original"])} <span class="sr-only">tot</span></span></span></del> ' if p["price_original"] else ""
        return f'<div class="price"><span>{was}<span class="sales"><span class="value" content="{p["price"]:.2f}">{euro(p["price"])}</span></span></span></div>'
    def tile(p: dict) -> str:
        return (f'<div class="product" data-pid="{p["style_ref"]}"><div class="product-tile"><a href="{link(p)}"><img class="tile-image" src="/dw/image/v2/BKDJ/images/small/{p["image"]}?sw=300" alt=""></a>'
                f'<div class="pdp-link"><a class="link" href="{link(p)}">{p["title"]}</a></div>{cost(p)}</div></div>')
    for i, p in enumerate(items):
        gone = [s for j, s in enumerate(p["sizes"]) if not p["available"] or (i + j) % 6 == 0]
        sizes = "".join(f'<option value="/on/demandware.store/Sites-kd-Site/nl_NL/Product-Variation?pid={p["style_ref"]}&amp;size={s}" data-attr-value="{s}"{" disabled" if s in gone else ""}>{s}{" (uitverkocht)" if s in gone else ""}</option>' for s in p["sizes"])
        swatches = "".join(f'<button class="color-attribute" aria-label="Selecteer kleur {c}"><span data-attr-value="{handle(c)}" class="color-value swatch-circle"></span></button>' for c in p["colors"])
        crumbs = "".join(f'<li class="breadcrumb-item"><a href="{u}">{t}</a></li>' for t, u in (("Home", "/nl/"), ("Dames", "/nl/dames/"), (p["category"], f"/nl/dames/{p['category'].lower()}/")))
        body = (f'<div class="container product-detail" data-pid="{p["style_ref"]}"><ol class="breadcrumb">{crumbs}</ol><div class="carousel"><img src="/dw/image/v2/BKDJ/images/large/{p["image"]}?sw=900" itemprop="image">'
                f'<img src="/dw/image/v2/BKDJ/images/large/{p["image"].replace("-1.", "-2.")}?sw=900"></div><h1 class="product-name">{p["title"]}</h1><div class="product-number">Artikelnr. <span class="product-id">{p["style_ref"]}</span></div>'
                f'<div class="prices">{cost(p)}</div><div class="attribute"><span class="non-input-label">Kleur</span>{swatches}</div><div class="attribute"><label>Maat</label><select class="custom-select select-size"><option value="">Kies je maat</option>{sizes}</select></div>'
                f'<ul class="availability-msg"><li>{"Op voorraad" if p["available"] else "Niet op voorraad"}</li></ul><div class="collapsible"><button class="title">Materiaal &amp; verzorging</button><div class="value content">{p["raw"] + "<br>" if p["raw"] else ""}Binnenstebuiten wassen op 30 graden.</div></div>'
                f'<div class="collapsible"><button class="title">Bezorging</button><div class="value content">Verpakt in 100% gerecycled karton. Voor 22:00 besteld, morgen in huis.</div></div></div><section class="recommendations"><h2>Maak je look compleet</h2>{"".join(map(tile, others(items, i)))}</section>')
        pages[link(p)] = wrap(f'{p["title"]} | Kledingkamer Dijkhuis', body)
    for start in range(0, len(items), 12):
        following = f"/nl/dames/?start={start + 12}&sz=12"
        more = f'<div class="show-more"><a class="btn" href="{E(following)}">Meer tonen</a></div>' if start + 12 < len(items) else ""
        grid = "".join(f'<div class="col-6 col-sm-4">{tile(p)}</div>' for p in items[start:start + 12])
        pages[f"/nl/dames/?start={start}&sz=12"] = wrap("Dames", f'<div class="search-results"><h1>Dames</h1><span class="result-count">{len(items)} resultaten</span><div class="row product-grid">{grid}{more}</div></div>')
    pages["/nl/dames/"] = pages["/nl/dames/?start=0&sz=12"]
    for c in ("Jurken", "Truien", "Broeken", "Jassen"):
        pages[f"/nl/dames/{c.lower()}/"] = wrap(c, f'<div class="search-results"><h1>{c}</h1><div class="row product-grid">{"".join(tile(p) for p in items if p["category"] == c)}</div></div>')
    pages["/"] = pages["/nl/"] = wrap("Kledingkamer Dijkhuis", '<div class="hero"><h2>De wintercollectie is er</h2><a href="/nl/dames/">Shop dames</a></div>')
    return Store("dijkhuis", host, "/nl/dames/", "dev", items, pages, robots="User-agent: *\nDisallow: /nl/cart\nDisallow: /on/demandware.store/\n")


def tarrawood() -> Store:
    host, pages = "tarrawood-furniture.example", {}
    woods = [("Solid Tasmanian oak", None), ("Reclaimed blackwood with brass legs", None), ("Plantation teak", None), ("", None)]
    kinds = {"Dining Tables": "Dining Table", "Bookcases": "Bookcase", "Bar Stools": "Stool", "Bedside Tables": "Bedside"}
    items = goods("tarra", 44, kinds, "Banksia Coolamon Daintree Eildon Glenelg Huon Kiama Lorne Marlo Noosa Otway", ["Natural", "Smoked", "Charcoal", "White Wash"],
                  {"Dining Tables": ["180 cm", "210 cm", "240 cm"], "Bookcases": ["Low", "Tall"]}, woods, "AUD", 150, 3900, 9.0, "TW-{}")
    for p in items[::11]:
        p["style_ref"] = None
    aud = lambda v: "$" + money(v, ",", ".")  # noqa: E731
    nav = {**{c: f"/{handle(c)}/" for c in kinds}, "Sale": "/sale/", "Our Workshop": "/our-workshop/", "Contact": "/contact-us/"}
    def wrap(title: str, body: str, head: str = "") -> str:
        return shell(title, f'<div class="body">{body}</div>', nav, "en-AU", "We use cookies (and other similar technologies) to collect data to improve your shopping experience.",
                     "<p>Prices are in Australian dollars and include GST.</p><p>14 Foundry Lane, Ballarat</p>", head)
    def cost(p: dict) -> str:
        was = f'<div class="price-section price-section--withTax non-sale-price--withTax">Was: <span class="price price--non-sale">{aud(p["price_original"])}</span></div>' if p["price_original"] else ""
        return was + f'<div class="price-section price-section--withTax"><span class="price-label">{"Now:" if was else ""}</span> <span class="price price--withTax">{aud(p["price"])}</span></div>'
    def card(p: dict) -> str:
        return (f'<li class="product"><article class="card"><figure class="card-figure"><a href="http://{host}/{p["slug"]}/"><img class="card-image lazyload" data-src="/images/stencil/500x659/{p["image"]}"></a></figure>'
                f'<div class="card-body"><h4 class="card-title"><a href="http://{host}/{p["slug"]}/">{p["title"]}</a></h4>{cost(p)}</div></article></li>')
    def option(label: str, values: list[str]) -> str:
        picks = "".join(f'<input class="form-radio" type="radio" id="a_{handle(v)}" name="attribute[{label}]"><label class="form-option" for="a_{handle(v)}"><span class="form-option-variant">{v}</span></label>' for v in values)
        return f'<div class="form-field" data-product-attribute="set-rectangle"><label class="form-label">{label}: <small>Required</small></label>{picks}</div>' if values else ""
    for i, p in enumerate(items):
        spec = "".join(f'<dt class="productView-info-name">{k}:</dt><dd class="productView-info-value">{v}</dd>' for k, v in (("SKU", p["style_ref"]), ("Material", p["raw"]), ("Weight", f"{8 + i}.50 KGS"), ("Shipping", "$89.00 (Fixed Shipping Cost)")) if v)
        buy = '<input id="form-action-addToCart" class="button button--primary" type="submit" value="Add to Cart">' if p["available"] else '<p class="alertBox alertBox--error">Out of stock</p>'
        body = (f'<nav><ol class="breadcrumbs"><li><a href="/">Home</a></li><li><a href="/{handle(p["category"])}/">{p["category"]}</a></li><li class="is-active">{p["title"]}</li></ol></nav>'
                f'<div class="productView"><section class="productView-images"><figure class="productView-image" data-zoom-image="/images/stencil/1280x1280/{p["image"]}"><img src="/images/stencil/500x659/{p["image"]}"></figure></section>'
                f'<section class="productView-details"><h1 class="productView-title">{p["title"]}</h1><div class="productView-price">{cost(p)}</div><dl class="productView-info">{spec}</dl></section>'
                f'<section class="productView-options">{option("Size", p["sizes"])}{option("Colour", p["colors"])}{buy}</section><article class="productView-description"><p>Built to order by two joiners. Ten year frame warranty.</p></article></div>'
                f'<div id="tab-related"><h3>Related Products</h3><ul class="productGrid">{"".join(map(card, others(items, i, 4)))}</ul></div>')
        head = f'<meta property="og:type" content="product"><meta property="product:price:currency" content="AUD"><meta property="og:availability" content="{"instock" if p["available"] else "oos"}">'
        pages[f"/{p['slug']}/"] = wrap(p["title"], body, head)
    for name, some in [*((c, [p for p in items if p["category"] == c]) for c in kinds), ("Sale", [p for p in items if p["price_original"]])]:
        last = (len(some) - 1) // 6 + 1
        for n in range(1, last + 1):
            numbers = "".join(f'<li class="pagination-item"><a class="pagination-link" href="/{handle(name)}/?page={k}">{k}</a></li>' for k in range(1, last + 1) if k != n)
            after = f'<li class="pagination-item pagination-item--next"><a class="pagination-link" href="/{handle(name)}/?page={n + 1}">Next</a></li>' if n < last else ""
            pages[f"/{handle(name)}/?page={n}"] = wrap(name, f'<h1 class="page-heading">{name}</h1><ul class="productGrid">{"".join(map(card, some[n * 6 - 6:n * 6]))}</ul><ul class="pagination-list">{numbers}{after}</ul>')
        pages[f"/{handle(name)}/"] = pages[f"/{handle(name)}/?page=1"]
    pages["/"] = wrap("Tarrawood Furniture", f'<section class="heroCarousel"><h2>Made from Australian timber</h2></section><h2>Popular</h2><ul class="productGrid">{"".join(map(card, items[:4]))}</ul>')
    return Store("tarrawood", host, "/", "dev", items, pages, robots="User-agent: *\nDisallow: /cart.php\nDisallow: /checkout\n")


def flat(value: object) -> str:
    """One flat array whose objects and lists point at positions in it, as Vue servers send their state."""
    out: list = []
    def put(v: object) -> int:
        at = len(out)
        out.append(v)
        if isinstance(v, dict):
            out[at] = {k: put(x) for k, x in v.items()}
        elif isinstance(v, list):
            out[at] = [put(x) for x in v]
        return at
    put(value)
    return json.dumps(out, ensure_ascii=False)


def marisol() -> Store:
    host, pages = "joalheria-marisol.example", {}
    metals = [("Prata 925", None), ("Prata 925 com banho de ouro 18k", None), ("Aço inoxidável", None), ("", None)]
    items = goods("marisol", 52, {"Anéis": "Anel", "Brincos": "Brinco", "Colares": "Colar", "Pulseiras": "Pulseira"}, "Açucena Aurora Bromélia Caju Dália Girassol Hortênsia Jasmim Maré Orvalho Pitanga Safira Violeta",
                  ["Dourado", "Prateado", "Rosé", "Grafite"], {"Anéis": ["12", "14", "16", "18", "20"], "Pulseiras": ["P", "M", "G"]}, metals, "BRL", 80, 2400, 9.9, "MS{}")
    real = lambda v: f"R${NB}{money(v)}"  # noqa: E731
    nav = {"Joias": "/joias", "Presentes": "/presentes", "Sobre a Marisol": "/sobre", "Trocas": "/trocas"}
    def wrap(title: str, body: str, state: dict) -> str:
        view = f'<div id="__nuxt"><div data-v-inspector="app"><!--[-->{body}<!--]--></div></div><script type="application/json" id="__NUXT_DATA__" data-ssr="true">{flat({"data": state, "serverRendered": True})}</script>'
        return shell(title, view, nav, "pt-BR", "Usamos cookies para personalizar sua navegação.", "Joalheria Marisol · CNPJ 00.000.000/0001-00 · Frete grátis acima de R$ 299,00")
    def cost(p: dict) -> str:
        was = f'<span data-v-5c1e class="text-gray-400 line-through">{real(p["price_original"])}</span>' if p["price_original"] else "<!---->"
        return f'<div data-v-5c1e class="flex gap-2">{was}<strong data-v-5c1e class="text-lg">{real(p["price"])}</strong></div><small data-v-5c1e>ou 6x de {real(round(p["price"] / 6, 2))} sem juros</small>'
    def card(p: dict) -> str:
        return f'<a data-v-81aa href="/joias/{p["slug"]}" class="group block"><img data-v-81aa src="/_ipx/w_320/fotos/{p["image"]}" alt="{p["title"]}"><h3 data-v-81aa>{p["title"]}</h3>{cost(p)}</a>'
    for i, p in enumerate(items):
        colors = "".join(f'<button data-v-9b title="{c}" class="rounded-full w-6 h-6"></button>' for c in p["colors"])
        sizes = f'<div data-v-9b><p>{"Aro" if p["category"] == "Anéis" else "Tamanho"}</p>' + "".join(f'<button data-v-9b class="border px-3">{s}</button>' for s in p["sizes"]) + "</div>" if p["sizes"] else "<!---->"
        about = "".join(f"<li data-v-9b><b>{k}:</b> {v}</li>" for k, v in (("Material", p["raw"]), ("Garantia", "12 meses"), ("Referência", p["style_ref"])) if v)
        state = {f"product-{p['slug']}": {"id": 5100 + i, "name": p["title"], "slug": p["slug"], "reference": p["style_ref"], "category": {"name": p["category"], "slug": handle(p["category"])},
                 "price": {"currency": "BRL", "current": p["price"], "previous": p["price_original"]}, "inStock": p["available"], "colors": [{"label": c} for c in p["colors"]], "sizes": p["sizes"],
                 "images": [f"/fotos/{p['image']}", f"/fotos/{p['image'].replace('-1.', '-2.')}"]}, "related": [{"name": o["title"], "price": {"currency": "BRL", "current": o["price"]}} for o in others(items, i)]}
        body = (f'<nav data-v-9b aria-label="breadcrumb"><a href="/">Início</a> / <a href="/joias">Joias</a> / <span>{p["category"]}</span></nav><main data-v-9b class="grid"><img data-v-9b src="/_ipx/w_960/fotos/{p["image"]}">'
                f'<div data-v-9b><h1 data-v-9b>{p["title"]}</h1>{cost(p)}<div data-v-9b><p>Cor</p>{colors}</div>{sizes}'
                f'<button data-v-9b class="btn">{"Adicionar à sacola" if p["available"] else "Esgotado – avise-me quando chegar"}</button><ul data-v-9b>{about}</ul></div></main><section data-v-81aa><h2>Combina com</h2>{"".join(map(card, others(items, i)))}</section>')
        pages[f"/joias/{p['slug']}"] = wrap(f'{p["title"]} – Marisol', body, state)
    last = (len(items) - 1) // 16 + 1
    for n in range(1, last + 1):
        part = items[n * 16 - 16:n * 16]
        links = "".join(f'<a data-v-pg href="/joias?pagina={k}"{" aria-current=page" if k == n else ""}>{k}</a>' for k in range(1, last + 1))
        pages[f"/joias?pagina={n}"] = wrap("Joias", f'<main><h1>Joias</h1><p>{len(items)} peças</p><div class="grid grid-cols-4">{"".join(map(card, part))}</div><nav aria-label="Paginação">{links}</nav></main>',
                                           {"catalog": {"total": len(items), "page": n, "items": [{"name": p["title"], "slug": p["slug"], "price": p["price"]} for p in part]}})
    pages["/joias"] = pages["/joias?pagina=1"]
    pages["/"] = wrap("Joalheria Marisol", '<section><h2>Feito à mão em Paraty</h2><a href="/joias">Ver todas as joias</a></section>', {"home": {"title": "Feito à mão em Paraty"}})
    return Store("marisol", host, "/joias", "dev", items, pages, robots="User-agent: *\nDisallow: /sacola\n")


def podhradi() -> Store:
    host, pages = "obuv-podhradi.example", {}
    uppers = [("Svršek: 100% kůže; podšívka: 100% textil", {"kůže": 100}), ("Svršek: 60% vlna, 40% polyester; podšívka: 100% bavlna", {"vlna": 60, "polyester": 40}),
              ("Svršek: 85% bavlna, 15% polyamid", {"bavlna": 85, "polyamid": 15}), ("", None)]
    kinds = {"Polobotky": "Polobotky", "Kozačky": "Kozačky", "Sandály": "Sandály"}
    items = goods("podhradi", 41, kinds, "Alena Blanka Dana Eliška Hana Ivana Jitka Kamila Lenka Markéta Naďa Olga Radka Šárka", ["černá", "hnědá", "béžová", "vínová", "šedá"],
                  dict.fromkeys(kinds, ["36", "37", "38", "39", "40", "41"]), uppers, "CZK", 690, 4900, 0, "P-{}")
    crowns = lambda v, d=0: f"{v:,.{d}f}".replace(",", "&nbsp;").replace(".", ",") + "&nbsp;Kč"  # noqa: E731
    def wrap(title: str, body: str) -> str:
        left = "".join(f"<TR><TD bgcolor=#EEE4D0><A href='/vypis.php?kat={k}&amp;str=1'>{c}</A></TD></TR>" for k, c in enumerate(kinds, 1))
        return (f'<HTML><HEAD><META http-equiv="Content-Type" content="text/html; charset=utf-8"><TITLE>{title}</TITLE></HEAD><BODY bgcolor=white><CENTER><TABLE width=900 border=0 cellpadding=4><TR><TD colspan=2><IMG src="/gfx/logo.gif" alt="Obuv Podhradí"> '
                f'<A href="/">Úvod</A> | <A href="/doprava.php">Doprava a platba</A> | <A href="/kontakt.php">Kontakt</A> | Košík: 0&nbsp;Kč</TD></TR><TR valign=top><TD width=160><TABLE>{left}</TABLE><P><SMALL>Doprava od 99&nbsp;Kč</SMALL></TD><TD>{body}</TD></TR>'
                f'<TR><TD colspan=2 align=center><FONT size=1>Obuv Podhradí, Zámecká 12 &copy; 2009-2026. Tento web používá cookies.</FONT></TD></TR></TABLE></CENTER></BODY></HTML>')
    for i, p in enumerate(items):
        was = f'<TR><TD>Běžná cena:</TD><TD><STRIKE>{crowns(p["price_original"])}</STRIKE></TD></TR>' if p["price_original"] else ""
        sizes = " ".join(f"<INPUT type=radio name=velikost value={s}>{s}" for s in p["sizes"])
        rows = "".join(f"<TR><TD>{k}:</TD><TD>{v}</TD></TR>" for k, v in (("Kód zboží", p["style_ref"]), ("Barva", ", ".join(p["colors"])), ("Velikost", sizes), ("Materiál", p["raw"]), ("Výška podpatku", f"{2 + i % 6} cm")) if v)
        also = "".join(f'<TD align=center><A href="/zbozi/{o["slug"]}.html"><IMG src="/foto/male/{o["image"]}" border=0><BR>{o["title"]}</A><BR><B>{crowns(o["price"])}</B></TD>' for o in others(items, i))
        pages[f"/zbozi/{p['slug']}.html"] = wrap(p["title"], (
            f'<SMALL><A href="/">Úvod</A> &gt; <A href="/vypis.php?kat={list(kinds).index(p["category"]) + 1}&amp;str=1">{p["category"]}</A> &gt; {p["title"]}</SMALL><H1><FONT color=#7A3B10>{p["title"]}</FONT></H1>'
            f'<TABLE><TR valign=top><TD><A href="/foto/velke/{p["image"]}"><IMG src="/foto/velke/{p["image"]}" width=320 border=0></A></TD><TD><TABLE border=0>{was}<TR><TD><B>Naše cena s DPH:</B></TD><TD><FONT color=red size=4><B>{crowns(p["price"])}</B></FONT></TD></TR>'
            f'<TR><TD>Cena bez DPH:</TD><TD>{crowns(p["price"] / 1.21, 2)}</TD></TR><TR><TD>Dostupnost:</TD><TD>{"Skladem" if p["available"] else "<FONT color=gray>Vyprodáno</FONT>"}</TD></TR>{rows}</TABLE></TD></TR></TABLE><HR><B>Zákazníci také koupili</B><TABLE><TR>{also}</TR></TABLE>'))
    for k, c in enumerate(kinds, 1):
        some = [p for p in items if p["category"] == c]
        last = (len(some) - 1) // 5 + 1
        for n in range(1, last + 1):
            rows = "".join(f'<TR bgcolor={"#FFFFFF" if j % 2 else "#F7F2E8"}><TD><IMG src="/foto/male/{p["image"]}"></TD><TD><A href="/zbozi/{p["slug"]}.html"><B>{p["title"]}</B></A></TD><TD align=right>{crowns(p["price"])}</TD></TR>' for j, p in enumerate(some[n * 5 - 5:n * 5]))
            links = " ".join(f"<B>[{m}]</B>" if m == n else f"<A href='/vypis.php?kat={k}&amp;str={m}'>[{m}]</A>" for m in range(1, last + 1))
            pages[f"/vypis.php?kat={k}&str={n}"] = wrap(c, f"<H2>{c}</H2><TABLE width=100%>{rows}</TABLE><P>Strana: {links}</P>")
    pages["/"] = wrap("Obuv Podhradí", "<H1>Vítejte v našem obchodě</H1><P>Prodáváme dámskou obuv od roku 2009. Vyberte si kategorii vlevo.</P>")
    return Store("podhradi", host, "/", "dev", items, pages, robots="User-agent: *\nDisallow: /kosik.php\n")


# --- sites that sell nothing online ---------------------------------------

def tillac() -> Store:
    rng, host, pages = random.Random("tillac"), "garage-tillac.example", {}
    combos = [f"{m} {e} {t}" for m in ("Norvane Lys", "Norvane Cap", "Talvo 3", "Talvo Break", "Ostrelle Mini", "Quernac Duo") for e in ("1.2 80 ch", "1.5 110 ch", "2.0 150 ch") for t in ("Confort", "Business", "Édition Sud", "Sport")]
    rows = [{"car": name, "year": rng.randrange(2012, 2026), "mileage": f"{rng.randrange(6, 190) * 1000 + rng.randrange(1000):,} km".replace(",", " "), "fuel": rng.choice(["Essence", "Diesel", "Hybride", "Électrique"]),
             "gearbox": rng.choice(["Manuelle", "Automatique"]) if i % 9 else "", "price": f"{rng.randrange(49, 340) * 100 + 90:,} €".replace(",", " ")} for i, name in enumerate(rng.sample(combos, 57))]
    link = lambda i: f"/vehicules/{handle(rows[i]['car'])}-{88100 + 7 * i}"  # noqa: E731
    nav = {"Nos véhicules": "/vehicules", "Atelier": "/atelier", "Conseils": "/conseils/bien-acheter", "Contact": "/contact"}
    advice = {"/conseils/bien-acheter": "Bien acheter une occasion", "/conseils/entretien-hiver": "Préparer sa voiture pour l'hiver", "/atelier": "Notre atelier"}
    def wrap(title: str, body: str, state: dict) -> str:
        return shell(title, f'<app-root ng-version="18.2.1" ng-server-context="ssr">{body}</app-root><script id="ng-state" type="application/json">{json.dumps(state, ensure_ascii=False)}</script>', nav, "fr",
                     "Ce site utilise des cookies de mesure d'audience.", "Garage Tillac, 8 route du Port · Ouvert du mardi au samedi")
    def card(i: int) -> str:
        return (f'<app-vehicle-card _nghost-ng-c40=""><a _ngcontent-ng-c40="" class="card" href="{link(i)}"><h3 _ngcontent-ng-c40="">{rows[i]["car"]}</h3><p _ngcontent-ng-c40="">{rows[i]["year"]} · {rows[i]["mileage"]}</p>'
                f'<p _ngcontent-ng-c40="" class="amount">{rows[i]["price"]}</p></a></app-vehicle-card>')
    for i, r in enumerate(rows):
        amount = int(re.sub(r"\D", "", r["price"]))
        before = f'<s _ngcontent-ng-c71="">{amount + 1000:,} €</s> '.replace(",", " ") if i % 5 == 2 else ""
        facts = "".join(f'<li _ngcontent-ng-c71=""><mat-icon _ngcontent-ng-c71="">{icon}</mat-icon><span _ngcontent-ng-c71="">{k}</span><strong _ngcontent-ng-c71="">{v}</strong></li>' for icon, k, v in (
            ("event", "Année", r["year"]), ("speed", "Kilométrage", r["mileage"]), ("local_gas_station", "Énergie", r["fuel"]), ("settings", "Boîte de vitesses", r["gearbox"]), ("door_front", "Portes", 3 + i % 3)) if v)
        badge = '<span _ngcontent-ng-c71="" class="badge">Réservé</span>' if i % 8 == 3 else "<!---->"
        body = (f'<app-vehicle _nghost-ng-c71="">{badge}<h1 _ngcontent-ng-c71="">{r["car"]}</h1><p _ngcontent-ng-c71="" class="amount">{before}<b _ngcontent-ng-c71="">{r["price"]}</b></p><p _ngcontent-ng-c71="">ou {amount // 60} € / mois sur 60 mois</p>'
                f'<ul _ngcontent-ng-c71="" class="specs">{facts}</ul><h2>Équipements</h2><p>Climatisation, régulateur de vitesse, aide au stationnement.</p></app-vehicle><section><h2>Véhicules similaires</h2>{"".join(map(card, others(range(57), i)))}</section>')
        pages[link(i)] = wrap(r["car"], body, {"vehicle": {"id": 88100 + 7 * i, "title": r["car"], "status": "reserved" if i % 8 == 3 else "available"}})
    pages["/vehicules"] = wrap("Nos véhicules", f'<app-list><h1>57 véhicules d\'occasion</h1>{"".join(map(card, range(12)))}<button mat-button="" (click)="more()">Afficher plus de véhicules</button></app-list>', {"list": {"total": 57, "shown": 12}})
    for path, title in advice.items():
        pages[path] = wrap(title, f'<article><h1>{title}</h1><p>Vérifiez toujours le carnet d\'entretien. Un contrôle coûte environ 78 €.</p></article>', {})
    pages["/"] = wrap("Garage Tillac", '<h1>Votre garage depuis 1987</h1><a href="/vehicules">Voir nos véhicules</a>', {})
    pages["/sitemap.xml"] = sitemap([f"http://{host}{u}" for u in ["/", "/vehicules", *advice, *(link(i) for i in range(57))]])
    return Store("tillac", host, "/vehicules", "dev", rows, pages, robots=f"User-agent: *\nDisallow: /admin\nSitemap: http://{host}/sitemap.xml\n", kind="records", columns=list(rows[0]), what="car")


def fieldnotes() -> Store:
    rng, host, pages, rows = random.Random("fieldnotes"), "fieldnotesconf.example", {}, []
    days, slots, rooms = ["Wednesday 12 May", "Thursday 13 May", "Friday 14 May"], ["09:30", "11:00", "14:00", "15:30"], ["Barn", "Glasshouse", "Loft", "Orchard Tent"]
    subjects = ["Soil Maps", "River Sensors", "Night Counts", "Seed Libraries", "Drone Surveys", "Hedgerow Data", "Bat Recordings", "Peat Cores"]
    forms = ["{} for Beginners", "What {} Taught Us", "Rethinking {}", "{} on a Small Budget", "The Trouble with {}", "Ten Years of {}"]
    titles = rng.sample([f.format(s) for f in forms for s in subjects], 46)
    first, last = "Ines Tomas Priya Oskar Leila Bram Yuki Carys Mateo Freya".split(), "Holloway Brandt Okafor Lindqvist Marsh Duarte Penrose Achterberg".split()
    for i, title in enumerate(titles):
        rows.append({"session": title, "speaker": f"{rng.choice(first)} {rng.choice(last)}" if i % 10 != 4 else "", "day": days[i // 16], "start_time": slots[i % 16 // 4], "room": rooms[i % 4],
                     "track": rng.choice(["Methods", "Community", "Tools"])})
    nav = {"Programme": "/programme", "Tickets": "/tickets", "Travel": "/travel", "Code of conduct": "/conduct"}
    where = lambda d: "/programme" if d == 0 else f"/programme/day-{d + 1}"  # noqa: E731
    popular = "".join(f"<li>{r['session']} <em>{r['room']}, {r['start_time']}</em></li>" for r in (rows[2], rows[21], rows[40]))
    for d, day in enumerate(days):
        blocks = ""
        for slot in slots:
            talks = "".join(f'<article class="talk talk--{r["track"].lower()}"><p class="talk__room">{r["room"]}</p><h4>{r["session"]}</h4>' + (f'<p class="talk__by">with {r["speaker"]}</p>' if r["speaker"] else "") + f'<span class="pill">{r["track"]}</span></article>'
                            for r in rows if r["day"] == day and r["start_time"] == slot)
            blocks += f'<section class="slot"><h3>{slot}</h3><div class="slot__talks">{talks}</div></section>' + ('<div class="slot slot--break">12:30 Lunch in the courtyard</div>' if slot == "11:00" else "")
        tabs = "".join(f'<a class="tab{" is-active" if k == d else ""}" href="{where(k)}">Day {k + 1}</a>' for k in range(3))
        pages[where(d)] = shell("Programme – Field Notes 2027", f'<main><h1>Programme</h1><div class="tabs">{tabs}</div><h2>{day}</h2>{blocks}</main><aside><h2>Most bookmarked</h2><ul>{popular}</ul></aside>', nav, "en",
                                "This site uses a single cookie to remember your bookmarks.", "Field Notes Conference, 12–14 May 2027 · hello@fieldnotesconf.example")
    pages["/"] = shell("Field Notes 2027", '<main><h1>Three days on counting nature</h1><a href="/programme">See the programme</a></main>', nav, "en", "This site uses a single cookie.", "Field Notes Conference")
    return Store("fieldnotes", host, "/programme", "dev", rows, pages, kind="records", columns=list(rows[0]), what="session")


def strandgaarden() -> Store:
    rng, host, pages, rows = random.Random("strand"), "museum-strandgaarden.example", {}, []
    things = "Skibskiste Kaffekande Spinderok Sølvske Fiskerkniv Vævet_tæppe Fajancefad Lysestage Sybord Kompas Drikkehorn Standur Broderet_dug".split()
    for i in range(25):
        rows.append({"object": things[i % 13].replace("_", " ") + (" fra " + rng.choice(["Marstal", "Dragør", "Skagen"]) if i > 12 else ""), "maker": rng.choice(["Anders Holm", "Karen Vestergaard", "Peder Brink", "Mette Lund"]) if i % 6 else "",
                     "date": f"{rng.choice(['ca. ', ''])}{rng.randrange(1690, 1910)}", "material": rng.choice(["Egetræ, jern", "Kobber", "Sølv", "Uld", "Fajance", "Messing, glas"]), "accession_number": f"MSG {1900 + i * 3}.{rng.randrange(10, 99)}", "room": f"Sal {rng.randrange(1, 9)}"})
    link = lambda i: f"/samlingen/genstand/{handle(rows[i]['accession_number'])}"  # noqa: E731
    nav = {"Besøg": "/besoeg", "Udstillinger": "/udstillinger", "Samlingen": "/samlingen", "Butik": "/butik"}
    wrap = lambda title, body: shell(title, body, nav, "da", "Vi bruger cookies til statistik.", "Museet Strandgaarden · Entré 95 kr. · Åbent tirsdag–søndag 10–17")  # noqa: E731
    for i, r in enumerate(rows):
        facts = "".join(f'<div class="field"><div class="field__label">{k}</div><div class="field__item">{v}</div></div>' for k, v in (
            ("Fremstillet af", r["maker"]), ("Datering", r["date"]), ("Materiale", r["material"]), ("Mål", f"{12 + i} × {8 + i % 7} cm"), ("Inventarnummer", r["accession_number"]), ("Placering", r["room"])) if v)
        also = "".join(f'<li><a href="{link(j)}">{rows[j]["object"]}</a>, {rows[j]["date"]}</li>' for j in others(range(25), i))
        pages[link(i)] = wrap(r["object"], f'<main><article class="node node--type-genstand"><h1><span>{r["object"]}</span></h1><figure><img src="/sites/default/files/genstand-{i}.jpg"><figcaption>Foto: Museet Strandgaarden</figcaption></figure>{facts}'
                              f'<div class="body"><p>Genstanden kom til museet som gave i {1920 + i}.</p></div></article><section><h2>Se også</h2><ul>{also}</ul></section></main>')
    for n in range(3):
        views = "".join(f'<div class="views-row"><a href="{link(i)}"><img src="/sites/default/files/styles/thumb/genstand-{i}.jpg"><span>{rows[i]["object"]}</span></a></div>' for i in range(n * 10, min(25, n * 10 + 10)))
        after = f'<li class="pager__item--next"><a href="/samlingen?page={n + 1}" title="Gå til næste side">Næste ›</a></li>' if n < 2 else ""
        pages[f"/samlingen?page={n}"] = wrap("Samlingen", f'<main><h1>Samlingen</h1><p>Viser {n * 10 + 1}–{min(25, n * 10 + 10)} af 25 genstande</p><div class="view-content">{views}</div><ul class="pager">{after}</ul></main>')
    pages["/samlingen"] = pages["/samlingen?page=0"]
    pages["/"] = wrap("Museet Strandgaarden", '<main><h1>Livet ved kysten i 300 år</h1><a href="/samlingen">Udforsk samlingen</a></main>')
    return Store("strandgaarden", host, "/samlingen", "dev", rows, pages, kind="records", columns=list(rows[0]), what="object")


# --- a redesign -----------------------------------------------------------

def loomharbour() -> Store:
    host, old, pages = "loomandharbour.example", woo_items("loomharbour", 45), {}
    items, base = moved_prices(old), f"http://{host}"
    nav = {"Shop": "/shop/", "Journal": "/journal/", "Stockists": "/stockists/", "Basket": "/cart/"}
    pounds = lambda v: "£" + money(v, ",", ".")  # noqa: E731
    wrap = lambda title, body: shell(title, f'<div class="wp-site-blocks">{body}</div>', nav, "en-GB", "We use cookies to keep your basket.", "Loom &amp; Harbour. UK delivery £4.95, free over £150.")  # noqa: E731
    def cost(p: dict) -> str:
        was = f'<span class="amount amount--before"><span class="screen-reader-text">Original price: </span>{pounds(p["price_original"])}</span> ' if p["price_original"] else ""
        return f'<div class="wp-block-woocommerce-product-price">{was}<span class="amount amount--now">{pounds(p["price"])}</span></div>'
    card = lambda p: f'<li class="wc-block-product"><a href="{base}/product/{p["slug"]}/"><img src="{base}/wp-content/uploads/{p["image"]}" alt=""></a><h3><a href="{base}/product/{p["slug"]}/">{p["title"]}</a></h3>{cost(p)}</li>'  # noqa: E731
    for i, p in enumerate(items):
        chips = lambda label, values: f'<fieldset><legend>{label}</legend>' + "".join(f'<label class="chip"><input type="radio" name="{label}" value="{v}"> {v}</label>' for v in values) + "</fieldset>"  # noqa: E731
        buy = '<button class="wp-element-button">Add to basket</button>' if p["available"] else '<p class="stock-note">Sold out</p>'
        body = (f'<nav class="trail"><a href="/">Home</a> / <a href="/shop/">{p["category"]}</a> / {p["title"]}</nav><div class="wp-block-columns"><figure class="wp-block-image"><img src="{base}/wp-content/uploads/{p["image"]}"></figure><div class="wp-block-column">'
                f'<h1 class="wp-block-post-title">{p["title"]}</h1>{cost(p)}{chips("Colour", p["colors"])}{chips("Size", p["sizes"])}{buy}</div></div><details open><summary>What it is made of</summary><p><strong>Material:</strong> {p["raw"]}</p>'
                f'<p><strong>Cushion pad:</strong> 100% feather</p></details><details><summary>Good to know</summary><p>Model {p["style_ref"]}. Made in small batches.</p></details><section><h2>You may also like</h2><ul>{"".join(map(card, others(items, i)))}</ul></section>')
        pages[f"/product/{p['slug']}/"] = wrap(f'{p["title"]} - Loom &amp; Harbour', body)
    for n in range(1, 5):
        after = f'<a class="wp-block-query-pagination-next" href="/shop/page/{n + 1}/">Next Page</a>' if n < 4 else ""
        pages[f"/shop/page/{n}/"] = wrap("Shop", f'<h1>Shop</h1><ul class="wc-block-product-template">{"".join(map(card, items[n * 12 - 12:n * 12]))}</ul>{after}')
    pages["/shop/"] = pages["/shop/page/1/"]
    pages["/"] = wrap("Loom &amp; Harbour", '<h1>A new look, the same looms</h1><a href="/shop/">Shop everything</a>')
    pages["/sitemap_index.xml"] = index([f"{base}/page-sitemap.xml", f"{base}/product-sitemap.xml"])
    pages["/page-sitemap.xml"] = sitemap([f"{base}/", f"{base}/journal/", f"{base}/stockists/"])
    pages["/product-sitemap.xml"] = sitemap([f"{base}/shop/"] + [f"{base}/product/{p['slug']}/" for p in items])
    return Store("loomharbour", host, "/", "dev", items, pages, robots=f"User-agent: *\nDisallow: /cart/\nSitemap: {base}/sitemap_index.xml\n", kind="repair", old_parser=WOO_PARSER, old_truth=old,
                 correction={"slug": old[7]["slug"], "field": "composition", "value": old[7]["raw"], "why": "the cushion pad was read as the fabric"},
                 notes="Reads the product table; the cushion pad row is not the fabric.")


BUILDERS = [dijkhuis, tarrawood, marisol, podhradi, tillac, fieldnotes, strandgaarden, loomharbour]
