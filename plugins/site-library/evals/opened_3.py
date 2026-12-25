"""Made-up websites written by someone who had not seen the scraper: the fourth held-out set, opened on 2026-12-25
and used for tuning since. Same format as `stores.py`.
"""

from __future__ import annotations

import json
import random
from collections.abc import Callable

from stores import WOO_PARSER, E, Store, index, money, moved_prices, sitemap, woo_items

NB = "\u00a0"


def frame(pages: dict, lang: str, brand: str, nav: dict[str, str], cookie: str, foot: str) -> Callable[..., str]:
    """The header, cookie notice and footer that all pages of a site share."""
    def doc(title: str, body: str, head: str = "") -> str:
        links = "".join(f'<li><a href="{h}">{E(t)}</a></li>' for h, t in nav.items())
        return (f'<!DOCTYPE html>\n<html lang="{lang}">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
                f'<title>{E(title)} | {E(brand)}</title>\n<link rel="stylesheet" href="/static/main.css">\n{head}\n</head>\n<body>\n'
                f'<div id="cookie-notice" role="dialog"><p>{E(cookie)}</p><button type="button">OK</button></div>\n'
                f'<header id="top"><a href="/" class="brand">{E(brand)}</a><nav><ul>{links}</ul></nav></header>\n{body}\n'
                f'<footer><p>{foot}</p></footer>\n<script src="/static/main.js" defer></script>\n</body>\n</html>')
    for href, text in nav.items():
        pages[href] = doc(text, f"<main><h1>{E(text)}</h1></main>")
    return doc


