"""Common shapes of sites that sell nothing, made up. Each is read by the drafted parser with no correction."""

import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/ecommerce-research/evals"))
from stores import Store, page  # noqa: E402

r = random.Random(4)
W = lambda *a: r.choice(a)  # noqa: E731


def P(n, f):
    return [f(i) for i in range(n)]


def paged(base, cards, wrap, per, nxt, q="page"):
    out = {}
    k = (len(cards) + per - 1) // per
    for i in range(k):
        more = nxt(f"{base}?{q}={i+2}", i + 1) if i + 1 < k else ""
        out[f"{base}?{q}={i+1}"] = page(
            "Site",
            f"<header><nav><a href='/'>Home</a><a href='/about'>About</a><a href='/contact'>Contact</a></nav></header><main><h1>All</h1>{wrap(''.join(cards[i*per:(i+1)*per]))}{more}</main><footer><a href='/terms'>Terms</a></footer>",
        )
    out[base] = out[f"{base}?{q}=1"]
    return out


SHAPES = []


def add(name, start, truth, pages):
    SHAPES.append(Store(name, name + ".example", start, "dev", truth, pages, kind="records", columns=list(truth[0])))


who = ["Ana Ruiz", "Tom Hale", "Mei Lin", "Ola Berg"]
# articles
t = P(37, lambda i: dict(title=f"How rivers bend {i}", author=W(*who), published=f"2026-0{1+i%9}-1{i%9}"))
pg = paged(
    "/blog",
    [f'<article class="post"><h2><a href="/blog/how-rivers-bend-{i}">{x["title"]}</a></h2><p class="excerpt">A short text about it…</p></article>' for i, x in enumerate(t)],
    lambda c: c,
    10,
    lambda u, n: f'<nav class="pagination"><a class="older-posts" rel="next" href="{u}">Older posts</a></nav>',
)
for i, x in enumerate(t):
    pg[f"/blog/how-rivers-bend-{i}"] = page(
        x["title"],
        f'<main><article><h1>{x["title"]}</h1><div class="byline">By <a rel="author" href="/a/1">{x["author"]}</a> on <time datetime="{x["published"]}T09:00">{x["published"]}</time></div><p>Text of it.</p></article><aside><h3>Read next</h3><a href="/blog/how-rivers-bend-0">x</a></aside></main>',
    )
add("blog", "/blog", t, pg)
# homes, "Beds: 3" lists
t = P(41, lambda i: dict(address=f"{i+3} Mill Lane", price=float(200000 + i * 5000), bedrooms=str(1 + i % 5), area=f"{60+i} m²"))
pg = paged(
    "/for-sale",
    [f'<div class="property-card"><a href="/for-sale/{1000+i}"><img src="/i/{i}.jpg" alt=""></a><span>£{int(x["price"]):,}</span></div>' for i, x in enumerate(t)],
    lambda c: f'<div class="grid">{c}</div>',
    9,
    lambda u, n: f'<ul class="pages"><li>{n}</li><li><a href="{u}">{n+1}</a></li></ul>',
)
for i, x in enumerate(t):
    pg[f"/for-sale/{1000+i}"] = page(
        "Home", f'<main><h1>{x["address"]}</h1><p class="price">£{int(x["price"]):,}</p><ul class="specs"><li>Bedrooms: {x["bedrooms"]}</li><li>Bathrooms: 1</li><li>Area: {x["area"]}</li></ul></main>'
    )
