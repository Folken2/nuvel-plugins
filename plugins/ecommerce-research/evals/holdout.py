"""A held-out set of ten made-up sites, written without looking at the scraper.

Same format as `stores.py`. Nothing here is a real business. Once the results on
these have been used for tuning, they stop being a holdout: move them and write new ones.
"""

from __future__ import annotations

import json
import random

from stores import WOO_PARSER, E, Store, index, money, moved_prices, sitemap, woo_items


def goods(seed: str, n: int, kinds: dict, names: dict, palette: list[str], blends: list, currency: str, low: float, high: float,
          tidy: object, ref: str, order: str = "{noun} {name}") -> list[dict]:
    """`kinds`: category -> (noun, noun in addresses, sizes). `names`: name -> name in addresses. `gone` lists the sizes that sold out."""
    rng, out, cats = random.Random(seed), [], list(kinds)
    chosen = {c: rng.sample(list(names), -(-n // len(cats))) for c in cats}
    for i in range(n):
        category = cats[i % len(cats)]
        noun, latin, sizes = kinds[category]
        name = chosen[category][i // len(cats)]
        full, sale, live = tidy(rng.uniform(low, high)), rng.random() < 0.3, rng.random() > 0.12
        raw, fibres = ("", None) if i % 17 == 11 else rng.choice(blends)
        slug = order.format(noun=latin, name=names[name]).replace(" ", "-").lower()
        gone = list(sizes) if not live else [s for s in sizes[1:] if rng.random() < 0.2]
        out.append({"slug": slug, "title": order.format(noun=noun, name=name), "category": category, "currency": currency,
                    "price": tidy(full * 0.72) if sale else full, "price_original": full if sale else None,
                    "colors": sorted(rng.sample(palette, rng.randint(1, 3))), "sizes": list(sizes), "available": live, "raw": raw, "fibres": fibres,
                    "style_ref": None if i % 19 == 7 else ref.format(2140 + 23 * i), "image": f"{slug}.jpg", "gone": gone})
    return out


def frame(lang: str, title: str, top: str, main: str, bottom: str, head: str = "") -> str:
    return (f'<!DOCTYPE html>\n<html lang="{lang}">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{E(title)}</title>\n{head}\n</head>\n<body>\n{top}\n{main}\n{bottom}\n</body>\n</html>\n")


def near(items: list, i: int, *steps: int) -> list:
    return [items[(i + s) % len(items)] for s in steps]


# --- stores ---------------------------------------------------------------

def fjordmaske() -> Store:
    host = "fjordmaske.example"
    names = {n: n.lower().replace("ø", "o").replace("å", "a").replace("æ", "ae") for n in
             "Skarv Lomvi Teist Havørn Rype Tjeld Måke Lunde Orre Spove Vipe Ærfugl Storm Bris".split()}
    items = goods(host, 48, {"Gensere": ("Genser", "genser", ["XS", "S", "M", "L", "XL"]), "Luer": ("Lue", "lue", ["One size"]),
                             "Votter": ("Votter", "votter", ["S", "M", "L"]), "Jakker": ("Jakke", "jakke", ["S", "M", "L", "XL"])},
                  names, ["Grå", "Marineblå", "Naturhvit", "Rust", "Skogsgrønn"],
                  [("100 % ull", {"ull": 100}), ("70 % ull, 30 % alpakka", {"ull": 70, "alpakka": 30}),
                   ("Hovedstoff: 85 % ull, 15 % polyamid. Fôr: 100 % bomull", {"ull": 85, "polyamid": 15})],
                  "NOK", 300, 2600, lambda v: float(round(v / 50) * 50 - 1), "FM-{}")
    kr = lambda v: f"kr {money(v, chr(160)).split(',')[0]},–"  # noqa: E731
    top = ('<div class="bg-slate-900 text-white text-sm py-2 text-center">Fri frakt over kr 1\u00a0000,– · 60 dagers åpent kjøp</div>'
           '<header class="flex justify-between px-6 py-4"><a href="/" class="font-serif text-xl">Fjordmaske</a><nav class="flex gap-6"><a href="/alle-varer">Alle varer</a>'
           '<a href="/om-oss">Om oss</a><a href="/handlekurv">Handlekurv (0)</a></nav></header>')
    bottom = ('<footer class="bg-slate-100 p-8 text-sm"><p>Fjordmaske AS · Alle priser i NOK inkl. mva.</p><a href="/om-oss">Om oss</a> <a href="/frakt">Frakt og retur</a></footer>'
              '<div class="fixed bottom-0 p-4">Vi bruker informasjonskapsler. <button>Godta alle</button></div>')
    pages = {}

    def put(path: str, title: str, main: str) -> None:
        pages[path] = frame("nb", title, top, main, bottom)

    def tile(p: dict) -> str:
        was = f'<span class="line-through text-slate-400">{kr(p["price_original"])}</span> ' if p["price_original"] else ""
        return (f'<a href="/vare/{p["slug"]}" class="group block"><img src="/bilder/liten/{p["image"]}" alt="" class="aspect-square"><p class="mt-2">{p["title"]}</p>'
                f'<p class="text-sm">{was}{kr(p["price"])}</p></a>')
    for i, p in enumerate(items):
        was = f'<p class="text-slate-500">Før <span class="line-through">{kr(p["price_original"])}</span></p>' if p["price_original"] else ""
        tint = "".join(f'<label class="border px-3 py-1"><input type="radio" name="f" class="sr-only">{c}</label>' for c in p["colors"])
        size = "".join(f'<label class="border px-3 py-1 {"opacity-40" if s in p["gone"] else ""}"><input type="radio" name="s" class="sr-only"{" disabled" if s in p["gone"] else ""}>{s}</label>' for s in p["sizes"])
        buy = '<button class="bg-slate-900 text-white w-full py-3">Legg i handlekurv</button><p class="text-green-700">På lager, sendes innen 2 dager</p>' if p["available"] else \
            '<button class="bg-slate-300 w-full py-3" disabled>Utsolgt</button><p>Få beskjed når varen er tilbake</p>'
        cloth = f'<details><summary>Materiale</summary><div class="py-2">{p["raw"]}</div></details>' if p["raw"] else ""
        art = f'<p class="text-xs text-slate-500">Art.nr. {p["style_ref"]}</p>' if p["style_ref"] else ""
        put(f"/vare/{p['slug']}", f"{p['title']} | Fjordmaske", (
            f'<main class="grid md:grid-cols-2 gap-10 px-6"><div class="col-span-2 text-sm"><a href="/">Hjem</a> / <a href="/alle-varer">{p["category"]}</a> / {p["title"]}</div>'
            f'<img src="/bilder/{p["image"]}" alt="{p["title"]}" class="w-full"><div><h1 class="text-3xl font-serif">{p["title"]}</h1>{art}<p class="text-2xl">{kr(p["price"])}</p>{was}'
            f'<fieldset><legend>Farge</legend>{tint}</fieldset><fieldset><legend>Størrelse</legend>{size}</fieldset>{buy}'
            f'<p class="py-4">Strikket på Vestlandet i små serier. Modellen er 178 cm.</p>{cloth}<details><summary>Vask og stell</summary><div class="py-2">Ullvask 30 grader. Tørkes flatt.</div></details></div></main>'
            f'<section class="px-6 py-10"><h2>Passer sammen med</h2><div class="grid grid-cols-3">{"".join(tile(x) for x in near(items, i, 1, 6, 11))}</div></section>'))
    for n in range(1, 5):
        numbers = " ".join(f'<span class="font-bold">{k}</span>' if k == n else f'<a href="/alle-varer?side={k}">{k}</a>' for k in range(1, 5))
        put(f"/alle-varer?side={n}", "Alle varer | Fjordmaske", f'<main class="px-6"><h1>Alle varer</h1><p>48 varer</p><div class="grid grid-cols-4 gap-6">{"".join(tile(p) for p in items[n * 12 - 12:n * 12])}</div>'
                                                             f'<div class="flex gap-3 py-8">Side {numbers}</div></main>')
    pages["/alle-varer"] = pages["/alle-varer?side=1"]
    put("/", "Fjordmaske", '<main class="p-12"><h1>Varmt, uansett vær</h1><p>Nye gensere i butikken nå.</p><a href="/alle-varer">Se alle varer</a></main>')
    put("/om-oss", "Om oss", '<main class="p-12"><h1>Om oss</h1><p>Et lite strikkeri siden 1987.</p></main>')
    put("/frakt", "Frakt og retur", '<main class="p-12"><h1>Frakt og retur</h1><p>Frakt kr 79,–.</p></main>')
    return Store("fjordmaske", host, "/alle-varer", "holdout", items, pages, robots="User-agent: *\nDisallow: /handlekurv\n")


def haneulgage() -> Store:
    host = "haneulgage.example"
    names = {"하루": "haru", "바람": "baram", "여울": "yeoul", "노을": "noeul", "가람": "garam", "마루": "maru", "누리": "nuri", "다온": "daon", "소담": "sodam", "이슬": "iseul", "온유": "onyu", "새벽": "saebyeok"}
    items = goods(host, 44, {"아우터": ("자켓", "jacket", ["S", "M", "L"]), "셔츠": ("셔츠", "shirt", ["S", "M", "L", "XL"]), "팬츠": ("팬츠", "pants", ["28", "30", "32"]), "가방": ("가방", "bag", ["FREE"])},
                  names, ["네이비", "베이지", "블랙", "아이보리", "카키"],
                  [("면 100%", {"면": 100}), ("겉감: 면 60%, 리넨 40% / 안감: 폴리에스터 100%", {"면": 60, "리넨": 40}), ("울 80%, 나일론 20%", {"울": 80, "나일론": 20})],
                  "KRW", 29000, 320000, lambda v: float(round(v / 1000) * 1000), "HG{}", "{name} {noun}")
    won, pages = (lambda v: f"{int(v):,}원"), {}
    menu = "".join(f"<li><a href='/shop/list?page=1'>{x}</a></li>" for x in ["전체상품"]) + "<li><a href='/board/notice'>공지사항</a></li><li><a href='/member/login'>로그인</a></li>"
    top = f"<div id='wrap'><div id='header'><h1 class='xans-layout-logotop'><a href='/'>하늘가게</a></h1><ul class='category'>{menu}</ul></div><div id='container'>"
    bottom = ("</div><div id='footer'><p>상호: 하늘가게 | 고객센터 02-000-0000 | 평일 10:00 - 17:00</p><p>배송비 3,000원 (70,000원 이상 구매 시 무료)</p>"
              "<p><a href='/member/agreement'>이용약관</a> | <a href='/member/privacy'>개인정보처리방침</a></p></div></div>")

    def box(p: dict) -> str:
        was = f"<li>소비자가 : <strike>{won(p['price_original'])}</strike></li>" if p["price_original"] else ""
        badge = "<img src='/web/icon/soldout.gif' alt='품절'>" if not p["available"] else ""
        return (f"<li id='anchorBox_{p['slug']}' class='item'><a href='/shop/goods/{p['slug']}'><img src='/web/product/small/{p['image']}'></a>"
                f"<p class='name'><a href='/shop/goods/{p['slug']}'>{p['title']}</a></p><ul>{was}<li>판매가 : {won(p['price'])}</li></ul>{badge}</li>")
    for i, p in enumerate(items):
        def row(k: str, v: str) -> str:
            return f"<tr><th scope='row'><span>{k}</span></th><td><span>{v}</span></td></tr>\n"
        price = (row("소비자가", f"<strike>{won(p['price_original'])}</strike>") if p["price_original"] else "") + row("판매가", f"<strong id='price_text'>{won(p['price'])}</strong>")
        points = row("적립금", won(p["price"] // 100) + " (1%)") + row("배송비", "3,000원 (70,000원 이상 구매 시 무료)")
        pick = "<option value='*'>- [필수] 옵션을 선택해 주세요 -</option><option value='**'>-------------------</option>"
        colors = f"<select id='option1'>{pick}{''.join(f'<option>{c}</option>' for c in p['colors'])}</select>"
        sizes = f"<select id='option2'>{pick}{''.join(f'<option>{s}{' [품절]' if s in p['gone'] else ''}</option>' for s in p['sizes'])}</select>"
        buy = "<a class='btnSubmit' href='#none'>바로구매</a> <a class='btnNormal' href='#none'>장바구니</a>" if p["available"] else "<span class='btnEm'>SOLD OUT</span> <span>품절된 상품입니다</span>"
        notice = "".join(row(k, v) for k, v in [("품번", p["style_ref"]), ("소재", p["raw"]), ("제조국", "대한민국"), ("세탁방법", "드라이클리닝"), ("품질보증기준", "관련 법 및 소비자 분쟁해결 기준에 따름")] if v)
        pages[f"/shop/goods/{p['slug']}"] = frame("ko", f"{p['title']} - 하늘가게", top, (
            f"<div class='path'><span>현재 위치</span><ol><li><a href='/'>홈</a></li><li><a href='/shop/list'>{p['category']}</a></li></ol></div>"
            f"<div class='detailArea'><div class='keyImg'><img src='/web/product/big/{p['image']}' class='BigImage'></div><div class='infoArea'><h2>{p['title']}</h2>"
            f"<table border='1' summary=''><caption>기본 정보</caption><tbody>{price}{points}{row('색상', colors)}{row('사이즈', sizes)}</tbody></table><div class='xans-action'>{buy}</div></div></div>"
            f"<div id='prdDetail'><p>매일 입기 좋은 데일리 아이템입니다.</p><h3>상품정보 제공고시</h3><table border='1'><tbody>{notice}</tbody></table></div>"
            f"<div class='relation'><h3>관련상품</h3><ul>{''.join(box(x) for x in near(items, i, 3, 8))}</ul></div>"), bottom, f"<meta property='og:image' content='http://{host}/web/product/big/{p['image']}'>")
    for n in range(1, 4):
        nums = "".join(f"<li><a href='?page={k}'{' class=this' if k == n else ''}>{k}</a></li>" for k in range(1, 4))
        pages[f"/shop/list?page={n}"] = frame("ko", "전체상품 - 하늘가게", top, f"<h2>전체상품</h2><p class='prdCount'>TOTAL <strong>44</strong> ITEMS</p><ul class='prdList grid4'>{''.join(box(p) for p in items[n * 16 - 16:n * 16])}</ul>"
                                              f"<div class='paginate'><a href='?page=1'>처음</a><ol>{nums}</ol><a href='?page={min(3, n + 1)}'>다음 페이지</a></div>", bottom)
    pages["/shop/list"] = pages["/shop/list?page=1"]
    pages["/"] = frame("ko", "하늘가게", top, "<div class='main'><p>겨울 신상 입고</p><a href='/shop/list'>전체상품 보기</a></div>", bottom)
    pages["/board/notice"] = frame("ko", "공지사항", top, "<h2>공지사항</h2><p>설 연휴 배송 안내</p>", bottom)
    return Store("haneulgage", host, "/shop/list", "holdout", items, pages, robots="User-agent: *\nDisallow: /member/\nDisallow: /order/\n")


def veldvlei() -> Store:
    host = "veldvlei-outfitters.example"
    names = {n: n.lower() for n in "Acacia Baobab Karoo Kudu Limpopo Marula Mopane Namib Protea Rooibos Springbok Tugela Umhlanga".split()}
    items = goods(host, 52, {"Tents": ("Tent", "tent", ["2-person", "4-person"]), "Backpacks": ("Backpack", "backpack", ["35 L", "55 L", "70 L"]),
                             "Lanterns": ("Lantern", "lantern", []), "Camp Chairs": ("Camp Chair", "camp-chair", [])},
                  names, ["Charcoal", "Khaki", "Olive", "Rust", "Sand"], [("", None)], "ZAR", 250, 7800, lambda v: float(round(v / 10) * 10 - 1), "VV{}", "{name} {noun}")
    rand, pages = (lambda v: f"R {money(v, ' ', '.')}"), {}
    top = '<div id="app" data-reactroot=""><header class="Header_root__a81Kx"><a href="/">Veldvlei Outfitters</a><a href="/gear">All gear</a><a href="/stores">Our stores</a><a href="/basket">Basket</a></header>'
    bottom = '<footer class="Footer_root__pp3Zq"><p>Prices in South African rand (ZAR), 15% VAT included. Delivery R 120.00.</p><a href="/stores">Our stores</a></footer></div><script src="/static/main.4c1d.js" defer></script>'

    def view(path: str, title: str, main: str, state: dict) -> None:
        pages[path] = frame("en-ZA", title, top, main, f"{bottom}<script>window.__STATE__={json.dumps(state)};window.__BUILD__='4c1d';</script>")
    for i, p in enumerate(items):
        others = near(items, i, 2, 5, 9)
        was = f'<span class="Price_was__Yq1">Was {rand(p["price_original"])}</span><span class="Price_save__o0c">Save {rand(p["price_original"] - p["price"])}</span>' if p["price_original"] else ""
        chips = lambda k, v: f'<div class="Chips_root__9sT"><span>{k}</span>{"".join(f"<button>{x}</button>" for x in v)}</div>' if v else ""  # noqa: E731
        code = f'<span class="Product_code__bb7">Product code: {p["style_ref"]}</span>' if p["style_ref"] else ""
        state = {"session": {"user": None, "basket": []}, "product": {
            "id": 88100 + i, "handle": p["slug"], "displayName": p["title"], "department": p["category"], "code": p["style_ref"], "money": {"iso": "ZAR", "selling": p["price"], "previous": p["price_original"]},
            "swatches": [{"label": c} for c in p["colors"]], "options": [{"label": s, "soldOut": s in p["gone"]} for s in p["sizes"]], "stockStatus": "IN_STOCK" if p["available"] else "SOLD_OUT",
            "pictures": [f"/pictures/{p['image']}"]}, "recommended": [{"handle": x["slug"], "displayName": x["title"], "money": {"iso": "ZAR", "selling": x["price"], "previous": x["price_original"]}} for x in others]}
        view(f"/gear/{p['slug']}", f"{p['title']} – Veldvlei Outfitters", (
            f'<main class="Product_root__c2L"><p class="Crumbs__k3"><a href="/gear">Gear</a><i>/</i><a href="/gear">{p["category"]}</a></p><img src="/pictures/{p["image"]}" alt="{p["title"]}"><h1>{p["title"]}</h1>{code}'
            f'<div class="Price_root__Xd4"><span class="Price_now__e5R">{rand(p["price"])}</span>{was}</div>{chips("Colour", p["colors"])}{chips("Size", p["sizes"])}'
            f'<p class="Stock__z8">{"In stock, ready to ship" if p["available"] else "Sold out online"}</p><p>Field-tested over two seasons. Two-year guarantee.</p></main>'
            f'<section class="Rail_root__m2"><h2>Campers also bought</h2>{"".join(f"<a href=/gear/{x["slug"]}>{x["title"]} <b>{rand(x["price"])}</b></a>" for x in others)}</section>'), state)
    for skip in range(0, 52, 18):
        cards = "".join(f'<li class="Card_root__7f"><a href="/gear/{p["slug"]}"><h3>{p["title"]}</h3><span>{rand(p["price"])}</span></a></li>' for p in items[skip:skip + 18])
        more = f'<a class="LoadMore__q1" href="/gear?skip={skip + 18}">Load more</a>' if skip + 18 < 52 else ""
        view(f"/gear?skip={skip}", "All gear – Veldvlei Outfitters", f"<main><h1>All gear</h1><p>Showing {min(52, skip + 18)} of 52</p><ul>{cards}</ul>{more}</main>",
             {"listing": {"count": 52, "skip": skip, "handles": [p["slug"] for p in items[skip:skip + 18]]}})
    pages["/gear"] = pages["/gear?skip=0"]
    view("/", "Veldvlei Outfitters", '<main><h1>Out there, sorted</h1><a href="/gear">Shop all gear</a></main>', {"home": {"headline": "Out there, sorted"}})
    view("/stores", "Our stores", "<main><h1>Our stores</h1><p>Open Monday to Saturday, 9 to 5.</p></main>", {"stores": []})
    return Store("veldvlei", host, "/gear", "holdout", items, pages, robots="User-agent: *\nDisallow: /basket\n")


def bettwerk() -> Store:
    host = "bettwerk-saentis.example"
    base, pages = f"http://{host}", {}
    names = {n: n.lower().replace("ü", "ue").replace("ä", "ae") for n in "Altmann Ebenalp Furgglen Gäbris Hundwil Kamor Kronberg Lütis Meglis Rotsteig Seealp Sitter Tierwis Urnäsch".split()}
    items = goods(host, 42, {"Bettwäsche": ("Bettbezug", "bettbezug", ["160x210 cm", "200x210 cm"]), "Kissen": ("Kissenbezug", "kissenbezug", ["50x70 cm", "65x65 cm", "65x100 cm"]),
                             "Decken": ("Wolldecke", "wolldecke", ["140x200 cm"])}, names, ["Anthrazit", "Moosgrün", "Naturweiss", "Rosé", "Taubenblau"],
                  [("100% Baumwolle", {"baumwolle": 100}), ("55% Leinen, 45% Baumwolle", {"leinen": 55, "baumwolle": 45}), ("Oberstoff: 90% Schurwolle, 10% Kaschmir. Rückseite: 100% Baumwolle", {"schurwolle": 90, "kaschmir": 10})],
                  "CHF", 49, 1450, lambda v: round(v) - 0.1, "BS.{}")
    chf = lambda v: f"CHF {money(v, chr(8217), '.')}"  # noqa: E731
    paths = {"Bettwäsche": "bettwaesche", "Kissen": "kissen", "Decken": "decken"}
    top = ('<header id="masthead"><a class="logo" href="/">Bettwerk Säntis</a><nav aria-label="Hauptmenü"><ul>' + "".join(f'<li><a href="/{v}/">{k}</a></li>' for k, v in paths.items()) +
           '<li><a href="/werkstatt/">Werkstatt</a></li></ul></nav></header>')
    bottom = '<footer><p>Bettwerk Säntis GmbH, Appenzell. Preise in Schweizer Franken inkl. MWST.</p><p>Versand CHF 9.00, ab CHF 150.00 gratis.</p><a href="/werkstatt/">Werkstatt</a></footer>'
    for i, p in enumerate(items):
        address, state = f"{base}/{paths[p['category']]}/{p['slug']}/", lambda s, p=p: "https://schema.org/" + ("OutOfStock" if s in p["gone"] else "InStock")
        group = {"@context": "https://schema.org/", "@type": "ProductGroup", "name": p["title"], "url": address, "image": [f"{base}/media/{p['image']}"], "variesBy": ["https://schema.org/color", "https://schema.org/size"],
                 "hasVariant": [{"@type": "Product", "name": f"{p['title']}, {c}, {s}", "color": c, "size": s, "offers": {"@type": "Offer", "price": p["price"], "priceCurrency": "CHF", "availability": state(s)}}
                                for c in p["colors"] for s in p["sizes"]]}
        crumbs = {"@context": "https://schema.org/", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": k + 1, "item": {"@id": u, "name": t}} for k, (t, u) in
                  enumerate([("Startseite", base + "/"), (p["category"], f"{base}/{paths[p['category']]}/"), (p["title"], address)])]}
        if p["style_ref"]:
            group["productGroupID"] = p["style_ref"]
        was = f' <small>statt {chf(p["price_original"])}</small>' if p["price_original"] else ""
        facts = "".join(f"<li><strong>{k}:</strong> {v}</li>" for k, v in [("Artikel-Nr.", p["style_ref"]), ("Material", p["raw"]), ("Farben", ", ".join(p["colors"])), ("Pflege", "Waschbar bei 40 Grad")] if v)
        stock = "".join(f"<tr><td>{s}</td><td>{'ausverkauft' if s in p['gone'] else 'lieferbar'}</td></tr>" for s in p["sizes"])
        pages[address.removeprefix(base)] = frame("de-CH", f"{p['title']} › Bettwerk Säntis", top, (
            f'<article class="produkt"><p class="pfad"><a href="/">Startseite</a> › <a href="/{paths[p["category"]]}/">{p["category"]}</a> › {p["title"]}</p><figure><img src="/media/{p["image"]}" alt=""></figure>'
            f'<h1>{p["title"]}</h1><p class="preis">{chf(p["price"])}{was}</p><ul class="angaben">{facts}</ul><table class="groessen"><tr><th>Grösse</th><th>Verfügbarkeit</th></tr>{stock}</table>'
            f'<p>Genäht in unserer Werkstatt.</p></article><aside><h2>Dazu passt</h2>{"".join(f"<p><a href={base}/{paths[x["category"]]}/{x["slug"]}/>{x["title"]}</a>, {chf(x["price"])}</p>" for x in near(items, i, 1, 4))}</aside>'),
            bottom, f'<script type="application/ld+json">{json.dumps(crumbs, ensure_ascii=False)}</script>\n<script type="application/ld+json">{json.dumps(group, ensure_ascii=False)}</script>')
    for category, path in paths.items():
        some = [p for p in items if p["category"] == category]
        for n in (1, 2):
            rows = "".join(f'<div class="zeile"><a href="/{path}/{p["slug"]}/"><img src="/media/k/{p["image"]}" alt=""></a><h2><a href="/{path}/{p["slug"]}/">{p["title"]}</a></h2><span>{chf(p["price"])}</span></div>' for p in some[n * 8 - 8:n * 8])
            other = f'<a href="/{path}/seite-2/">Weitere Artikel</a>' if n == 1 else f'<a href="/{path}/">Zurück</a>'
            pages[f"/{path}/" if n == 1 else f"/{path}/seite-2/"] = frame("de-CH", category, top, f'<h1>{category}</h1><p>{len(some)} Artikel</p>{rows}<p class="blaettern">{other}</p>', bottom)
    pages["/"] = frame("de-CH", "Bettwerk Säntis", top, '<h1>Schlafen wie auf der Alp</h1><p>Bettwäsche und Decken aus Appenzell.</p><p><a href="/bettwaesche/">Zur Bettwäsche</a></p>', bottom)
    pages["/werkstatt/"] = frame("de-CH", "Werkstatt", top, "<h1>Werkstatt</h1><p>Besuch nach Vereinbarung.</p>", bottom)
    return Store("bettwerk", host, "/", "holdout", items, pages, robots="User-agent: *\nDisallow: /kasse/\n")


def savipiha() -> Store:
    host, pages = "savipiha.example", {}
    names = {n: n.lower().replace("ä", "a").replace("ö", "o") for n in "Aalto Halla Kaste Kivi Lampi Meri Nummi Pouta Routa Saari Tuuli Usva".split()}
    items = goods(host, 50, {"Mukit": ("Muki", "muki", ["3 dl", "5 dl"]), "Kulhot": ("Kulho", "kulho", ["1 l", "2 l"]), "Lautaset": ("Lautanen", "lautanen", ["19 cm", "26 cm"]),
                             "Maljakot": ("Maljakko", "maljakko", []), "Kannut": ("Kannu", "kannu", [])}, names, ["Hiekka", "Musta", "Sammal", "Sininen", "Valkoinen"],
                  [("", None)], "EUR", 18, 240, lambda v: round(v) - 0.1, "SP-{}", "{name} {noun}")
    eur = lambda v: f"{money(v, ' ')} €"  # noqa: E731
    shelves = {"Mukit": "mukit", "Kulhot": "kulhot", "Lautaset": "lautaset", "Maljakot": "maljakot", "Kannut": "kannut"}
    top = '<div class="ylapalkki"><a href="/">Savipiha</a> | <a href="/kauppa.html">Kauppa</a> | <a href="/kurssit.html">Kurssit</a> | <a href="/yhteys.html">Yhteystiedot</a></div>'
    bottom = '<div class="alapalkki">Savipiha, Fiskarintie 0. Nouto pajalta ilmaiseksi, postitus 6,90 €. Käytämme vain välttämättömiä evästeitä.</div>'
    for i, p in enumerate(items):
        cost = (f'Norm. <s>{eur(p["price_original"])}</s> Nyt ' if p["price_original"] else "Hinta ") + f'<b property="price" content="{p["price"]:.2f}">{eur(p["price"])}</b>'
        lines = [f"Värit: {', '.join(p['colors'])}"] + ([f"Koot: {' / '.join(p['sizes'])}"] if p["sizes"] else []) + ([f'Tuotenumero: <span property="sku">{p["style_ref"]}</span>'] if p["style_ref"] else [])
        pages[f"/tuotteet/{p['slug']}.html"] = frame("fi", f"{p['title']} - Savipiha", top, (
            f'<div vocab="https://schema.org/" typeof="Product"><p><a href="/kauppa.html">Kauppa</a> &raquo; <a href="/kauppa/{shelves[p["category"]]}.html">{p["category"]}</a></p><h1 property="name">{p["title"]}</h1>'
            f'<img property="image" src="/kuvat/{p["image"]}" width="600"><p property="offers" typeof="Offer">{cost}<meta property="priceCurrency" content="EUR">'
            f'<link property="availability" href="https://schema.org/{"InStock" if p["available"] else "SoldOut"}"><br>{"Varastossa" if p["available"] else "Loppuunmyyty"}</p>'
            f'<p>{"<br>".join(lines)}</p><p property="description">Käsin dreijattu. Kestää konepesun ja uunin.</p></div>'
            f'<h3>Samasta uunista</h3><p>{" &middot; ".join(f"<a href=/tuotteet/{x["slug"]}.html>{x["title"]}</a> {eur(x["price"])}" for x in near(items, i, 2, 7))}</p>'), bottom)
    for category, path in shelves.items():
        rows = "".join(f'<tr><td><a href="/tuotteet/{p["slug"]}.html"><img src="/kuvat/pieni/{p["image"]}"></a></td><td><a href="/tuotteet/{p["slug"]}.html">{p["title"]}</a><br>{eur(p["price"])}</td></tr>' for p in items if p["category"] == category)
        pages[f"/kauppa/{path}.html"] = frame("fi", category, top, f"<h1>{category}</h1><table>{rows}</table>", bottom)
    pages["/kauppa.html"] = frame("fi", "Kauppa", top, "<h1>Kauppa</h1><ul>" + "".join(f'<li><a href="/kauppa/{v}.html">{k}</a> (10)</li>' for k, v in shelves.items()) + "</ul>", bottom)
    pages["/"] = frame("fi", "Savipiha", top, '<h1>Savipiha</h1><p>Pieni keramiikkapaja.</p><p><a href="/kauppa.html">Kauppaan</a></p>', bottom)
    pages["/kurssit.html"] = frame("fi", "Kurssit", top, "<h1>Kurssit</h1><p>Dreijauskurssi 95,00 €, seuraava keväällä.</p>", bottom)
    pages["/yhteys.html"] = frame("fi", "Yhteystiedot", top, "<h1>Yhteystiedot</h1><p>Avoinna ti-la.</p>", bottom)
    return Store("savipiha", host, "/kauppa.html", "holdout", items, pages)


# --- sites that sell nothing ----------------------------------------------

def airwaves() -> Store:
    """Everything is in the list; the county is the heading above a group."""
    rng, host, rows, pages = random.Random("airwaves"), "airwaves-register.example", [], {}
    counties = ["Clare", "Donegal", "Galway", "Kerry", "Mayo", "Sligo", "Waterford", "Wexford"]
    first, last = "Tidal Hilltop Harbour Lantern Bogside Headland".split(), ["Radio", "FM", "Community Radio", "Sound", "Voice", "Airwaves", "Wireless", "Broadcast"]
    for i in range(48):
        rows.append({"station": f"{first[i % 6]} {last[(i // 6 + i) % 8]}", "county": counties[i // 6], "frequency": f"{rng.randrange(880, 1078) / 10:.1f} FM", "on_air_since": rng.randrange(1978, 2021),
                     "language": rng.choice(["English", "Irish", "Irish and English"]), "phone": f"555 {rng.randrange(1000, 9999)}" if i % 9 != 4 else ""})
    top = '<a class="skip" href="#content">Skip to content</a><header><p>Airwaves Register</p><nav><a href="/">Home</a> <a href="/stations">Stations</a> <a href="/apply">Apply for a licence</a></nav></header>'
    bottom = '<footer><p>Register office: 555 0100. Last updated 3 December 2026.</p><p>This site uses one cookie to remember your text size.</p></footer>'
    for n in range(1, 5):
        body = ""
        for c in counties[n * 2 - 2:n * 2]:
            body += f"<h2>{c}</h2><ul class=\"station-list\">" + "".join(
                f'<li><h3>{r["station"]}</h3><p><span class="freq">{r["frequency"]}</span>, on air since {r["on_air_since"]}</p><p>Broadcasts in {r["language"]}</p>' + (f'<p>Phone: {r["phone"]}</p>' if r["phone"] else "") + "</li>"
                for r in rows if r["county"] == c) + "</ul>"
        step = (f'<a href="/stations/{n - 1}">Previous counties</a> ' if n > 1 else "") + (f'<a href="/stations/{n + 1}">More counties</a>' if n < 4 else "")
        pages[f"/stations/{n}"] = frame("en-IE", "Stations by county", top, f'<main id="content"><h1>Stations by county</h1><p>48 licensed stations in 8 counties.</p>{body}<nav aria-label="Pages">{step}</nav></main>', bottom)
    pages["/stations"] = pages["/stations/1"]
    pages["/"] = frame("en-IE", "Airwaves Register", top, '<main id="content"><h1>Community radio, listed</h1><a href="/stations">See the stations</a></main>', bottom)
    pages["/apply"] = frame("en-IE", "Apply", top, '<main id="content"><h1>Apply for a licence</h1><p>Applications open in May.</p></main>', bottom)
    return Store("airwaves", host, "/stations", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="radio station")


def cocotte() -> Store:
    rng, host, rows, pages = random.Random("cocotte"), "cocotte-de-lise.example", [], {}
    dishes = {"Entrées": ["Velouté", "Salade", "Terrine"], "Plats": ["Gratin", "Tajine", "Risotto"], "Desserts": ["Tarte", "Clafoutis", "Crème"]}
    tastes = {"Entrées": ["de courge", "de lentilles", "aux noix", "de betterave", "au chèvre", "de fenouil"], "Plats": ["aux poireaux", "de légumes", "aux champignons", "au potiron", "aux épinards", "d'hiver"],
              "Desserts": ["aux poires", "au citron", "aux prunes", "à la vanille", "aux figues", "au miel"]}
    span = lambda m: f"{m} min" if m < 60 else f"{m // 60} h" + (f" {m % 60:02d}" if m % 60 else "")  # noqa: E731
    for i, (course, dish, taste) in enumerate((c, d, t) for t in range(6) for d in range(3) for c in dishes):
        rows.append({"recipe": f"{dishes[course][dish]} {tastes[course][taste]}", "course": course, "author": rng.choice(["Lise Carpentier", "Noé Vasseur", "Mina Aubry"]), "preparation_time": span(rng.randrange(10, 50, 5)),
                     "cooking_time": span(rng.randrange(15, 130, 5)) if i % 8 != 5 else "", "servings": rng.choice([2, 4, 6, 8]), "difficulty": rng.choice(["Facile", "Moyen", "Difficile"])})
    link = lambda i: f"/recette/{610 + i * 7}/"  # noqa: E731
    top = '<div class="site-header"><a href="/" rel="home">La Cocotte de Lise</a><ul><li><a href="/recettes/">Toutes les recettes</a></li><li><a href="/a-propos/">À propos</a></li></ul></div>'
    bottom = '<div class="site-footer"><p>Écrit à la main, testé à la maison.</p><p>En poursuivant votre visite, vous acceptez les cookies de mesure.</p><a href="/a-propos/">À propos</a></div>'
    for i, r in enumerate(rows):
        times = f'<li><i class="ico-knife"></i> Préparation <b>{r["preparation_time"]}</b></li>' + (f'<li><i class="ico-pot"></i> Cuisson <b>{r["cooking_time"]}</b></li>' if r["cooking_time"] else "") + '<li><i class="ico-moon"></i> Repos <b>10 min</b></li>'
        pages[link(i)] = frame("fr", f"{r['recipe']} – La Cocotte de Lise", top, (
            f'<div class="entry"><h1>{r["recipe"]}</h1><p class="byline">Une recette de <em>{r["author"]}</em>, dans <a href="/recettes/">{r["course"]}</a> · {rng.randrange(2, 60)} commentaires</p><ul class="infos">{times}<li>Pour {r["servings"]} personnes</li>'
            f'<li>Niveau : {r["difficulty"]}</li></ul><h2>Ingrédients</h2><ul><li>{rng.randrange(1, 9) * 100} g de légumes ou de fruits</li><li>2 œufs</li><li>1 pincée de sel</li></ul><h2>Étapes</h2><ol><li>Préchauffez le four à 180 °C.</li>'
            f'<li>Mélangez, puis laissez reposer.</li></ol></div><div class="widget"><h4>À lire aussi</h4>{"".join(f"<div><a href={link((i + k) % 54)}>{rows[(i + k) % 54]["recipe"]}</a> <span>{rows[(i + k) % 54]["preparation_time"]}</span></div>" for k in (4, 13))}</div>'), bottom)
    for n in range(1, 7):
        posts = "".join(f'<div class="post"><h2><a href="{link(i)}">{rows[i]["recipe"]}</a></h2><p>Une idée simple pour la semaine. <a href="{link(i)}">Lire la suite</a></p></div>' for i in range(n * 9 - 9, n * 9))
        after = f'<a class="next page-numbers" href="/recettes/page/{n + 1}/">Recettes précédentes →</a>' if n < 6 else ""
        pages["/recettes/" if n == 1 else f"/recettes/page/{n}/"] = frame("fr", "Toutes les recettes", top, f'<div class="archive"><h1>Toutes les recettes</h1>{posts}{after}</div>', bottom)
    pages["/"] = frame("fr", "La Cocotte de Lise", top, '<div class="hero"><p>Des plats simples, toute l’année.</p><a href="/recettes/">Toutes les recettes</a></div>', bottom)
    pages["/a-propos/"] = frame("fr", "À propos", top, "<h1>À propos</h1><p>Trois amis, une cocotte.</p>", bottom)
    return Store("cocotte", host, "/recettes/", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="recipe")


def pecios() -> Store:
    """No paging: the start page leads to four zones, and each zone to its wrecks."""
    rng, host, rows, pages = random.Random("pecios"), "pecios-del-sur.example", [], {}
    zones = {"Bahía Honda": "bahia-honda", "Cabo Ceniza": "cabo-ceniza", "Golfo de Arenas": "golfo-de-arenas", "Islas Cormorán": "islas-cormoran"}
    first, last = "Santa Reina Virgen Gran Nueva Bella".split(), "Aurelia Candelaria Dorotea Esperanza Fermina Gaviota Herminia Isidora".split()
    pairs = random.Random("ships").sample([f"{a} {b}" for a in first for b in last], 46)
    for i, ship in enumerate(pairs):
        rows.append({"ship": ship, "zone": list(zones)[i % 4], "type": rng.choice(["Vapor", "Goleta", "Bergantín", "Pesquero", "Carguero"]), "year_sunk": rng.randrange(1790, 1972), "maximum_depth": f"{rng.randrange(18, 62)} m",
                     "length": f"{rng.randrange(19, 118)} m" if i % 7 != 3 else "", "cause": rng.choice(["Temporal", "Incendio", "Colisión", "Encalló en un arrecife"])})
    slug = lambda r: r["ship"].lower().replace(" ", "_")  # noqa: E731
    top = '<table class="cabecera" width="100%"><tr><td><a href="/"><img src="/img/ancla.gif" alt="Pecios del Sur"></a></td><td><a href="/zonas">Zonas</a> - <a href="/normas">Normas de buceo</a></td></tr></table>'
    bottom = '<hr><p class="pie">Pecios del Sur, inventario de aficionados. Bote de apoyo: 45 m de eslora máxima en puerto. Este sitio usa cookies propias.</p>'
    for i, r in enumerate(rows):
        data = [("Zona", r["zone"]), ("Tipo de barco", r["type"]), ("Año de botadura", str(r["year_sunk"] - rng.randrange(4, 40))), ("Año del hundimiento", str(r["year_sunk"])), ("Causa", r["cause"]), ("Eslora", r["length"]),
                ("Profundidad mínima", f"{int(r['maximum_depth'][:-2]) - rng.randrange(4, 14)} m"), ("Profundidad máxima", r["maximum_depth"])]
        cells = "".join(f'<tr bgcolor="{"#eef" if k % 2 else "#fff"}"><td align="right"><b>{a}</b></td><td>{b}</td></tr>' for k, (a, b) in enumerate((a, b) for a, b in data if b))
        close = near([x for x in rows if x["zone"] == r["zone"]], i // 4, 1, 2)
        pages[f"/pecio/{slug(r)}"] = frame("es", f"{r['ship']} | Pecios del Sur", top, (
            f'<h1>{r["ship"]}</h1><img src="/fotos/{slug(r)}.jpg" align="right"><table class="ficha" cellpadding="4">{cells}</table><p>Inmersión recomendada solo con marea parada.</p>'
            f'<h3>Pecios cercanos</h3><ul>{"".join(f"<li><a href=/pecio/{slug(x)}>{x["ship"]}</a> ({x["type"]}, {x["maximum_depth"]})</li>" for x in close)}</ul>'), bottom)
    for zone, path in zones.items():
        some = [r for r in rows if r["zone"] == zone]
        pages[f"/zonas/{path}"] = frame("es", zone, top, f"<h1>{zone}</h1><p>{len(some)} pecios en esta zona</p><ol>" + "".join(f'<li><a href="/pecio/{slug(r)}">{r["ship"]}</a></li>' for r in some) + "</ol>", bottom)
    pages["/zonas"] = frame("es", "Zonas", top, "<h1>Elija una zona</h1><p>46 pecios inventariados</p>" + "".join(f'<p><a href="/zonas/{v}">{k}</a></p>' for k, v in zones.items()), bottom)
    pages["/"] = frame("es", "Pecios del Sur", top, '<h1>Pecios del Sur</h1><p><a href="/zonas">Entrar al inventario</a></p>', bottom)
    pages["/normas"] = frame("es", "Normas de buceo", top, "<h1>Normas de buceo</h1><p>No se retira nada del fondo.</p>", bottom)
    return Store("pecios", host, "/zonas", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="shipwreck")


def recalls() -> Store:
    """The small one: 25 notices."""
    rng, host, rows, pages = random.Random("recalls"), "recall-notices.example", [], {}
    things = ["Kettle", "Bunk bed", "Bicycle helmet", "Night light", "Baby monitor", "Hair dryer", "Pressure cooker", "Folding ladder", "Toy tractor", "Heated blanket", "Phone charger", "Garden swing", "Car seat"]
    months = ["November", "October", "September", "August", "July"]
    for i in range(25):
        rows.append({"product": f"{rng.choice(['Orlo', 'Pim', 'Vanta', 'Quill', 'Tello'])} {things[i % 13].lower()} {rng.choice('ABCDEK')}{i + 11}", "notice_number": f"RN-2026-{418 - i * 3}", "maker": rng.choice(["Dunmore Appliances", "Hartleigh & Sons", "Brightfold Ltd", "Osterby Trading"]),
                     "hazard": rng.choice(["Fire", "Electric shock", "Choking", "Fall", "Burns"]), "date": f"{27 - i % 5 * 5} {months[i // 5]} 2026", "units_sold": f"{rng.randrange(3, 480) * 50:,}" if i % 8 != 2 else ""})
    link = lambda i: f"/notices/{rows[i]['notice_number'].lower()}"  # noqa: E731
    top = '<div class="banner" role="banner"><a href="/">Product Recall Notices</a></div><ul class="menu"><li><a href="/notices">Latest notices</a></li><li><a href="/report-a-product">Report a product</a></li></ul>'
    bottom = '<div class="contentinfo" role="contentinfo"><p>Office of Product Notices. Call 555 0111, Monday to Friday.</p></div>'
    for i, r in enumerate(rows):
        units = f'<p>About <strong>{r["units_sold"]}</strong> units were sold in the country.</p>' if r["units_sold"] else ""
        seen = "".join(f'<li><a href="{link(k)}">{rows[k]["product"]}</a><br>Hazard: {rows[k]["hazard"]}, {rows[k]["date"]}</li>' for k in ((i + 1) % 25, (i + 6) % 25))
        pages[link(i)] = frame("en-GB", f"Recall: {r['product']}", top, (
            f'<div role="main"><p class="tag">Hazard: {r["hazard"]}</p><h1>{r["product"]}</h1><p class="published">Published {r["date"]}</p><h2>What is being recalled</h2><p>{r["maker"].replace("&", "&amp;")} is recalling this product. The notice number is {r["notice_number"]}.</p>{units}'
            f'<h2>What to do</h2><p>Stop using it now and return it to the shop within {rng.choice([30, 60, 90])} days for a refund.</p><dl><dt>Notice number</dt><dd>{r["notice_number"]}</dd><dt>Made by</dt><dd>{E(r["maker"])}</dd></dl></div><div class="related"><h2>Other notices</h2><ul>{seen}</ul></div>'), bottom)
    for n in range(3):
        cards = "".join(f'<div class="notice"><span>{rows[i]["date"]}</span><h3><a href="{link(i)}">{rows[i]["product"]}</a></h3></div>' for i in range(n * 10, min(25, n * 10 + 10)))
        after = f'<a href="/notices?before={rows[n * 10 + 9]["notice_number"].lower()}">Earlier notices</a>' if n < 2 else ""
        pages["/notices" if n == 0 else f"/notices?before={rows[n * 10 - 1]['notice_number'].lower()}"] = frame("en-GB", "Latest notices", top, f'<div role="main"><h1>Latest notices</h1>{cards}<p>{after}</p></div>', bottom)
    pages["/"] = frame("en-GB", "Product Recall Notices", top, '<div role="main"><h1>Is your product safe?</h1><a href="/notices">Latest notices</a></div>', bottom)
    pages["/report-a-product"] = frame("en-GB", "Report a product", top, '<div role="main"><h1>Report a product</h1><p>Write to us with a photo.</p></div>', bottom)
    return Store("recalls", host, "/notices", "holdout", rows, pages, kind="records", columns=list(rows[0]), what="recall notice")


# --- a store that was redesigned ------------------------------------------

def tidewick() -> Store:
    """The addresses are the same; the theme, the sitemap and the way the facts are written are new."""
    host, old = "tidewickhome.example", woo_items("tidewick", 45)
    items, base, pages = moved_prices(old), f"http://{host}", {}
    pound = lambda v: f"£{money(v, ',', '.')}"  # noqa: E731
    top = '<header class="wp-block-template-part"><p class="wp-block-site-title"><a href="/">Tidewick Home</a></p><nav class="wp-block-navigation"><a href="/shop/">Shop</a><a href="/journal/">Journal</a><a href="/basket/">Basket</a></nav></header>'
    bottom = '<footer class="wp-block-template-part"><p>Free UK delivery over £75.00. We use cookies to keep your basket.</p><a href="/journal/">Journal</a></footer>'
    for i, p in enumerate(items):
        price = f'<span class="amount amount--now">{pound(p["price"])}</span>' + (f'<span class="amount amount--was"><span class="screen-reader-text">Previous price</span>{pound(p["price_original"])}</span>' if p["price_original"] else "")
        facts = "".join(f'<div class="spec"><h3 class="spec-label">{k}</h3><p class="spec-text">{E(v)}</p></div>' for k, v in [("Made from", p["raw"]), ("Cushion pad", "100% feather"), ("Model", p["style_ref"])])
        pills = lambda k, v: f'<h3>{k}</h3><ul class="pills">{"".join(f"<li>{x}</li>" for x in v)}</ul>'  # noqa: E731
        pages[f"/product/{p['slug']}/"] = frame("en-GB", f"{p['title']} – Tidewick Home", top, (
            f'<main class="wp-block-group"><p class="trail"><a href="/">Home</a> <a href="/shop/">{p["category"]}</a></p><div class="wp-block-columns"><figure class="wp-block-image"><img src="{base}/wp-content/uploads/{p["image"]}" alt="{p["title"]}"></figure>'
            f'<div class="wp-block-column"><h1 class="wp-block-post-title">{p["title"]}</h1><div class="amounts">{price}</div><p class="availability">{"In stock" if p["available"] else "Out of stock"}</p>{pills("Colour", p["colors"])}{pills("Size", p["sizes"])}'
            f'<p>Made in small batches.</p></div></div><div class="specs">{facts}</div></main><section class="you-may-like"><h2>You may also like</h2>'
            f'{"".join(f"<p><a href=/product/{x["slug"]}/>{x["title"]}</a> <span class=amount>{pound(x["price"])}</span></p>" for x in near(items, i, 1, 10))}</section>'), bottom)
    for n in range(1, 5):
        tiles = "".join(f'<li class="wp-block-post"><a href="{base}/product/{p["slug"]}/">{p["title"]}</a></li>' for p in items[n * 12 - 12:n * 12])
        after = f'<a class="wp-block-query-pagination-next" href="/shop/?query-page={n + 1}">Next Page</a>' if n < 4 else ""
        pages[f"/shop/?query-page={n}"] = frame("en-GB", "Shop – Tidewick Home", top, f'<main class="wp-block-group"><h1>Shop</h1><ul class="wp-block-post-template">{tiles}</ul>{after}</main>', bottom)
    pages["/shop/"] = pages["/shop/?query-page=1"]
    pages["/"] = frame("en-GB", "Tidewick Home", top, '<main class="wp-block-group"><h1>A new look, the same makers</h1><a href="/shop/">Shop everything</a></main>', bottom)
    pages["/journal/"] = frame("en-GB", "Journal", top, "<main><h1>Journal</h1><p>How we wash wool.</p></main>", bottom)
    pages["/sitemap_index.xml"] = index([f"{base}/page-sitemap.xml", f"{base}/product-sitemap.xml"])
    pages["/page-sitemap.xml"] = sitemap([f"{base}/", f"{base}/journal/"])
    pages["/product-sitemap.xml"] = sitemap([f"{base}/product/{p['slug']}/" for p in items])
    return Store("tidewick", host, "/", "holdout", items, pages, kind="repair", old_parser=WOO_PARSER, old_truth=old,
                 robots=f"User-agent: *\nDisallow: /basket/\nSitemap: {base}/sitemap_index.xml\n",
                 correction={"slug": old[2]["slug"], "field": "composition", "value": old[2]["raw"], "why": "the cushion pad was read as the fabric"},
                 notes="Reads the product table; the cushion pad row is not the fabric.")


BUILDERS = [fjordmaske, haneulgage, veldvlei, bettwerk, savipiha, airwaves, cocotte, pecios, recalls, tidewick]