def goods(seed: str, n: int, kinds: dict, names: dict[str, str], palette: list[str], blends: list, currency: str, prices: tuple[int, int, int],
          tail: float, ref: str) -> list[dict]:
    """`kinds`: category -> (noun, noun in the address, sizes). `names`: name -> name in the address. `prices`: low, high, step."""
    rng, out = random.Random(seed), []
    pairs = {k: rng.sample(list(names), len(names)) for k in kinds}
    for i in range(n):
        category = list(kinds)[i % len(kinds)]
        noun, latin, sizes = kinds[category]
        name = pairs[category].pop()
        full = rng.randrange(*prices)
        sale = rng.random() < 0.28
        colors = rng.sample(palette, rng.randint(1, min(4, len(palette))))
        first = rng.randrange(0, max(1, len(sizes) - 1))
        sizes = sizes[first:first + rng.randint(2, 5)]
        live = rng.random() > 0.13
        stock = {(c, s): live and rng.random() > 0.3 for c in colors for s in sizes or [""]}
        if live:
            stock[rng.choice(list(stock))] = True
        raw, fibres = rng.choice(blends) if blends else ("", None)
        slug = f"{latin}-{names[name]}"
        step = prices[2]
        out.append({"slug": slug, "title": f"{noun} {name}", "category": category, "currency": currency,
                    "price": round((full * 3 // 4) // step * step + tail, 2) if sale else round(full + tail, 2), "price_original": round(full + tail, 2) if sale else None,
                    "colors": colors, "sizes": sizes, "available": live, "raw": raw, "fibres": fibres, "style_ref": ref.format(2045 + 13 * i),
                    "image": f"{slug}-01.jpg", "stock": stock})
    return out


def chunks(items: list, per: int) -> list[list]:
    return [items[i:i + per] for i in range(0, len(items), per)]


# --- stores ---------------------------------------------------------------

def polish_linen() -> Store:
    host, pages = "lnianapolana.example", {}
    names = {x: x.lower().replace("ł", "l").replace("ż", "z").replace("ó", "o") for x in ["Malwa", "Kalina", "Jagoda", "Róża", "Oliwia", "Zosia", "Hela", "Iga", "Pola", "Łucja", "Wanda", "Nina", "Basia", "Lena"]}
    letters = ["XS", "S", "M", "L", "XL"]
    items = goods("polana", 48, {"Sukienki": ("Sukienka", "sukienka", letters), "Koszule": ("Koszula", "koszula", letters), "Spodnie": ("Spodnie", "spodnie", ["36", "38", "40", "42", "44"]),
                                 "Płaszcze": ("Płaszcz", "plaszcz", letters)}, names, ["Biały", "Granatowy", "Oliwkowy", "Piaskowy", "Czarny"],
                  [("100% len", {"len": 100}), ("70% len, 30% bawełna", {"len": 70, "bawełna": 30}), ("55% len, 40% wiskoza, 5% elastan", {"len": 55, "wiskoza": 40, "elastan": 5}),
                   ("materiał zewnętrzny: 80% wełna, 20% poliamid; podszewka: 100% wiskoza", {"wełna": 80, "poliamid": 20})], "PLN", (159, 1690, 10), 0.99, "LP/{}")
    paths = {"Sukienki": "/k/sukienki", "Koszule": "/k/koszule", "Spodnie": "/k/spodnie", "Płaszcze": "/k/plaszcze"}
    doc = frame(pages, "pl", "Lniana Polana", {v: k for k, v in paths.items()} | {"/dostawa": "Dostawa i zwroty", "/o-nas": "O nas"},
                "Używamy plików cookies, aby sklep działał poprawnie.", "Lniana Polana, ul. Polna 8, Łódź. Darmowa dostawa od 300 zł.")
    zl = lambda v: money(v, NB) + NB + "zł"

    def tile(p: dict) -> str:
        old = f'<del>{zl(p["price_original"])}</del>' if p["price_original"] else ""
        return (f'<div class="prod-box"><a class="prod-box__img" href="/p/{p["slug"]}.html"><img loading="lazy" src="/media/mini/{p["image"]}" alt=""></a>'
                f'<a class="prod-box__name" href="/p/{p["slug"]}.html">{p["title"]}</a><div class="prod-box__price">{old} {zl(p["price"])}</div></div>')
    for i, p in enumerate(items):
        if i % 12 == 7:                 # the shop forgot the fabric
            p["raw"], p["fibres"] = "", None
        cost = f'<strong id="cena">{zl(p["price"])}</strong>'
        if p["price_original"]:
            cost += (f'<p class="regular">Cena regularna: <span>{zl(p["price_original"])}</span></p>'
                     f'<p class="omnibus">Najniższa cena z 30 dni przed obniżką: {zl(round(p["price"] + 15, 2))}</p>')
        swatches = "".join(f'<li><button type="button" class="swatch" title="{c}" style="background:#{i:02x}a{len(c)}c9"></button></li>' for c in p["colors"])
        sizes = "".join(f'<label class="size{"" if any(p["stock"][c, s] for c in p["colors"]) else " size--off"}"><input type="radio" name="rozmiar" value="{70 + k}">{s}</label>' for k, s in enumerate(p["sizes"]))
        buy = '<button class="btn-cart" type="submit">Dodaj do koszyka</button>' if p["available"] else '<p class="soldout">Produkt chwilowo niedostępny</p><button class="btn-notify" type="button">Powiadom o dostępności</button>'
        fabric = f"<p>Skład: {p['raw']}</p>" if p["raw"] else ""
        others = "".join(tile(items[(i + k) % 48]) for k in (4, 9, 14))
        pages[f"/p/{p['slug']}.html"] = doc(p["title"], (
            f'<div class="path"><a href="/">Strona główna</a> / <a href="{paths[p["category"]]}">{p["category"]}</a> / {p["title"]}</div>'
            f'<div class="card" id="produkt"><div class="card__photos"><a href="/media/duze/{p["image"]}"><img src="/media/duze/{p["image"]}" alt="{p["title"]}"></a>'
            f'<img src="/media/duze/{p["image"].replace("-01", "-02")}" alt=""></div><div class="card__info"><h1>{p["title"]}</h1><div class="symbol">Symbol: {p["style_ref"]}</div>{cost}'
            f'<form action="/koszyk" method="post"><p>Kolor:</p><ul class="colors">{swatches}</ul><p>Rozmiar:</p><div class="sizes">{sizes}</div>{buy}</form></div></div>'
            f'<div class="desc"><h2>Opis</h2><p>Szyjemy w małych seriach w Łodzi. Modelka ma 174 cm wzrostu.</p><h2>Skład i pielęgnacja</h2>{fabric}<p>Prać w 30°C, prasować wilgotne.</p></div>'
            f'<section class="box-other"><h3>Zobacz także</h3>{others}</section>'))
    for name, path in paths.items():
        parts = chunks([p for p in items if p["category"] == name], 5)
        for n, part in enumerate(parts, 1):
            here = lambda k, path=path: path if k == 1 else f"{path}/{k}"
            pager = "".join(f'<li class="on">{k}</li>' if k == n else f'<li><a href="{here(k)}">{k}</a></li>' for k in range(1, len(parts) + 1))
            pages[here(n)] = doc(name, f'<h1>{name}</h1><div class="prod-list">{"".join(map(tile, part))}</div><ul class="paginator">{pager}</ul>')
    pages["/"] = doc("Ubrania z lnu", f'<div class="slider"><h2>Nowa kolekcja: -10% na pierwsze zakupy</h2></div><h3>Bestsellery</h3>{"".join(map(tile, items[2:6]))}')
    return Store("polish-linen", host, "/", "dev", items, pages, robots="User-agent: *\nDisallow: /koszyk\nDisallow: /szukaj\n")


def swedish_lamps() -> Store:
    host, pages = "norrljuset.example", {}
    names = {x: x.lower().translate(str.maketrans("åäö", "aao")) for x in ["Vinga", "Måne", "Fyr", "Skär", "Tindra", "Glöd", "Norrsken", "Holme", "Dimma", "Ask", "Björk", "Lykta", "Sken", "Vik", "Rönn", "Stjärna", "Älv", "Ljung"]}
    items = goods("ljus", 51, {"Taklampor": ("Taklampa", "taklampa", ["Ø 30 cm", "Ø 45 cm", "Ø 60 cm"]), "Golvlampor": ("Golvlampa", "golvlampa", []),
                               "Bordslampor": ("Bordslampa", "bordslampa", ["Liten", "Mellan", "Stor"])}, names, ["Svart", "Vit", "Mässing", "Krom", "Rökgrå"], [], "SEK", (495, 14995, 100), 0, "NL{}")
    base = f"http://{host}"
    doc = frame(pages, "sv", "Norrljuset", {"/belysning": "Belysning", "/kundservice": "Kundservice", "/butiker": "Våra butiker"},
                "Vi använder kakor för att förbättra din upplevelse.", "Norrljuset AB · Fri frakt över 799 kr · 30 dagars öppet köp")
    kr = lambda v: f"{v:,.0f}".replace(",", NB) + " kr"
    for i, p in enumerate(items):
        url = f"{base}/belysning/{p['category'].lower()}/{p['slug']}"
        p["path"] = url.removeprefix(base)
        variants = [{"@type": "Product", "sku": f"{p['style_ref']}{k:02d}", "name": " ".join([p["title"], c, s]).strip(), "color": c, **({"size": s} if s else {}),
                     "offers": {"@type": "Offer", "url": f"{url}?variant={k}", "priceCurrency": "SEK", "price": p["price"], "itemCondition": "https://schema.org/NewCondition",
                                "availability": "https://schema.org/" + ("InStock" if ok else "OutOfStock")}} for k, ((c, s), ok) in enumerate(p["stock"].items())]
        group = {"@context": "https://schema.org/", "@type": "ProductGroup", "name": p["title"], "productGroupID": p["style_ref"], "url": url, "brand": {"@type": "Brand", "name": "Norrljuset"},
                 "image": [f"{base}/bilder/1200/{p['image']}", f"{base}/bilder/1200/miljo-{i}.jpg"], "variesBy": ["https://schema.org/color", "https://schema.org/size"], "hasVariant": variants}
        price = f'<span class="text-red-700 text-2xl">{kr(p["price"])}</span> <span class="text-sm">Ord. pris <s>{kr(p["price_original"])}</s></span>' if p["price_original"] else f'<span class="text-2xl">{kr(p["price"])}</span>'
        pick = lambda label, vals: f'<fieldset class="mt-4"><legend class="text-sm">{label}</legend>' + "".join(f'<label class="rounded border px-3"><input class="sr-only" type="radio" name="{label}">{v}</label>' for v in vals) + "</fieldset>" if vals else ""
        near = "".join(f'<a class="block w-40" href="{q["path"]}"><p>{q["title"]}</p><p>{kr(q["price"])}</p></a>' for q in items[max(0, i - 3):i])
        pages[p["path"]] = doc(p["title"], (
            f'<nav aria-label="Brödsmulor" class="text-xs"><a href="/">Hem</a><span>/</span><a href="/belysning">Belysning</a><span>/</span><span>{p["category"]}</span><span>/</span><span aria-current="page">{p["title"]}</span></nav>'
            f'<main class="grid grid-cols-2"><div><img src="/bilder/1200/{p["image"]}" srcset="/bilder/600/{p["image"]} 600w, /bilder/1200/{p["image"]} 1200w" alt="{p["title"]}"></div>'
            f'<div><h1 class="text-3xl">{p["title"]}</h1><p>{price}</p>{pick("Färg", p["colors"])}{pick("Storlek", p["sizes"])}'
            f'<p class="mt-2">{"I lager, skickas inom 1-3 dagar" if p["available"] else "Tillfälligt slut i lager"}</p>'
            f'<ul class="list-disc"><li>Artikelnummer {p["style_ref"]}</li><li>Sockel E27, max 40 W</li><li>Lackerad metall och glas</li><li>Sladdlängd 180 cm</li></ul></div></main>'
            f'<aside><h2>Matcha med</h2>{near}<p>LED-lampa E27, 79 kr</p></aside>'), f'<link rel="canonical" href="{url}"><script type="application/ld+json">{json.dumps(group, ensure_ascii=False)}</script>')
    parts = chunks(items, 16)
    for n, part in enumerate(parts, 1):
        cells = "".join(f'<li class="group relative"><img src="/bilder/600/{p["image"]}" alt=""><h3><a href="{p["path"]}"><span class="absolute inset-0"></span>{p["title"]}</a></h3><p>{kr(p["price"])}</p></li>' for p in part)
        more = f'<a class="btn" href="/belysning?sida={n + 1}">Visa fler</a>' if n < len(parts) else ""
        pages[f"/belysning?sida={n}"] = doc("Belysning", f'<main><h1>Belysning</h1><p>Visar {(n - 1) * 16 + len(part)} av {len(items)} produkter</p><ul class="grid grid-cols-4">{cells}</ul>{more}</main>')
    pages["/belysning"] = pages["/belysning?sida=1"]
    pages["/"] = doc("Lampor för långa vintrar", '<main><section><h2>Vinterrea: upp till 25%</h2><a href="/belysning">Till belysningen</a></section></main>')
    return Store("swedish-lamps", host, "/belysning", "dev", items, pages)


def japanese_aprons() -> Store:
    host, pages = "asagiri-nuno.example", {}
    names = {"朝霧": "asagiri", "山吹": "yamabuki", "千鳥": "chidori", "青海": "seigai", "若草": "wakakusa", "小雪": "koyuki", "夕凪": "yunagi", "桔梗": "kikyo", "初音": "hatsune", "木漏れ日": "komorebi",
             "麻の葉": "asanoha", "月白": "geppaku", "紅葉": "momiji", "露草": "tsuyukusa", "霞": "kasumi"}
    items = goods("nuno", 43, {"エプロン": ("エプロン", "apron", ["S", "M", "L", "LL"]), "割烹着": ("割烹着", "kappogi", ["S", "M", "L", "LL"]), "のれん": ("のれん", "noren", ["85×90cm", "85×120cm", "85×150cm"])},
                  names, ["藍", "生成り", "墨", "からし", "若葉"], [("綿100%", {"綿": 100}), ("麻100%", {"麻": 100}), ("綿60%・麻40%", {"綿": 60, "麻": 40}),
                                                                  ("本体：麻55%・綿45%／裏地：ポリエステル100%", {"麻": 55, "綿": 45})], "JPY", (2200, 19800, 110), 0, "AN-{}")
    doc = frame(pages, "ja", "朝霧布店", {"/guide": "ご利用ガイド", "/blog": "店主の日記", "/list": "商品一覧"}, "当サイトではCookieを使用しています。", "朝霧布店　11,000円以上のお買い上げで送料無料")
    yen = lambda v: f"{v:,.0f}円"
    for i, p in enumerate(items):
        if i % 14 == 5:                 # no model number on the page
            p["style_ref"] = None
        cost = (f'<dt>通常価格</dt><dd class="teika">{yen(p["price_original"])}（税込）</dd><dt>セール価格</dt><dd class="kakaku sale">{yen(p["price"])}（税込）</dd>' if p["price_original"]
                else f'<dt>販売価格</dt><dd class="kakaku">{yen(p["price"])}（税込）</dd>')
        grid = "<tr><th></th>" + "".join(f"<th>{c}</th>" for c in p["colors"]) + "</tr>" + "".join(
            f"<tr><th>{s}</th>" + "".join(f"<td>{'○' if p['stock'][c, s] else '×'}</td>" for c in p["colors"]) + "</tr>" for s in p["sizes"])
        spec = [("品番", p["style_ref"]), ("素材", p["raw"]), ("生産国", "日本"), ("お手入れ", "手洗い可")]
        seen = "".join(f'<li><a href="/item/{q["slug"]}"><img src="/upload/s/{q["image"]}" alt="">{q["title"]}<br>{yen(q["price"])}</a></li>' for q in (items[(i + 7) % 43], items[(i + 20) % 43]))
        pages[f"/item/{p['slug']}"] = doc(p["title"], (
            f'<p id="pankuzu"><a href="/">ホーム</a> ＞ <a href="/list">商品一覧</a> ＞ {p["category"]} ＞ {p["title"]}</p>'
            f'<table class="layout" width="960"><tr><td valign="top" width="480"><img id="mainImg" src="/upload/l/{p["image"]}" width="460" alt="{p["title"]}"></td>'
            f'<td valign="top"><h2 class="itemName">{p["title"]}</h2><dl>{cost}</dl>'
            f'<p>{"カートに入れる" if p["available"] else "<font color=red>SOLD OUT　申し訳ございません、完売しました。</font>"}</p>'
            f'<h3>在庫状況</h3><table border="1" class="zaiko">{grid}</table><p><small>○：在庫あり　×：在庫なし</small></p></td></tr></table>'
            f'<table class="spec" border="0">{"".join(f"<tr><td class=k>{k}</td><td>{v}</td></tr>" for k, v in spec if v)}</table>'
            f'<div id="osusume"><h3>この商品を見た人はこちらも見ています</h3><ul>{seen}</ul></div>'))
    parts = chunks(items, 10)
    for n, part in enumerate(parts, 1):
        cells = "".join(f'<td align="center"><a href="/item/{p["slug"]}"><img src="/upload/s/{p["image"]}" alt="{p["title"]}"></a><br><a href="/item/{p["slug"]}">{p["title"]}</a><br>{yen(p["price"])}</td>' + ("</tr><tr>" if k % 5 == 4 else "") for k, p in enumerate(part))
        move = (f'<a href="/list?p={n - 1}">≪前へ</a> ' if n > 1 else "") + f"{n}/{len(parts)}ページ" + (f' <a href="/list?p={n + 1}">次へ≫</a>' if n < len(parts) else "")
        pages[f"/list?p={n}"] = doc("商品一覧", f'<h2>商品一覧（全{len(items)}点）</h2><table class="goods"><tr>{cells}</tr></table><p class="pg">{move}</p>')
    pages["/list"] = pages["/list?p=1"]
    pages["/"] = doc("手仕事の布もの", '<h2>年末セール開催中</h2><p><a href="/list">商品一覧はこちら</a></p>')
    return Store("japanese-aprons", host, "/", "dev", items, pages)


def brazilian_trail() -> Store:
    host, pages = "trilhaserrana.example", {}
    names = {x: x.lower().translate(str.maketrans("ãáéíóçâ", "aaeioca")) for x in ["Itatiaia", "Bocaina", "Mantiqueira", "Araçá", "Jacutinga", "Paraná", "Caparaó", "Ibitipoca", "Cipó", "Canastra", "Aparados", "Pirineus", "Tamanduá", "Lençóis", "Roraima", "Guará"]}
    items = goods("trilha", 57, {"Mochilas": ("Mochila", "mochila", ["20 L", "35 L", "50 L", "65 L"]), "Barracas": ("Barraca", "barraca", ["2 pessoas", "3 pessoas", "4 pessoas", "6 pessoas"]),
                                 "Garrafas": ("Garrafa", "garrafa", ["500 ml", "750 ml", "1 L"]), "Lanternas": ("Lanterna", "lanterna", [])},
                  names, ["Verde-musgo", "Laranja", "Cinza", "Azul-petróleo", "Preto"], [], "BRL", (89, 2490, 10), 0.9, "TS{}")
    base, routes = f"http://{host}", {"Mochilas": "/mochilas", "Barracas": "/barracas", "Garrafas": "/garrafas", "Lanternas": "/lanternas"}
    doc = frame(pages, "pt-BR", "Trilha Serrana", {v: k for k, v in routes.items()} | {"/trocas": "Trocas e devoluções"}, "Este site usa cookies. Ao continuar, você concorda com nossa política.",
                "Trilha Serrana Comércio Ltda. Frete grátis acima de R$ 299,00 para Sul e Sudeste")
    rs = lambda v: "R$" + NB + money(v)

    def shelf(p: dict) -> str:
        return f'<article class="shelf-item"><a href="/produto/{p["slug"]}"><h3>{p["title"]}</h3><span>{rs(p["price"])}</span></a></article>'
    for i, p in enumerate(items):
        state = {"ROOT": {"route": {"id": "store.product", "params": {"slug": p["slug"]}}}, "Session": {"currency": {"code": "BRL", "symbol": "R$"}, "locale": "pt-BR", "minFreeShipping": 299}}
        for q in (items[(i + 5) % 57], p, items[(i + 13) % 57]):   # the recommended ones share the cache
            key = f"Product:{q['slug']}"
            refs = []
            for k, ((c, s), ok) in enumerate(q["stock"].items()):
                state[f"{key}.items.{k}"] = {"itemId": f"{8000 + k}", "variations": [{"name": "Cor", "values": [c]}] + ([{"name": "Tamanho", "values": [s]}] if s else []),
                                             "offer": {"Price": q["price"], "ListPrice": q["price_original"] or q["price"], "AvailableQuantity": 3 + k if ok else 0}}
                refs.append({"type": "id", "id": f"{key}.items.{k}"})
            state[key] = {"productName": q["title"], "linkText": q["slug"], "productReference": q["style_ref"], "categories": [f"/Camping e Trilha/{q['category']}/", "/Camping e Trilha/"],
                          "images": [f"{base}/arquivos/ids/{155000 + len(refs)}/{q['image']}?v=6379"], "items": refs, "__typename": "Product"}
        cost = (f'<p class="de">De: {rs(p["price_original"])}</p>' if p["price_original"] else "") + f'<p class="por">Por: <strong>{rs(p["price"])}</strong></p><p class="parcelas">ou 10x de {rs(round(p["price"] / 10, 2))} sem juros</p>'
        opts = "".join(f'<div class="sku-{n}"><span>{label}</span>{"".join(f"<button>{v}</button>" for v in vals)}</div>' for n, label, vals in (("cor", "Cor", p["colors"]), ("tam", "Tamanho", p["sizes"])) if vals)
        pages[f"/produto/{p['slug']}"] = doc(p["title"], (
            f'<div class="render-container"><ul class="breadcrumb"><li><a href="/">Início</a></li><li>Camping e Trilha</li><li><a href="{routes[p["category"]]}">{p["category"]}</a></li></ul>'
            f'<img class="main-image" src="{base}/arquivos/ids/155900/{p["image"]}?v=6379" alt="{p["title"]}"><h1><span>{p["title"]}</span></h1><p class="ref">Ref.: {p["style_ref"]}</p>{cost}{opts}'
            f'{"<button class=buy>Comprar</button>" if p["available"] else "<p class=unavailable>Produto indisponível. Avise-me quando chegar.</p>"}'
            f'<h2>Especificações</h2><p>Garantia de 12 meses contra defeitos de fabricação.</p><h2>Quem viu, comprou</h2>{shelf(items[(i + 5) % 57])}{shelf(items[(i + 13) % 57])}</div>'
            f'<script>window.__STATE__ = {json.dumps(state)};window.__RUNTIME__ = {{"account":"trilhaserrana","production":true}};</script>'))
    for name, path in routes.items():        # the page shows the first ten; a script loads the others
        some = [p for p in items if p["category"] == name]
        pages[path] = doc(name, f'<h1>{name}</h1><p>{len(some)} produtos</p><div class="gallery">{"".join(map(shelf, some[:10]))}</div><button type="button" class="load-more">Mostrar mais</button>')
    pages["/"] = doc("Equipamentos para trilha", '<div class="hero"><h2>Liquidação de verão</h2><a href="/mochilas">Ver mochilas</a></div>')
    pages["/sitemap.xml"] = index([f"{base}/sitemap/category-0.xml", f"{base}/sitemap/product-0.xml", f"{base}/sitemap/product-1.xml"])
    pages["/sitemap/category-0.xml"] = sitemap([base + r for r in routes.values()])
    for n, part in enumerate(chunks(items, 30)):
        pages[f"/sitemap/product-{n}.xml"] = sitemap([f"{base}/produto/{p['slug']}" for p in part])
    return Store("brazilian-trail", host, "/", "dev", items, pages, robots=f"User-agent: *\nDisallow: /checkout/\nDisallow: /account\nSitemap: {base}/sitemap.xml\n")


# --- sites that sell nothing ----------------------------------------------

def lighthouses() -> Store:
    """The list holds everything; the coast is the heading above each group."""
    rng, host, rows, pages = random.Random("lights"), "keepers-log.example", [], {}
    coasts = ["North coast", "Northern isles", "East coast", "South coast", "West coast", "Western isles"]
    spots = [f"{a} {b}" for a in ["Carrow", "Dunmore", "Skerry", "Tarbet", "Gull", "Inver", "Rossan", "Kelpie", "Marram"] for b in ("Head", "Point", "Rock", "Ness", "Sound", "Bar")]
    rng.shuffle(spots)
    for i in range(48):
        rows.append({"name": spots[i], "coast": coasts[i // 8], "height": f"{rng.randrange(9, 52)} m", "first_lit": str(rng.randrange(1786, 1938)) if i % 11 != 3 else "",
                     "light": f"{rng.choice(['Fl', 'Fl(2)', 'Fl(3)', 'Iso', 'Oc'])} {rng.choice(['W', 'WR', 'WRG'])} {rng.choice([5, 10, 15, 20, 30])}s", "range": f"{rng.randrange(8, 27)} nautical miles"})
    doc = frame(pages, "en-GB", "The Keepers' Log", {"/lights/": "Lights", "/society/": "The society", "/cottages/": "Stay in a cottage"}, "This site sets one cookie to remember your text size.",
                "Compiled by volunteers. Not to be used for navigation.")
    address = ["/lights/", "/lights/east-and-south/", "/lights/west/"]
    for n, path in enumerate(address):
        body = ""
        for c in coasts[n * 2:n * 2 + 2]:
            body += f"<h2>{c}</h2>\n"
            for r in rows:
                if r["coast"] == c:
                    lit = f"First lit in <b>{r['first_lit']}</b>. " if r["first_lit"] else ""
                    body += f'<h3>{r["name"]}</h3>\n<p>{lit}Tower height: {r["height"]}. Light: {r["light"]}. Range: {r["range"]}.</p>\n'
        turn = " | ".join(f'<a href="{a}">{t}</a>' for a, t in zip(address, ["North", "East and south", "West"], strict=True) if a != path)
        pages[path] = doc("Lights", f'<div id="content"><h1>The lights, coast by coast</h1><p>We list 48 lights. Other pages: {turn}</p>\n{body}</div>'
                          '<div id="sidebar"><h4>Keeper of the month</h4><p>Ada Finlay kept the lamp for 31 years.</p><h4>Cottage to rent</h4><p>Sleeps 4, from £95 a night.</p></div>')
    pages["/"] = doc("Welcome", '<p>Start with <a href="/lights/">the lights</a>.</p>')
    return Store("lighthouses", host, "/lights/", "dev", rows, pages, kind="records", columns=list(rows[0]), what="lighthouse")


def walking_routes() -> Store:
    rng, host, rows, pages = random.Random("routes"), "wandelstreek.example", [], {}
    for i, a in enumerate(["Beekdal", "Heide", "Vennen", "Molen", "Ooievaars", "Kasteel", "Duin", "Terpen", "Turf", "Klooster", "Grens", "Rivier", "Vossen", "Eiken", "Zand", "Schaaps", "Winter", "Dijk", "Lente", "Wilgen", "Haviks", "Veen", "Sluis", "Kapel", "Hunebed"]):
        far = rng.randrange(38, 214)
        rows.append({"name": a + ("route" if i % 3 else "pad"), "distance": f"{far // 10},{far % 10} km", "duration": f"{far // 45 + 1} uur" + (f" {rng.choice([15, 30, 45])} min" if i % 4 else ""),
                     "difficulty": rng.choice(["Makkelijk", "Gemiddeld", "Zwaar"]) if i % 9 != 4 else "", "start": f"{rng.choice(['Station', 'Parkeerplaats', 'Dorpsplein', 'Bezoekerscentrum'])} {rng.choice(['Eldermeer', 'Oostwoude', 'Hazelo', 'Zuidhorn-Dorp'])}"})
    doc = frame(pages, "nl", "Wandelstreek", {"/routes/": "Routes", "/nieuws/": "Nieuws", "/contact/": "Contact"}, "Wij gebruiken alleen functionele cookies.", "© Stichting Wandelstreek")
    link = lambda r: f"/routes/{r['name'].lower()}/"
    for i, r in enumerate(rows):
        facts = "".join(f'<div class="wp-block-column"><p class="has-small-font-size">{k}</p><p><strong>{v}</strong></p></div>' for k, v in
                        (("Afstand", r["distance"]), ("Wandeltijd", r["duration"]), ("Niveau", r["difficulty"])) if v)
        near = "".join(f'<li><a href="{link(q)}">{q["name"]}</a> ({q["distance"]})</li>' for q in (rows[(i + 3) % 25], rows[(i + 8) % 25]))
        graph = {"@context": "https://schema.org", "@graph": [{"@type": "WebPage", "@id": f"http://{host}{link(r)}", "name": f"{r['name']} - Wandelstreek", "datePublished": f"2025-0{i % 9 + 1}-11T09:00:00+00:00", "inLanguage": "nl-NL"}]}
        pages[link(r)] = doc(r["name"], (
            f'<article class="post type-route"><h1 class="entry-title">{r["name"]}</h1><p class="posted-on">Geplaatst op 11-0{i % 9 + 1}-2025</p><div class="entry-content"><div class="wp-block-columns">{facts}</div>'
            f'<p>Een afwisselende wandeling. Na {rng.randrange(2, 4)} km passeer je een theehuis.</p><h2>Praktisch</h2><ul><li><strong>Startpunt:</strong> {r["start"]}</li><li><strong>Markering:</strong> gele paaltjes</li><li>Honden aan de lijn</li></ul></div></article>'
            f'<aside class="widget"><h3>Ook in de buurt</h3><ul>{near}</ul></aside>'), f'<script type="application/ld+json" class="yoast-schema-graph">{json.dumps(graph)}</script>')
    parts = chunks(rows, 9)
    for n, part in enumerate(parts, 1):
        cards = "".join(f'<article class="post"><h2 class="entry-title"><a href="{link(r)}" rel="bookmark">{r["name"]}</a></h2><p>{r["distance"]} wandelen vanaf {r["start"]}.</p><a class="more-link" href="{link(r)}">Lees verder</a></article>' for r in part)
        older = f'<div class="nav-previous"><a href="/routes/pagina/{n + 1}/">Oudere berichten</a></div>' if n < len(parts) else ""
        pages["/routes/" if n == 1 else f"/routes/pagina/{n}/"] = doc("Routes", f'<main id="main"><header><h1>Routes</h1></header>{cards}<nav class="posts-navigation">{older}</nav></main>')
    pages["/"] = doc("Wandelen in de streek", '<main><p>Kies een van onze <a href="/routes/">routes</a>.</p></main>')
    return Store("walking-routes", host, "/routes/", "dev", rows, pages, kind="records", columns=list(rows[0]), what="walking route")


def planning_register() -> Store:
    rng, host, rows, pages = random.Random("planning"), "planning-wexcombe.example", [], {}
    works = ["Single storey rear extension", "Loft conversion with rear dormer", "Change of use from shop to café", "Replacement of timber windows", "Erection of a detached garage", "Felling of one ash tree",
             "Installation of solar panels on the roof", "Two storey side extension & porch"]
    for i in range(54):
        state = rng.choice(["Awaiting decision", "Approved", "Approved with conditions", "Refused", "Withdrawn"])
        rows.append({"reference": f"26/{1107 + i * 3:05d}/{rng.choice(['FUL', 'HOU', 'LBC'])}", "address": f"{rng.randrange(1, 140)} {rng.choice(['Mill Lane', 'Tanner Street', 'Orchard Rise', 'Quay Road'])}, Wexcombe, WX{rng.randrange(1, 9)} {rng.randrange(1, 9)}{rng.choice(['AB', 'QT', 'LN'])}",
                     "proposal": rng.choice(works), "status": state, "received": f"{rng.randrange(1, 29)} {rng.choice(['August', 'September', 'October'])} 2026",
                     "decided": f"{rng.randrange(1, 29)} {rng.choice(['November', 'December'])} 2026" if state[0] in "AR" and state != "Awaiting decision" else ""})
    doc = frame(pages, "en", "Wexcombe District Council", {"/register": "Planning register", "/bins": "Bins and recycling", "/council-tax": "Council tax"}, "We use some essential cookies to make this service work.", "Crown Yard, Wexcombe. Open Monday to Friday, 9am to 5pm")
    link = lambda i: f"/register/application?id=RX{(i * 7919 + 40013) % 99991:05d}WX"
    for i, r in enumerate(rows):
        facts = [("Reference", r["reference"]), ("Site address", r["address"]), ("Proposal", r["proposal"]), ("Status", r["status"]), ("Date received", r["received"]), ("Date decided", r["decided"]), ("Ward", "Wexcombe Quayside"), ("Case officer", "Duty planner")]
        body = "".join(f'<div class="govuk-summary-list__row"><dt class="govuk-summary-list__key">{k}</dt><dd class="govuk-summary-list__value">\n  {E(v)}\n</dd></div>' for k, v in facts if v)
        q = rows[(i + 11) % 54]
        pages[link(i)] = doc(f"Application {r['reference']}", (
            f'<a class="govuk-back-link" href="/register">Back to results</a><main class="govuk-main-wrapper"><h1 class="govuk-heading-l">Planning application</h1><dl class="govuk-summary-list">{body}</dl>'
            f'<h2 class="govuk-heading-m">Nearby applications</h2><table class="govuk-table"><thead><tr><th>Reference</th><th>Proposal</th><th>Status</th></tr></thead><tbody><tr><td><a href="{link((i + 11) % 54)}">{q["reference"]}</a></td><td>{E(q["proposal"])}</td><td>{q["status"]}</td></tr></tbody></table></main>'))
    parts = chunks(list(range(54)), 12)
    for n, part in enumerate(parts, 1):
        found = "".join(f'<li class="searchresult"><a href="{link(i)}">{E(rows[i]["proposal"])}</a><p class="address">{rows[i]["address"]}</p><p class="metaInfo">Ref. No: {rows[i]["reference"]} | Received: {rows[i]["received"]}</p></li>' for i in part)
        nums = " ".join(f"<strong>{k}</strong>" if k == n else f'<a class="page" href="/register?page={k}">{k}</a>' for k in range(1, len(parts) + 1))
        pages[f"/register?page={n}"] = doc("Planning register", f'<main><h1>Planning register</h1><p>Showing {part[0] + 1}-{part[-1] + 1} of 54</p><ul id="searchresults">{found}</ul><p class="pager">{nums}</p></main>')
    pages["/register"] = pages["/register?page=1"]
    pages["/"] = doc("Home", '<main><h1>What do you need?</h1><a href="/register">See planning applications</a></main>')
    return Store("planning-register", host, "/register", "dev", rows, pages, kind="records", columns=list(rows[0]), what="planning application")


# --- a store that changed its look ----------------------------------------

def redesign() -> Store:
    host, old, pages = "cairnandthistle.example", woo_items("cairn", 45), {}
    new, base = moved_prices(old), f"http://{host}"
    doc = frame(pages, "en-GB", "Cairn & Thistle", {"/shop/": "Shop", "/journal/": "Journal", "/delivery/": "Delivery"}, "We use cookies to keep your basket.", "Cairn &amp; Thistle, weavers since 1974. Free delivery over £75.00")
    gbp = lambda v: "£" + money(v, ",", ".")
    for i, p in enumerate(new):
        cost = f'<span class="now">Now {gbp(p["price"])}</span> <span class="then">Was {gbp(p["price_original"])}</span>' if p["price_original"] else f'<span class="now">{gbp(p["price"])}</span>'
        q = new[(i + 6) % 45]
        pages[f"/product/{p['slug']}/"] = doc(p["title"], (
            f'<div class="wp-site-blocks"><nav class="crumb-trail"><a href="/">Home</a> <a href="/shop/">Shop</a> <span>{p["category"]}</span></nav><div class="product-hero"><figure><img src="/wp-content/uploads/{p["image"]}" alt="{p["title"]}"></figure>'
            f'<div class="buy-panel"><h1>{p["title"]}</h1><div class="amount">{cost}</div><div class="choice"><h4>Choose a colour</h4>{"".join(f"<button>{c}</button>" for c in p["colors"])}</div>'
            f'<div class="choice"><h4>Choose a size</h4>{"".join(f"<button>{s}</button>" for s in p["sizes"])}</div><p class="stock-line">{"In stock, leaves us tomorrow" if p["available"] else "Out of stock"}</p></div></div>'
            f'<details open><summary>What it is made of</summary><p>{p["raw"]}</p><p>Cushion pad: 100% feather</p></details><details><summary>The small print</summary><p>Model {p["style_ref"]}</p><p>Made in small batches.</p></details>'
            f'<section class="pairs-well"><h2>Pairs well with</h2><a href="/product/{q["slug"]}/">{q["title"]}</a> <span class="now">{gbp(q["price"])}</span></section></div>'),
            f'<meta property="og:type" content="product"><meta property="og:title" content="{p["title"]}"><meta property="og:image" content="{base}/wp-content/uploads/{p["image"]}"><meta property="product:price:currency" content="GBP">')
    parts = chunks(new, 12)
    for n, part in enumerate(parts, 1):
        cards = "".join(f'<li class="wp-block-post"><a href="{base}/product/{p["slug"]}/"><img src="/wp-content/uploads/{p["image"]}" alt=""><h3>{p["title"]}</h3></a><span class="now">{gbp(p["price"])}</span></li>' for p in part)
        turn = f'<a class="wp-block-query-pagination-next" href="/shop/page/{n + 1}/">Next Page</a>' if n < len(parts) else ""
        pages[f"/shop/page/{n}/"] = doc("Shop", f'<main><h1>Shop</h1><ul class="wp-block-post-template">{cards}</ul>{turn}</main>')
    pages["/shop/"] = pages["/shop/page/1/"]
    pages["/"] = doc("Woven in the hills", '<main><h2>A new home for our weaving</h2><a href="/shop/">Shop everything</a></main>')
    pages["/sitemap_index.xml"] = index([f"{base}/product-sitemap.xml"])
    pages["/product-sitemap.xml"] = sitemap([f"{base}/product/{p['slug']}/" for p in new])
    fix = old[7]
    return Store("redesign", host, "/", "dev", new, pages, kind="repair", old_parser=WOO_PARSER, old_truth=old, robots=f"User-agent: *\nDisallow: /cart/\nSitemap: {base}/sitemap_index.xml\n",
                 correction={"slug": fix["slug"], "field": "composition", "value": fix["raw"], "why": "the cushion pad was read as the fabric"},
                 notes="Reads the product sitemap, JSON-LD and the attribute table; the cushion pad row is not the fabric.")


BUILDERS = [polish_linen, swedish_lamps, japanese_aprons, brazilian_trail, lighthouses, walking_routes, planning_register, redesign]
