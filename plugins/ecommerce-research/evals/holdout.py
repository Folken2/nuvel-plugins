"""Ten sites nobody tuned the scraper on: five stores, four sites that sell nothing, one redesign.

Written without looking at the scraper, its rules or its tests. Open it only to score a finished version.
"""

from __future__ import annotations

import itertools
import json
import random
import re
import unicodedata

from stores import WOO_PARSER, E, Store, index, money, moved_prices, sitemap, woo_items

LETTERS = {"ø": "oe", "å": "aa", "æ": "ae", "ß": "ss", **dict(zip("αβγδεζηικλμνξοπρσςτυφω", "avgdeziiklmnxoprsstyfo")), "θ": "th", "χ": "ch", "ψ": "ps"}


def slugify(text: str) -> str:
    swapped = "".join(LETTERS.get(c, c) for c in unicodedata.normalize("NFD", text.lower().replace("å", "aa")) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", swapped).strip("-")


def goods(seed: str, n: int, kinds: dict[str, str], names: str, palette: list[str], sizes: list[str], blends: list, currency: str,
          low: int, high: int, step: int, ref: str, off: float = 0) -> list[dict]:
    """Products whose title is a pattern ("{} trøje") filled with a name. Some lack a model number or a fabric; some sizes are gone."""
    rng, out = random.Random(seed), []
    pool = {c: rng.sample(names.split(), len(names.split())) for c in kinds}
    for i in range(n):
        category = list(kinds)[i % len(kinds)]
        title = kinds[category].format(pool[category].pop())
        full = round(rng.uniform(low, high) / step) * step - off
        sale, sold_out = rng.random() < 0.3, rng.random() < 0.12
        raw, fibres = rng.choice(blends) if i % 14 != 9 else ("", None)
        out.append({"slug": slugify(title), "title": title, "category": category, "currency": currency,
                    "price": round(full * 0.75 / step) * step - off if sale else full, "price_original": full if sale else None,
                    "colors": rng.sample(palette, rng.randint(1, 3)), "sizes": list(sizes), "available": not sold_out,
                    "gone": list(sizes) if sold_out else [s for s in sizes[1:] if rng.random() < 0.2],
                    "raw": raw, "fibres": fibres, "style_ref": ref.format(2107 + 13 * i) if i % 12 != 7 else None, "image": f"{slugify(title)}.jpg"})
    return out


def doc(title: str, body: str, head: str = "", lang: str = "en", attrs: str = "") -> str:
    return (f'<!DOCTYPE html>\n<html lang="{lang}">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{E(title)}</title>\n{head}\n</head>\n<body{attrs}>\n{body}\n</body>\n</html>')


def anchors(links: dict[str, str], item: str = "<li>{}</li>") -> str:
    return "".join(item.format(f'<a href="{href}">{E(text)}</a>') for href, text in links.items())


def parts(rows: list, per: int) -> list[list]:
    return [rows[i:i + per] for i in range(0, len(rows), per)]


# --- stores ---------------------------------------------------------------

def f1() -> Store:
    host, pages = "bregnholm-strik.example", {}
    items = goods("bregn", 48, {"Trøjer": "{} trøje", "Cardigans": "{} cardigan", "Huer": "{} hue"}, "Alma Birk Dagny Ebba Freja Gro Hedda Inge Karla Liv Maren Nanna Oda Petra Runa Signe Tove Vigga",
                  ["Koks", "Lyng", "Mosgrøn", "Natur", "Rust", "Støvet blå"], ["XS", "S", "M", "L", "XL"],
                  [("70% uld, 30% alpaka", {"uld": 70, "alpaka": 30}), ("100% merinould", {"merinould": 100}), ("Yderside: 80% bomuld, 20% hør. For: 100% viskose", {"bomuld": 80, "hør": 20})],
                  "DKK", 249, 2400, 50, "BS {}", 1)
    cats = {f"/strik/{slugify(c)}": c for c in ("Trøjer", "Cardigans", "Huer")}
    service = {"/om-os": "Om os", "/handelsbetingelser": "Handelsbetingelser", "/vaskeguide": "Vaskeguide", "/kontakt": "Kontakt"}
    kr = lambda v: money(v) + " kr."  # noqa: E731
    path = lambda p: f"/strik/{slugify(p['category'])}/{p['slug']}.html"  # noqa: E731

    def frame(title: str, body: str, head: str = "") -> str:
        return doc(f"{title} | Bregnholm Strik", f'<div id="top"><a href="/"><img src="/gfx/logo.svg" alt="Bregnholm Strik"></a><ul id="hovedmenu">{anchors({**cats, **service})}</ul></div>'
                   f'<div id="indhold">{body}</div><div id="bund"><p>Alle priser er i DKK inkl. moms. Fri fragt over 499,00 kr.</p><ul>{anchors(service)}</ul></div>'
                   '<div id="cookie-lag"><p>Vi bruger cookies til statistik og markedsføring.</p><button>Kun nødvendige</button><button>Accepter alle</button></div>', head, "da")

    def tile(p: dict) -> str:
        was = f'<span class="foer">{kr(p["price_original"])}</span> ' if p["price_original"] else ""
        return f'<div class="vare"><a href="{path(p)}"><img src="/billeder/lille/{p["image"]}" alt=""></a><a class="varenavn" href="{path(p)}">{p["title"]}</a><div>{was}<span class="nu">{kr(p["price"])}</span></div></div>'

    for i, p in enumerate(items):
        was = f'<div class="foerpris">Før <span>{kr(p["price_original"])}</span></div>' if p["price_original"] else ""
        dots = "".join(f'<a href="#" class="farve" title="{c}"><img src="/gfx/farver/{slugify(c)}.png" alt="{c}"></a>' for c in p["colors"])
        sizes = "".join(f'<label class="str{" udsolgt" if s in p["gone"] else ""}"><input type="radio" name="str" value="{s}"{" disabled" if s in p["gone"] else ""}>{s}</label>' for s in p["sizes"])
        stock = '<p class="lager groen">På lager - sendes i dag</p><button>Læg i kurven</button>' if p["available"] else '<p class="lager roed">Udsolgt</p><button>Giv mig besked</button>'
        ref = f'<p class="varenr">Varenr.: {p["style_ref"]}</p>' if p["style_ref"] else ""
        fabric = f"<p><strong>Kvalitet:</strong> {p['raw']}</p>" if p["raw"] else ""
        pages[path(p)] = frame(p["title"], (
            f'<div class="sti"><a href="/">Forside</a> / <a href="/strik/{slugify(p["category"])}">{p["category"]}</a> / {p["title"]}</div>'
            f'<div class="venstre"><img id="stortbillede" src="/billeder/stor/{p["image"]}" alt="{p["title"]}"></div><div class="hoejre"><h1>{p["title"]}</h1>{ref}{was}<div class="pris">{kr(p["price"])}</div>'
            f'<div class="valg"><span>Farve</span>{dots}</div><div class="valg"><span>Størrelse</span>{sizes}</div>{stock}</div>'
            f'<div class="fane" id="beskrivelse"><p>Strikket på et lille værksted ved Limfjorden.</p>{fabric}<p><strong>Vask:</strong> Uldvask 30 grader</p></div>'
            f'<div class="karrusel"><h3>Andre købte også</h3>{tile(items[(i + 7) % 48])}{tile(items[(i + 20) % 48])}</div>'), f'<meta property="og:image" content="http://{host}/billeder/stor/{p["image"]}">')
    for url, c in cats.items():
        chunks = parts([p for p in items if p["category"] == c], 9)
        for n, some in enumerate(chunks, 1):
            nums = "".join(f"<b>{k}</b> " if k == n else f'<a href="{url}?side={k}">{k}</a> ' for k in range(1, len(chunks) + 1))
            pages[f"{url}?side={n}"] = frame(c, f'<h1>{c}</h1><div class="varer">{"".join(map(tile, some))}</div><div class="sider">Side: {nums}</div>')
        pages[url] = pages[f"{url}?side=1"]
    for url, name in service.items():
        pages[url] = frame(name, f"<h1>{name}</h1><p>Skriv til os på hverdage mellem 9 og 15.</p>")
    pages["/"] = frame("Dansk strik", f'<div class="forsidebanner"><h2>Vinterudsalg</h2><p>Spar 25% på udvalgte varer</p></div><h2>Populært lige nu</h2>{"".join(map(tile, items[4:8]))}')
    return Store("bregnholm", host, "/", "holdout", items, pages, robots="User-agent: *\nDisallow: /kurv\nDisallow: /kasse\n")


def f2() -> Store:
    host, pages = "indigoverandah.example", {}
    items = goods("verandah", 52, {"Sarees": "{} Saree", "Kurtas": "{} Kurta", "Dupattas": "{} Dupatta"}, "Aarohi Bela Chandni Devika Esha Gulnar Ishani Jhanvi Kamala Lavanya Mohini Nandini Pallavi Rohini Saanvi Tarini Urvi Vasudha Yamini",
                  ["Bottle Green", "Haldi Yellow", "Indigo", "Ivory", "Madder Red"], [], [("70% cotton, 30% silk", {"cotton": 70, "silk": 30}), ("100% mulberry silk", {"mulberry silk": 100}),
                  ("Body: 100% cotton | Lining: 100% viscose", {"cotton": 100}), ("55% linen, 45% cotton", {"linen": 55, "cotton": 45})], "INR", 1500, 145000, 500, "IV-{}", 1)
    rng = random.Random("kurta sizes")
    for p in items:                       # only kurtas come in sizes
        if p["category"] == "Kurtas":
            p["sizes"] = ["XS", "S", "M", "L", "XL", "XXL"]
            p["gone"] = [s for s in p["sizes"][1:] if rng.random() < 0.2] if p["available"] else p["sizes"]
    base, menu = f"http://{host}", {"/new-in.html": "New In", "/our-weavers": "Our Weavers", "/shipping-policy": "Shipping", "/contact": "Contact Us"}

    def rupees(v: float) -> str:          # 1,24,999: thousands, then pairs
        head, tail = f"{v:.0f}"[:-3], f"{v:.0f}"[-3:]
        return "₹" + re.sub(r"(?<=\d)(?=(\d\d)+$)", ",", head) + "," + tail

    def cost(p: dict, k: int) -> str:
        box = lambda kind, v: f'<span id="{kind}-{k}" data-price-amount="{v:.0f}" data-price-type="{kind}" class="price-wrapper"><span class="price">{rupees(v)}</span></span>'  # noqa: E731
        if not p["price_original"]:
            return f'<div class="price-box price-final_price"><span class="price-container">{box("finalPrice", p["price"])}</span></div>'
        return (f'<div class="price-box price-final_price"><span class="special-price"><span class="price-label">Special Price</span>{box("finalPrice", p["price"])}</span>'
                f'<span class="old-price"><span class="price-label">Regular Price</span>{box("oldPrice", p["price_original"])}</span></div>')

    def card(p: dict, k: int) -> str:
        return f'<li class="item product product-item"><a class="product-item-link" href="{base}/{p["slug"]}.html">{p["title"]}</a>{cost(p, k)}</li>'

    def frame(title: str, body: str, kind: str) -> str:
        return doc(title, f'<div class="page-wrapper"><header class="page-header"><a class="logo" href="{base}/">Indigo Verandah</a><nav class="navigation"><ul>{anchors(menu)}</ul></nav></header>'
                   f'<main id="maincontent" class="page-main">{body}</main><footer class="page-footer"><ul>{anchors(menu)}</ul><small>Free shipping in India above ₹2,999</small></footer></div>'
                   '<div class="message cookie"><p>We use cookies to make your experience better.</p><button>Allow Cookies</button></div>', '<script>var BASE_URL = "/";</script>', "en-IN", f' class="{kind}"')

    for i, p in enumerate(items):
        ids = {(c, s): str(5000 + i * 20 + k) for k, (c, s) in enumerate(itertools.product(p["colors"], p["sizes"] or [None]))}
        live = lambda c, s: p["available"] and s not in p["gone"]  # noqa: E731
        options = {"93": {"id": "93", "code": "color", "label": "Colour", "options": [{"id": str(40 + k), "label": c, "products": [v for (a, s), v in ids.items() if a == c and live(a, s)]} for k, c in enumerate(p["colors"])]}}
        if p["sizes"]:
            options["144"] = {"id": "144", "code": "size", "label": "Size", "options": [{"id": str(160 + k), "label": z, "products": [v for (a, s), v in ids.items() if s == z and live(a, s)]} for k, z in enumerate(p["sizes"])]}
        config = {"[data-role=swatch-options]": {"Swatches/js/swatch-renderer": {"jsonConfig": {"attributes": options, "currencyFormat": "₹%s", "prices": {"finalPrice": {"amount": p["price"]}}, "productId": str(900 + i)}}}}
        rows = {"Style Code": p["style_ref"], "Fabric": p["raw"], "Wash Care": "Dry clean only", "Country of Origin": "India"}
        table = "".join(f'<tr><th class="col label" scope="row">{k}</th><td class="col data" data-th="{k}">{E(v)}</td></tr>' for k, v in rows.items() if v)
        stock = '<div class="stock available" title="Availability"><span>In stock</span></div>' if p["available"] else '<div class="stock unavailable" title="Availability"><span>Out of stock</span></div>'
        pages[f"/{p['slug']}.html"] = frame(p["title"], (
            f'<div class="breadcrumbs"><ul class="items"><li><a href="/">Home</a></li><li><a href="/new-in.html">New In</a></li><li>{p["category"]}</li><li><strong>{p["title"]}</strong></li></ul></div>'
            f'<div class="product-info-main"><h1 class="page-title"><span class="base">{p["title"]}</span></h1>{cost(p, 900 + i)}{stock}<div class="swatch-opt" data-role="swatch-options"></div>'
            f'<script type="text/x-magento-init">{json.dumps(config, ensure_ascii=False)}</script></div><div class="product media"><img class="gallery-placeholder__image" alt="main product photo" src="{base}/media/catalog/product/{p["image"]}"></div>'
            f'<div class="additional-attributes-wrapper"><table id="product-attribute-specs-table"><caption>More Information</caption><tbody>{table}</tbody></table></div>'
            f'<div class="block upsell"><strong>You may also like</strong><ol>{card(items[(i + 5) % 52], 1)}{card(items[(i + 11) % 52], 2)}</ol></div>'), "catalog-product-view")
    chunks = parts(items, 16)
    for n, some in enumerate(chunks, 1):
        after = f'<li class="item pages-item-next"><a class="action next" href="{base}/new-in.html?p={n + 1}" title="Next"><span>Next</span></a></li>' if n < len(chunks) else ""
        pages[f"/new-in.html?p={n}"] = frame("New In", f'<h1>New In</h1><p class="toolbar-amount">Items {n * 16 - 15}-{min(n * 16, 52)} of 52</p><ol class="products list items">{"".join(card(p, k) for k, p in enumerate(some))}</ol><ul class="pages-items">{after}</ul>', "catalog-category-view")
    pages["/new-in.html"] = pages["/new-in.html?p=1"]
    for url in ("/our-weavers", "/shipping-policy", "/contact"):
        pages[url] = frame(menu[url], f"<h1>{menu[url]}</h1><p>Handloom, made to order by families we know.</p>", "cms-page-view")
    pages["/"] = frame("Indigo Verandah", '<div class="banner"><h2>The wedding edit</h2><a href="/new-in.html">Shop now</a></div>', "cms-index-index")
    return Store("verandah", host, "/new-in.html", "holdout", items, pages, robots="User-agent: *\nDisallow: /checkout/\nDisallow: /customer/\nDisallow: /catalogsearch/\n")


def f3() -> Store:
    host, pages = "pilosfos.example", {}
    items = goods("pilos", 25, {"Βάζα": "Βάζο {}", "Κούπες": "Κούπα {}", "Φωτιστικά": "Φωτιστικό {}"}, "Άνδρος Θάσος Ίος Κέα Λέρος Μήλος Νάξος Πάρος Σάμος Τήνος Ύδρα Χίος", ["Άσπρο", "Γαλάζιο", "Μαύρο", "Ώχρα"], ["Μικρό", "Μεσαίο", "Μεγάλο"],
                  [("Πηλός", None), ("Πορσελάνη", None), ("Κεραμικό με σμάλτο", None)], "EUR", 14, 190, 1, "PF{}", 0.5)
    menu = {"/keramika": "Όλα τα προϊόντα", "/ergastiri": "Το εργαστήρι", "/apostoles": "Αποστολές", "/epikoinonia": "Επικοινωνία"}
    eur = lambda v: money(v) + "€"  # noqa: E731

    def frame(title: str, body: str) -> str:
        return doc(title, f'<nav id="top"><span>Τηλ. 210 0000000</span></nav><header><div id="logo"><a href="/">Πηλός &amp; Φως</a></div></header><nav id="menu"><ul class="nav navbar-nav">{anchors(menu)}</ul></nav>'
                   f'<div class="container">{body}</div><footer><div class="container"><h5>Πληροφορίες</h5><ul class="list-unstyled">{anchors(menu)}</ul></div></footer><div class="cookie">Χρησιμοποιούμε cookies. <a href="/apostoles">Μάθετε περισσότερα</a></div>',
                   '<link href="/catalog/view/theme/default/stylesheet.css" rel="stylesheet">', "el")

    def thumb(p: dict) -> str:
        now = f'<span class="price-new">{eur(p["price"])}</span> <span class="price-old">{eur(p["price_original"])}</span>' if p["price_original"] else eur(p["price"])
        return f'<div class="product-thumb"><div class="image"><a href="/keramika/{p["slug"]}"><img src="/image/cache/{p["slug"]}-228x228.jpg" alt="{p["title"]}"></a></div><div class="caption"><h4><a href="/keramika/{p["slug"]}">{p["title"]}</a></h4><p class="price">{now} <span class="price-tax">Χωρίς ΦΠΑ: {eur(p["price"] / 1.24)}</span></p></div></div>'

    for i, p in enumerate(items):
        info = "".join(f"<li>{k}: {v}</li>" for k, v in [("Κωδικός Προϊόντος", p["style_ref"]), ("Διαθεσιμότητα", "Σε απόθεμα" if p["available"] else "Εξαντλημένο")] if v)
        cost = f'<li><span style="text-decoration: line-through;">{eur(p["price_original"])}</span></li>' if p["price_original"] else ""
        extra = {"Μεσαίο": " (+6,00€)", "Μεγάλο": " (+14,00€)"}
        sizes = "".join(f'<option value="{70 + k}">{s}{extra.get(s, "")}</option>' for k, s in enumerate(p["sizes"]))
        colors = "".join(f'<div class="radio"><label><input type="radio" name="option[218]" value="{k}"> {c}</label></div>' for k, c in enumerate(p["colors"]))
        spec = f"<tr><td>Υλικό</td><td>{p['raw']}</td></tr>" if p["raw"] else ""
        pages[f"/keramika/{p['slug']}"] = frame(p["title"], (
            f'<ul class="breadcrumb"><li><a href="/">Αρχική</a></li><li><a href="/keramika">{p["category"]}</a></li><li><a href="/keramika/{p["slug"]}">{p["title"]}</a></li></ul>'
            f'<div class="col-sm-8"><ul class="thumbnails"><li><a class="thumbnail" href="/image/catalog/{p["image"]}"><img src="/image/catalog/{p["image"]}" alt="{p["title"]}"></a></li></ul>'
            f'<div class="tab-content"><div id="tab-description"><p>Φτιαγμένο στο χέρι, κάθε κομμάτι είναι λίγο διαφορετικό.</p></div><table class="table table-bordered"><thead><tr><td colspan="2">Χαρακτηριστικά</td></tr></thead><tbody>{spec}<tr><td>Φροντίδα</td><td>Πλύσιμο στο χέρι</td></tr></tbody></table></div></div>'
            f'<div class="col-sm-4"><h1>{p["title"]}</h1><ul class="list-unstyled">{info}</ul><ul class="list-unstyled">{cost}<li><h2>{eur(p["price"])}</h2></li><li>Χωρίς ΦΠΑ: {eur(p["price"] / 1.24)}</li></ul>'
            f'<div id="product"><h3>Διαθέσιμες επιλογές</h3><div class="form-group required"><label class="control-label">Μέγεθος</label><select name="option[217]"><option value=""> --- Παρακαλώ επιλέξτε --- </option>{sizes}</select></div>'
            f'<div class="form-group required"><label class="control-label">Χρώμα</label>{colors}</div><button id="button-cart">Καλάθι</button></div></div>'
            f'<h3>Σχετικά προϊόντα</h3><div class="row">{thumb(items[(i + 4) % 25])}{thumb(items[(i + 9) % 25])}</div>'))
    chunks = parts(items, 9)
    for n, some in enumerate(chunks, 1):
        nums = "".join(f'<li class="active"><span>{k}</span></li>' if k == n else f'<li><a href="/keramika?page={k}">{k}</a></li>' for k in range(1, len(chunks) + 1))
        more = f'<li><a href="/keramika?page={n + 1}">&gt;</a></li><li><a href="/keramika?page={len(chunks)}">&gt;|</a></li>' if n < len(chunks) else ""
        pages[f"/keramika?page={n}"] = frame("Όλα τα προϊόντα", f'<h2>Όλα τα προϊόντα</h2><div class="row">{"".join(map(thumb, some))}</div><ul class="pagination">{nums}{more}</ul><div>Εμφάνιση {n * 9 - 8} έως {min(n * 9, 25)} από 25 ({len(chunks)} Σελίδες)</div>')
    pages["/keramika"] = pages["/keramika?page=1"]
    for url in ("/ergastiri", "/apostoles", "/epikoinonia"):
        pages[url] = frame(menu[url], f"<h1>{menu[url]}</h1><p>Ανοιχτά Τρίτη με Σάββατο.</p>")
    pages["/"] = frame("Πηλός & Φως", '<div class="slideshow"><img src="/image/banner.jpg" alt="Καλοκαιρινή συλλογή"></div><p><a href="/keramika">Δείτε τα κεραμικά</a></p>')
    return Store("pilosfos", host, "/keramika", "holdout", items, pages)


def f4() -> Store:
    host, pages = "portagenord.example", {}
    items = goods("portage", 45, {"Sacs à dos": "Sac à dos {}", "Fourre-tout": "Fourre-tout {}", "Sacoches": "Sacoche {}"}, "Abitibi Bécancour Chicoutimi Gatineau Harricana Lanaudière Manicouagan Nemiscau Outardes Péribonka Rupert Saguenay Tadoussac Ungava Yamaska Mistassini",
                  ["Ardoise", "Épinette", "Moutarde", "Noir", "Rouille"], ["18 L", "26 L"], [("Extérieur : 100 % nylon recyclé. Doublure : 100 % polyester", {"nylon recyclé": 100}), ("60 % coton, 40 % chanvre", {"coton": 60, "chanvre": 40}),
                  ("100 % coton ciré", {"coton ciré": 100})], "CAD", 60, 1250, 5, "PN{}", 0.05)
    base, menu = f"http://{host}", {"/fr/boutique": "Boutique", "/fr/a-propos": "À propos", "/fr/garantie": "Garantie", "/fr/journal": "Journal"}
    cad = lambda v: money(v, "\u00a0") + "\u00a0$"  # noqa: E731

    def frame(title: str, body: str, head: str = "") -> str:
        return doc(f"{title} – Portage Nord", f'<a class="skip" href="#contenu">Aller au contenu</a><header class="Header_root__x81Ka"><a href="/fr">Portage Nord</a><nav aria-label="Principal"><ul>{anchors(menu)}</ul></nav></header><main id="contenu">{body}</main>'
                   f'<footer class="Footer_root__p02Lz"><p>Livraison gratuite dès 99 $ au Canada</p><ul>{anchors(menu)}</ul></footer><div role="dialog" aria-label="Témoins"><p>Ce site utilise des témoins (cookies).</p><button>Refuser</button></div>', head, "fr-CA")

    def tile(p: dict) -> str:
        return f'<article class="Tile_tile__9sQpe"><a href="/fr/produits/{p["slug"]}"><h3>{p["title"]}</h3></a><p>{cad(p["price"])}</p></article>'

    for i, p in enumerate(items):
        url = f"{base}/fr/produits/{p['slug']}"
        variants = [{"@type": "Product", "sku": f"{70000 + i * 10 + k}", "color": c, "size": s, "image": f"{base}/images/{p['image']}", "offers": {"@type": "Offer", "url": f"{url}?variante={k}", "price": p["price"], "priceCurrency": "CAD",
                     "availability": f"https://schema.org/{'OutOfStock' if s in p['gone'] else 'InStock'}"}} for k, (c, s) in enumerate(itertools.product(p["colors"], p["sizes"]))]
        group = {"@context": "https://schema.org", "@type": "ProductGroup", "name": p["title"], "url": url, "brand": {"@type": "Brand", "name": "Portage Nord"}, "variesBy": ["https://schema.org/color", "https://schema.org/size"], "hasVariant": variants}
        if p["style_ref"]:
            group["productGroupID"] = p["style_ref"]
        was = f'<s class="Price_compare__Qe1x0"><span class="sr-only">Prix courant</span> {cad(p["price_original"])}</s>' if p["price_original"] else ""
        chips = "".join(f'<li><label><input type="radio" name="couleur" value="{c}"><span>{c}</span></label></li>' for c in p["colors"])
        sizes = "".join(f'<li><label><input type="radio" name="format" value="{s}"{" disabled" if s in p["gone"] else ""}><span>{s}</span></label></li>' for s in p["sizes"])
        ref = f"<p>Modèle {p['style_ref']}</p>" if p["style_ref"] else ""
        fabric = f"<h3>Matières</h3><p>{p['raw']}</p>" if p["raw"] else ""
        pages[f"/fr/produits/{p['slug']}"] = frame(p["title"], (
            f'<nav aria-label="Fil d’Ariane"><ol><li><a href="/fr">Accueil</a></li><li><a href="/fr/boutique">{p["category"]}</a></li><li aria-current="page">{p["title"]}</li></ol></nav><img src="/images/{p["image"]}" alt="{p["title"]}" width="1200">'
            f'<h1>{p["title"]}</h1>{ref}<div class="Price_root__Zb3dd">{was}<span class="Price_current__k9Wq2">{cad(p["price"])}</span></div><fieldset><legend>Couleur</legend><ul>{chips}</ul></fieldset><fieldset><legend>Format</legend><ul>{sizes}</ul></fieldset>'
            f'<button{"" if p["available"] else " disabled"}>{"Ajouter au panier" if p["available"] else "Épuisé"}</button><section><h2>Détails</h2><p>Cousu à Trois-Rivières. Bretelles réglables.</p>{fabric}</section>'
            f'<section><h2>Complétez l’équipement</h2>{tile(items[(i + 8) % 45])}{tile(items[(i + 13) % 45])}</section>'), f'<link rel="canonical" href="{url}"><script type="application/ld+json">{json.dumps(group)}</script>')
    pages["/fr/boutique"] = frame("Boutique", f'<h1>Boutique</h1><p>12 produits affichés sur 45</p>{"".join(map(tile, items[:12]))}<button type="button">Afficher plus</button>')
    for url, text in list(menu.items())[1:]:
        pages[url] = frame(text, f"<h1>{text}</h1><p>Nos sacs sont réparés gratuitement pendant dix ans.</p>")
    pages["/fr"] = frame("Accueil", f'<section><h1>Prêts pour la neige</h1><a href="/fr/boutique">Magasiner</a></section>{"".join(map(tile, items[20:23]))}')
    pages["/sitemap.xml"] = index([f"{base}/sitemaps/pages.xml", f"{base}/sitemaps/produits-1.xml", f"{base}/sitemaps/produits-2.xml"])
    pages["/sitemaps/pages.xml"] = sitemap([base + u for u in ["/fr", *menu]])
    for n, some in enumerate(parts(items, 30), 1):
        pages[f"/sitemaps/produits-{n}.xml"] = sitemap([f"{base}/fr/produits/{p['slug']}" for p in some])
    return Store("portage", host, "/fr/boutique", "holdout", items, pages, robots=f"User-agent: *\nDisallow: /fr/panier\nSitemap: {base}/sitemap.xml\n")


def f5() -> Store:
    host, pages = "hamacasxibal.example", {}
    items = goods("xibal", 42, {"Hamacas": "Hamaca {}", "Sillas colgantes": "Silla colgante {}", "Cojines": "Cojín {}"}, "Akumal Bacalar Celestún Dzilam Ekbalam Holbox Izamal Kabah Maní Ozkutz Progreso Sisal Ticul Uxmal Valladolid",
                  ["Arena", "Buganvilia", "Coral", "Jade", "Turquesa"], ["Individual", "Matrimonial", "King"], [("100% algodón", {"algodón": 100}), ("Tejido: 65% algodón, 35% nailon. Brazos: 100% poliéster", {"algodón": 65, "nailon": 35}), ("100% henequén", {"henequén": 100})],
                  "MXN", 380, 6400, 10, "HX-{}")
    for p in items:
        if p["category"] != "Hamacas":    # one size, nothing to choose
            p["sizes"] = p["gone"] = []
    menu = {"/catalogo": "Catálogo", "/taller": "El taller", "/envios": "Envíos y devoluciones", "/preguntas": "Preguntas frecuentes"}
    mxn = lambda v: "$" + money(v, ",", ".")  # noqa: E731

    def frame(title: str, body: str, payload: object) -> str:
        flight = json.dumps([1, "7:" + json.dumps(["$", "$L9", None, payload], ensure_ascii=False) + "\n"], ensure_ascii=False)
        return doc(title, f'<div class="flex min-h-screen flex-col"><header class="sticky top-0 border-b bg-white"><a class="font-bold" href="/">Hamacas Xibal</a><nav class="flex gap-6">{anchors(menu, "{}")}</nav></header><main class="mx-auto max-w-6xl px-4">{body}</main>'
                   f'<footer class="mt-20 bg-stone-100 p-8 text-sm"><p>Precios en pesos mexicanos (MXN), IVA incluido.</p><div class="flex gap-4">{anchors(menu, "{}")}</div></footer></div><div class="fixed bottom-4 rounded-xl p-4 shadow">Usamos cookies propias y de terceros. <button>Entendido</button></div>'
                   f'<script>(self.__next_f=self.__next_f||[]).push([0])</script><script>self.__next_f.push({flight})</script>', "", "es-MX")

    def tile(p: dict) -> str:
        return f'<a class="group block" href="/p/{p["slug"]}"><img class="aspect-square rounded-lg" src="/fotos/{p["image"]}?w=400" alt=""><span class="mt-2 block text-sm">{p["title"]}</span><span class="text-sm font-semibold">{mxn(p["price"])}</span></a>'

    for i, p in enumerate(items):
        was = f'<span class="text-lg text-stone-400 line-through">{mxn(p["price_original"])}</span>' if p["price_original"] else ""
        colors = "".join(f'<button class="h-8 w-8 rounded-full border" type="button" aria-label="{c}" title="{c}"></button>' for c in p["colors"])
        sizes = "".join(f'<button class="rounded border px-3 py-2{" line-through opacity-40" if s in p["gone"] else ""}" type="button"{" disabled" if s in p["gone"] else ""}>{s}</button>' for s in p["sizes"])
        sizes = f'<div class="mt-6"><p class="text-sm font-medium">Tamaño</p><div class="flex gap-2">{sizes}</div></div>' if sizes else ""
        buy = '<button class="mt-8 w-full rounded-full bg-emerald-700 py-3 text-white">Agregar al carrito</button>' if p["available"] else '<button class="mt-8 w-full rounded-full bg-stone-300 py-3" disabled>Agotado</button>'
        ref = f'<p class="text-xs text-stone-500">Modelo {p["style_ref"]}</p>' if p["style_ref"] else ""
        fabric = f"<p>{p['raw']}</p>" if p["raw"] else ""
        data = {"producto": {"nombre": p["title"], "categoria": p["category"], "modelo": p["style_ref"], "precio": p["price"], "precioAnterior": p["price_original"], "moneda": "MXN", "colores": p["colors"], "tamanos": [{"nombre": s, "agotado": s in p["gone"]} for s in p["sizes"]],
                             "disponible": p["available"], "foto": f"/fotos/{p['image']}"}}
        pages[f"/p/{p['slug']}"] = frame(p["title"], (
            f'<div class="py-4 text-sm text-stone-500"><a href="/">Inicio</a><span class="mx-2">/</span><a href="/catalogo">{p["category"]}</a><span class="mx-2">/</span><span>{p["title"]}</span></div><div class="grid gap-10 md:grid-cols-2"><img class="rounded-2xl" src="/fotos/{p["image"]}" alt="{p["title"]}"><div>'
            f'<h1 class="text-3xl font-semibold">{p["title"]}</h1>{ref}<div class="mt-4 flex items-baseline gap-3"><span class="text-2xl">{mxn(p["price"])}</span>{was}</div><div class="mt-6"><p class="text-sm font-medium">Color</p><div class="flex gap-2">{colors}</div></div>{sizes}{buy}'
            f'<details class="mt-8 border-t py-4"><summary>Materiales y cuidado</summary>{fabric}<p>Lavar a mano y secar a la sombra.</p></details><details class="border-t py-4"><summary>Envío</summary><p>Gratis en compras mayores a $1,500.00</p></details></div></div>'
            f'<h2 class="mt-16 text-xl">También te puede gustar</h2><div class="grid grid-cols-4 gap-4">{tile(items[(i + 3) % 42])}{tile(items[(i + 10) % 42])}</div>'), data)
    chunks, cursors = parts(items, 15), ["", "?despues=aG9sYm94", "?despues=c2lzYWw"]
    for n, some in enumerate(chunks):
        more = f'<a class="mx-auto mt-10 block w-fit rounded-full border px-6 py-3" href="/catalogo{cursors[n + 1]}">Ver más productos</a>' if n < 2 else ""
        pages["/catalogo" + cursors[n]] = frame("Catálogo", f'<h1 class="py-8 text-3xl">Catálogo</h1><div class="grid grid-cols-3 gap-6">{"".join(map(tile, some))}</div>{more}', {"total": 42})
    for url, text in list(menu.items())[1:]:
        pages[url] = frame(text, f'<h1 class="py-8 text-3xl">{text}</h1><p>Tejemos en Yucatán desde 1987.</p>', {})
    pages["/"] = frame("Hamacas Xibal", '<section class="py-24 text-center"><h1 class="text-5xl">La siesta perfecta</h1><a href="/catalogo">Ver catálogo</a></section>', {})
    return Store("xibal", host, "/catalogo", "holdout", items, pages)


# --- sites that sell nothing ----------------------------------------------

def named(rng: random.Random, first: str, second: str, n: int) -> list[str]:
    return [f"{a} {b}" for a, b in rng.sample(list(itertools.product(first.split(), second.split(","))), n)]


def f6() -> Store:
    """Everything is in the list, under a heading for each region."""
    rng, host, rows, pages = random.Random("cheese"), "curdguild.example", [], {}
    regions = ["Saltmarsh Coast", "Upper Wold", "Fen Country", "Hazel Downs", "Quarry Hills", "Long Valley", "Heath and Forest", "Three Rivers", "Northern Isles"]
    names = named(rng, "Ashen Old Little Bramble Drover's Abbot's Smoked Lantern Widow's", "Tolley,Marrick,Hobb,Fennimore,Pellet,Sorrel,Wheel,Cobble", 52)
    for i, name in enumerate(names):
        rows.append({"cheese": name, "region": regions[i * 9 // 52], "milk": rng.choice(["Cow", "Sheep", "Goat", "Buffalo"]), "aged": f"{rng.randrange(2, 24)} months" if i % 9 != 4 else "",
                     "maker": f"{rng.choice(['Pask', 'Lorrimer', 'Dunnock', 'Eldritch', 'Yarrow'])} {rng.choice(['Dairy', 'Farm', '& Daughters'])}"})
    links = {"/": "Home", "/cheeses.html": "The cheese list", "/join.html": "Join the guild", "/judging.html": "Judging rules"}

    def frame(title: str, body: str) -> str:
        return doc(f"{title} - The Curd Guild", f'<header><p class="brand">The Curd Guild</p><nav><ul>{anchors(links)}</ul></nav></header><div class="wrap">{body}<aside><h3>Next tasting</h3><ul><li>Village hall, first Friday, £8.00</li><li>Bring your own knife</li></ul></aside></div>'
                   '<footer><p>We only use cookies that keep you signed in.</p></footer>', '<link rel="stylesheet" href="/style.css">')

    files = ["/cheeses.html", "/cheeses-2.html", "/cheeses-3.html"]
    for n, some in enumerate(parts(regions, 3)):
        body = ""
        for region in some:
            entries = "".join(f'<li><h3>{E(r["cheese"])}</h3><p><span class="milk {r["milk"].lower()}">{r["milk"]}</span> milk{", aged " + r["aged"] if r["aged"] else ""}</p><p class="by">Made by {E(r["maker"])}</p></li>' for r in rows if r["region"] == region)
            body += f'<section class="region"><h2>{region}</h2><ul class="cheeses">{entries}</ul></section>'
        nav = " | ".join(f"<strong>{k + 1}</strong>" if k == n else f'<a href="{f}">{k + 1}</a>' for k, f in enumerate(files))
        pages[files[n]] = frame("The cheese list", f"<h1>The cheese list</h1><p>52 cheeses from nine regions, as entered by our members.</p>{body}<p class='pages'>Pages: {nav}</p>")
    pages["/join.html"], pages["/judging.html"] = frame("Join", "<h1>Join the guild</h1><p>£24 a year.</p>"), frame("Judging", "<h1>Judging rules</h1><p>Rind, paste, aroma, taste.</p>")
    pages["/"] = frame("Home", '<h1>Welcome</h1><p>See <a href="/cheeses.html">the cheese list</a>.</p>')
    return Store("curdguild", host, "/cheeses.html", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="cheese")


def f7() -> Store:
    """A lending library of board games, in German: each fact has an icon whose alt text is its label."""
    rng, host, rows, pages = random.Random("spiele"), "wuerfelturm.example", [], {}
    for i, name in enumerate(named(rng, "Karawane Kontor Laterne Leuchtkäfer Mühle Nebel Zirkus Drache", "am Fluss,im Moor,der Zünfte,um Mitternacht,von Ostra,ohne König,auf Reisen", 43)):
        low = rng.randrange(1, 4)
        rows.append({"game": name, "author": f"{rng.choice(['Jule', 'Henrik', 'Mira', 'Tobias', 'Anke'])} {rng.choice(['Brandtner', 'Osterloh', 'Wiesel', 'Kranich'])}" if i % 10 != 6 else "", "players": f"{low}–{low + rng.randrange(1, 5)}",
                     "duration": f"{rng.randrange(3, 25) * 5} Minuten", "age": rng.choice([6, 8, 10, 12, 14]), "year": rng.randrange(1994, 2026), "status": rng.choice(["verfügbar", "verfügbar", "ausgeliehen"])})
    links = {"/spiele/": "Spiele", "/ausleihe/": "So geht’s", "/spieleabend/": "Spieleabend", "/impressum/": "Impressum"}
    path = lambda r: f"/spiele/{slugify(r['game'])}/"  # noqa: E731

    def frame(title: str, body: str, kind: str) -> str:
        return doc(f"{title} – Würfelturm Spieleverleih", f'<header class="wp-block-template-part"><p class="wp-block-site-title"><a href="/">Würfelturm Spieleverleih</a></p><nav class="wp-block-navigation"><ul>{anchors(links)}</ul></nav></header><main class="wp-block-group">{body}</main>'
                   f'<footer class="wp-block-template-part"><p>Leihgebühr 3 € pro Woche, Kaution 20 €</p><ul>{anchors(links)}</ul></footer><div class="cmplz-cookiebanner">Wir verwenden Cookies, um unsere Website zu verbessern. <button>Akzeptieren</button></div>', '<meta name="generator" content="WordPress 6.8">', "de", f' class="{kind}"')

    for i, r in enumerate(rows):
        facts = [("spieler", "Spieler", r["players"]), ("dauer", "Dauer", r["duration"]), ("alter", "Alter", f"ab {r['age']} Jahren"), ("jahr", "Erscheinungsjahr", r["year"])]
        icons = "".join(f'<li><img src="/wp-content/themes/turm/icons/{f}.svg" alt="{label}" width="24"> {v}</li>' for f, label, v in facts)
        by = f'<p class="has-small-font-size">von {r["author"]}</p>' if r["author"] else ""
        near = "".join(f'<li><a href="{path(o)}">{o["game"]}</a> ({o["players"]} Spieler, {o["duration"]})</li>' for o in (rows[(i + 6) % 43], rows[(i + 17) % 43]))
        pages[path(r)] = frame(r["game"], f'<h1 class="wp-block-post-title">{r["game"]}</h1>{by}<p class="leihstatus {"frei" if r["status"] == "verfügbar" else "weg"}">Zurzeit: <strong>{r["status"]}</strong></p><div class="entry-content"><ul class="spielinfo">{icons}</ul>'
                               f'<p>Regeln auf Deutsch, Schachtel geprüft im {rng.choice(["März", "Mai", "Juni"])}.</p></div><h2>Ähnliche Spiele</h2><ul>{near}</ul>', "single-spiel")
    chunks = parts(rows, 10)
    for n, some in enumerate(chunks, 1):
        cards = "".join(f'<li class="wp-block-post"><h2 class="wp-block-post-title"><a href="{path(r)}">{r["game"]}</a></h2><div class="wp-block-post-excerpt"><p>Ein Spiel für lange Abende …</p></div></li>' for r in some)
        after = f'<a class="wp-block-query-pagination-next" href="/spiele/page/{n + 1}/">Nächste Seite</a>' if n < len(chunks) else ""
        pages["/spiele/" if n == 1 else f"/spiele/page/{n}/"] = frame("Spiele", f'<h1>Unsere Spiele</h1><ul class="wp-block-post-template">{cards}</ul><nav class="wp-block-query-pagination">{after}</nav>', "archive")
    for url, text in list(links.items())[1:]:
        pages[url] = frame(text, f"<h1>{text}</h1><p>Geöffnet mittwochs von 16 bis 19 Uhr.</p>", "page")
    pages["/"] = frame("Start", '<h1>43 Spiele zum Ausleihen</h1><a href="/spiele/">Alle Spiele</a>', "home")
    return Store("wuerfelturm", host, "/spiele/", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="board game")


def f8() -> Store:
    """A hand-made site from long ago: no classes, tables for layout, one index per county."""
    rng, host, rows, pages = random.Random("trees"), "notabletrees.example", [], {}
    kinds = {"Oak": "Pedunculate oak", "Yew": "Common yew", "Lime": "Small-leaved lime", "Ash": "Common ash", "Cedar": "Cedar of Lebanon"}
    counties = ["Averleigh", "Cawdshire", "Mossworth", "Penhallick", "Strathorne", "Wyremouth"]
    for i, name in enumerate(named(rng, "Kilmorna Abbey Hangman's Priory Tollgate Schoolhouse Bishop's Millpond Ferryman's Crossroads", ",".join(kinds), 46)):
        rows.append({"tree": name, "species": kinds[name.split()[-1]], "county": counties[i % 6], "height": f"{rng.randrange(90, 380) / 10} m", "girth": f"{rng.randrange(210, 1050) / 100:.2f} m",
                     "planted": f"about {rng.randrange(120, 190) * 10}" if i % 7 != 3 else "", "condition": rng.choice(["Good", "Fair", "Poor", "Hollow"])})

    def frame(title: str, body: str, up: str) -> str:
        bar = " | ".join(f'<a href="{up}{h}">{t}</a>' for h, t in {"index.htm": "Front page", "measure.htm": "How we measure", "report.htm": "Report a tree"}.items())
        return (f'<HTML><HEAD><TITLE>{E(title)}</TITLE></HEAD>\n<BODY BGCOLOR="#FFFFEE"><TABLE WIDTH="760" ALIGN="center"><TR><TD COLSPAN="2"><FONT SIZE="5">Register of Notable Trees</FONT></TD></TR>'
                f'<TR><TD COLSPAN="2">{bar}</TD></TR><TR><TD WIDTH="160" VALIGN="top"><IMG SRC="{up}leaf.gif"></TD><TD>{body}</TD></TR></TABLE>\n<HR><SMALL>Last updated by the registrar. This site sets no cookies.</SMALL></BODY></HTML>')

    for i, r in enumerate(rows):
        facts = [("Species", r["species"]), ("County", r["county"]), ("Height", r["height"]), ("Girth at 1.5 m", r["girth"]), ("Planted", r["planted"]), ("Condition", r["condition"])]
        table = "".join(f'<TR><TD ALIGN="right"><B>{k}:</B></TD><TD>{v}</TD></TR>\n' for k, v in facts if v)
        other = rows[(i + 6) % 46]
        pages[f"/tree/{i + 101}.htm"] = frame(r["tree"], f'<H2>{E(r["tree"])}</H2><TABLE BORDER="1" CELLPADDING="4">{table}</TABLE><P>Measured by volunteers with a tape and a clinometer.</P>'
                                              f'<P>See also: <A HREF="{(i + 6) % 46 + 101}.htm">{E(other["tree"])}</A>, height {other["height"]}.</P><P><A HREF="../county/{r["county"].lower()}.htm">Back to {r["county"]}</A></P>', "../")
    for c in counties:
        listed = "".join(f'<LI><A HREF="../tree/{i + 101}.htm">{E(r["tree"])}</A>' for i, r in enumerate(rows) if r["county"] == c)
        pages[f"/county/{c.lower()}.htm"] = frame(f"Trees in {c}", f"<H2>Trees in {c}</H2><UL>{listed}</UL>", "../")
    pages["/measure.htm"] = frame("How we measure", "<H2>How we measure</H2><P>Girth is taken at 1.5 m above the ground.</P>", "")
    pages["/report.htm"] = frame("Report a tree", "<H2>Report a tree</H2><P>Write to the registrar with a photograph.</P>", "")
    pages["/index.htm"] = pages["/"] = frame("Register of Notable Trees", "<P>There are 46 trees on the register. Choose a county:</P><UL>" + "".join(f'<LI><A HREF="county/{c.lower()}.htm">{c}</A>' for c in counties) + "</UL>", "")
    return Store("notabletrees", host, "/index.htm", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="tree")


def f9() -> Store:
    rng, host, rows, pages = random.Random("signal"), "slowsignal.example", [], {}
    months = "January February March April May June July August September October November December".split()
    for i, name in enumerate(named(rng, "Why How When Where", "Bridges Sing,Maps Lie,Rivers Turn,Clocks Drift,Cities Sleep,Salt Travels,Glass Remembers,Engines Learn,Forests Talk,Numbers Wander,Kites Hold,Letters Vanish,Islands Move,Bread Rises", 56)):
        rows.append({"title": name, "guest": f"{rng.choice(['Dr Imre', 'Nadia', 'Corwin', 'Beatriz', 'Oluwaseun', 'Linnea'])} {rng.choice(['Vantongeren', 'Achterberg', 'Moreau-Lind', 'Okonjo', 'Castellane'])}" if i % 8 != 5 else "",
                     "season": 4 - i // 14, "length": f"{rng.randrange(21, 75)} min", "published": f"{28 - i % 14 // 6 * 9 - i % 7} {months[11 - i % 14 // 2]} {2025 - i // 14}"})
    links = {"/": "Home", "/episodes": "Episodes", "/about": "About", "/support": "Support the show"}

    def frame(title: str, body: str) -> str:
        return doc(f"{title} | Slow Signal", f'<div class="navbar w-nav"><a href="/" class="brand w-nav-brand">Slow Signal</a><nav role="navigation" class="w-nav-menu">{anchors(links, "{}")}</nav></div>{body}'
                   f'<div class="footer"><div class="w-container"><div>New episodes every other week. Members from £4 a month.</div>{anchors(links, "{}")}</div></div><div class="cookie-bar"><div>This site uses cookies to count listens.</div><a href="/about" class="w-button">OK</a></div>', '<link href="/css/slow-signal.webflow.css" rel="stylesheet">')

    for i, r in enumerate(rows):
        guest = f'<div class="meta-block"><div class="meta-label">Guest</div><div class="meta-value">{r["guest"]}</div></div>' if r["guest"] else ""
        nexts = "".join(f'<div role="listitem" class="w-dyn-item"><a href="/episodes/{slugify(o["title"])}" class="mini-card w-inline-block"><h4>{o["title"]}</h4><div>{o["length"]}</div></a></div>' for o in (rows[(i + 1) % 56], rows[(i + 23) % 56]))
        pages[f"/episodes/{slugify(r['title'])}"] = frame(r["title"], (
            f'<div class="section hero"><div class="w-container"><div class="eyebrow">Season {r["season"]}</div><h1 class="heading">{r["title"]}</h1><div class="audio-embed w-embed"><audio controls src="/audio/{300 - i}.mp3"></audio></div></div></div><div class="section"><div class="w-container"><div class="meta-row">'
            f'<div class="meta-block"><div class="meta-label">Published</div><div class="meta-value">{r["published"]}</div></div><div class="meta-block"><div class="meta-label">Length</div><div class="meta-value">{r["length"]}</div></div>{guest}</div>'
            f'<div class="rich-text w-richtext"><p>A slow conversation about something you walk past every day. The good part starts after {rng.randrange(3, 15)} minutes.</p></div></div></div><div class="section grey"><h3>Keep listening</h3><div role="list" class="w-dyn-items">{nexts}</div></div>'))
    chunks = parts(rows, 12)
    for n, some in enumerate(chunks, 1):
        cards = "".join(f'<div role="listitem" class="episode-item w-dyn-item"><a href="/episodes/{slugify(r["title"])}" class="episode-link w-inline-block"><h3>{r["title"]}</h3></a></div>' for r in some)
        back = f'<a href="/episodes?e1f0a2b3_page={n - 1}" class="w-pagination-previous">Newer</a>' if n > 1 else ""
        after = f'<a href="/episodes?e1f0a2b3_page={n + 1}" class="w-pagination-next"><div>Older</div></a>' if n < len(chunks) else ""
        pages[f"/episodes?e1f0a2b3_page={n}"] = frame("Episodes", f'<div class="section"><h1>All episodes</h1><div class="w-dyn-list"><div role="list" class="w-dyn-items">{cards}</div><div role="navigation" class="w-pagination-wrapper">{back}{after}</div></div></div>')
    pages["/episodes"] = pages["/episodes?e1f0a2b3_page=1"]
    pages["/about"], pages["/support"] = frame("About", "<h1>About</h1><p>Two people and a microphone.</p>"), frame("Support", "<h1>Support the show</h1><p>Thank you.</p>")
    pages["/"] = frame("Home", '<h1>Listen slowly</h1><a href="/episodes" class="w-button">All episodes</a>')
    return Store("slowsignal", host, "/episodes", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="podcast episode")


# --- a redesign -----------------------------------------------------------

def f10() -> Store:
    """The old look is `stores.woo_pages`; the new theme has no structured data, no table and another sitemap. Product addresses stay."""
    host, old, pages = "brackenhythe.example", woo_items("hythe", 44), {}
    new, base = moved_prices(old), f"http://{host}"
    links = {"/shop/": "Shop all", "/our-mill/": "Our mill", "/delivery/": "Delivery", "/stockists/": "Stockists"}
    gbp = lambda v: "£" + money(v, ",", ".")  # noqa: E731

    def frame(title: str, body: str, head: str = "") -> str:
        return doc(f"{title} – Brackenhythe", f'<header class="site-head"><a class="site-head__logo" href="/">Brackenhythe</a><ul>{anchors(links)}</ul></header><main>{body}</main><footer class="site-foot"><ul>{anchors(links)}</ul><p>Free UK delivery over £75.00</p></footer>'
                   '<div class="consent"><p>We use cookies to remember your basket.</p><button>Fine</button></div>', head, "en-GB")

    def tile(p: dict) -> str:
        return f'<div class="tile"><a href="{base}/product/{p["slug"]}/"><img src="{base}/wp-content/uploads/{p["slug"]}-1-300x300.jpg" alt=""><span class="tile__name">{p["title"]}</span></a><span class="tile__price">{gbp(p["price"])}</span></div>'

    for i, p in enumerate(new):
        cost = f'<span class="buy__was">Was {gbp(p["price_original"])}</span><strong class="buy__now">Now {gbp(p["price"])}</strong>' if p["price_original"] else f'<strong class="buy__now">{gbp(p["price"])}</strong>'
        swatches = "".join(f'<li class="swatch swatch--{c.lower()}"><span>{c}</span></li>' for c in p["colors"])
        sizes = "".join(f'<option value="{s.lower()}">{s}</option>' for s in p["sizes"])
        pages[f"/product/{p['slug']}/"] = frame(p["title"], (
            f'<p class="trail"><a href="/">Home</a> <i>→</i> <a href="/shop/">{p["category"]}</a> <i>→</i> {p["title"]}</p><figure class="gallery"><img src="{base}/wp-content/uploads/{p["image"]}" alt="{p["title"]}"></figure>'
            f'<section class="buy"><h1>{p["title"]}</h1><p class="buy__cost">{cost}</p><h2 class="buy__label">Colour</h2><ul class="swatches">{swatches}</ul><label class="buy__label">Size <select name="attribute_pa_size"><option value="">Choose a size</option>{sizes}</select></label>'
            + ('<button class="buy__go">Add to basket</button><p class="buy__stock">In stock, posted within two days</p>' if p["available"] else '<p class="buy__stock buy__stock--none">Sold out</p>') +
            f'</section><section class="notes"><h2>The details</h2><p><b>Material</b><br>{p["raw"]}</p><p><b>Cushion pad</b><br>100% feather</p><p><b>Model</b><br>{p["style_ref"]}</p><p>Made in small batches.</p></section>'
            f'<section class="pairs"><h2>Goes well with</h2>{tile(new[(i + 4) % 44])}{tile(new[(i + 15) % 44])}</section>'), f'<link rel="canonical" href="{base}/product/{p["slug"]}/">')
    chunks = parts(new, 16)
    for n, some in enumerate(chunks, 1):
        after = f'<a class="more" href="/shop/page/{n + 1}/">More from the mill</a>' if n < len(chunks) else ""
        pages[f"/shop/page/{n}/"] = frame("Shop all", f'<h1>Shop all</h1><p>44 pieces</p><div class="tiles">{"".join(map(tile, some))}</div>{after}')
    pages["/shop/"] = pages["/shop/page/1/"]
    for url, text in list(links.items())[1:]:
        pages[url] = frame(text, f"<h1>{text}</h1><p>Woven beside the river since 1911.</p>")
    pages["/"] = frame("Home", f'<section class="splash"><h1>A new look, the same looms</h1><a href="/shop/">Shop all</a></section>{"".join(map(tile, new[8:11]))}')
    pages["/sitemap_index.xml"] = index([f"{base}/page-sitemap.xml", f"{base}/product-sitemap.xml"])
    pages["/page-sitemap.xml"] = sitemap([base + u for u in ["/", *links]])
    pages["/product-sitemap.xml"] = sitemap([f"{base}/product/{p['slug']}/" for p in new])
    return Store("brackenhythe", host, "/", "holdout", new, pages, robots=f"User-agent: *\nDisallow: /basket/\nSitemap: {base}/sitemap_index.xml\n", kind="repair", old_parser=WOO_PARSER, old_truth=old,
                 correction={"slug": old[4]["slug"], "field": "composition", "value": old[4]["raw"], "why": "the cushion pad was read as the fabric"},
                 notes="Reads the product table; the cushion pad row is not the fabric.")


BUILDERS = [f1, f2, f3, f4, f5, f6, f7, f8, f9, f10]