add("homes", "/for-sale", t, pg)
# directory without pages, labels in bold, show more by offset
t = P(33, lambda i: dict(name=f"Studio {i}", phone=f"+34 93 000 {100+i}", city=W("Girona", "Reus", "Vic"), speciality=W("Yoga", "Pilates")))
add(
    "directory",
    "/members",
    t,
    paged(
        "/members",
        [
            f'<div class="member"><h3>{x["name"]}</h3><p><strong>City:</strong> {x["city"]}</p><p><strong>Phone:</strong> <a href="tel:{x["phone"]}">{x["phone"]}</a></p><p><strong>Speciality:</strong> {x["speciality"]}</p></div>'
            for x in t
        ],
        lambda c: f"<section>{c}</section>",
        8,
        lambda u, n: f'<a class="btn load" href="{u}">Show more</a>',
    ),
)
# recipes in French, ld+json nested
t = P(35, lambda i: dict(name=f"Tarte {i}", author=W(*who), cook_time=f"PT{20+i}M", recipe_yield=f"{2+i%6} parts"))
pg = paged("/recettes", [f'<li><a href="/recettes/tarte-{i}">{x["name"]}</a></li>' for i, x in enumerate(t)], lambda c: f"<ul>{c}</ul>", 12, lambda u, n: f'<a href="{u}">Suivant</a>')
for i, x in enumerate(t):
    pg[f"/recettes/tarte-{i}"] = page(
        x["name"],
        f'<main><h1>{x["name"]}</h1></main>',
        '<script type="application/ld+json">'
        + json.dumps(
            {"@context": "https://schema.org", "@type": "Recipe", "name": x["name"], "author": {"@type": "Person", "name": x["author"]}, "cookTime": x["cook_time"], "recipeYield": x["recipe_yield"]}
        )
        + "</script>",
    )
add("recipes", "/recettes", t, pg)
# microdata course catalogue, German labels
t = P(30, lambda i: dict(title=f"Kurs {i}", teacher=W(*who), price=float(50 + i), level=W("Anfänger", "Profi")))
pg = paged(
    "/kurse", [f'<tr><td><a href="/kurse/k{i}">{x["title"]}</a></td><td>{i}</td></tr>' for i, x in enumerate(t)], lambda c: f"<table>{c}</table>", 10, lambda u, n: f'<a href="{u}">Nächste Seite »</a>'
)
for i, x in enumerate(t):
    pg[f"/kurse/k{i}"] = page(
        x["title"],
        f'<main itemscope itemtype="https://schema.org/Course"><h1 itemprop="name">{x["title"]}</h1><table><tr><th>Kursleitung</th><td class="teacher">{x["teacher"]}</td></tr><tr><th>Preis</th><td>{x["price"]:.2f} €</td></tr><tr><th>Niveau</th><td>{x["level"]}</td></tr></table></main>',
    )
add("courses", "/kurse", t, pg)
# hotels: rating in aria-label, card list with own pages but fields in list; price "from"
t = P(28, lambda i: dict(name=f"Hotel {i}", city=W("Porto", "Faro"), rating=f"{3+i%2}.{i%10}", price=float(60 + i)))
pg = paged(
    "/hotels",
    [
        f'<article class="hotel"><h2 class="hotel-name">{x["name"]}</h2><span class="hotel-city">{x["city"]}</span><span class="rating" aria-label="Rated {x["rating"]} out of 5">{x["rating"]}</span><span class="price">from €{int(x["price"])}</span></article>'
        for x in t
    ],
    lambda c: c,
    7,
    lambda u, n: f'<a aria-label="Next page" href="{u}">→</a>',
    "p",
)
add("hotels", "/hotels", t, pg)
# datasets in a definition list, long "view" link
t = P(26, lambda i: dict(title=f"Dataset {i}", publisher=W("City", "State"), licence=W("CC0", "CC-BY"), updated=f"2026-10-{10+i%20}"))
pg = paged(
    "/data",
    [f'<div class="result"><h3>{x["title"]}</h3><p>Text</p><a href="/data/set?id={i}">View details</a></div>' for i, x in enumerate(t)],
    lambda c: c,
    10,
    lambda u, n: f'<a class="next page-numbers" href="{u}">Next</a>',
)
for i, x in enumerate(t):
    pg[f"/data/set?id={i}"] = page(
        x["title"],
        f'<main><h1>{x["title"]}</h1><div class="meta"><div><span>Publisher</span><span>{x["publisher"]}</span></div><div><span>Licence</span><span>{x["licence"]}</span></div><div><span>Updated</span><span>{x["updated"]}</span></div></div></main>',
    )
add("datasets", "/data", t, pg)
