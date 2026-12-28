"""Base parser for Shopify stores. It reads most of them as it is; a site parser overrides `details` for what it gets wrong."""
from __future__ import annotations

import html, json, os, re
from urllib.parse import urljoin, urlsplit

from pages import Page, names_for
from scout import Blocked, Frozen, HttpError, OffSite, ScoutError, visible_lines


def _shared(skus):
    """The start all sizes and colors of a model have in common: AB12-S and AB12-M are model AB12."""
    skus = [s for s in skus if s]
    start = os.path.commonprefix(skus).rstrip("-_./ ") if skus else ""
    return start if len(start) > 2 else None


class ShopifyParser(metaclass=Frozen):
    MAX_PAGES = 500

    BULK = True  # one request lists 250 products with prices, sizes and stock. False opens two addresses per product instead

    def __init__(self, fetch):
        self.fetch, self.listed = fetch, {}

    def discover(self, url):
        """A /collections/ address crawls that collection; any other address crawls the whole store."""
        inside = re.search(r"^(.*?/collections/[^/?#]+)", url)
        if self.BULK:
            found = self._bulk(url, inside.group(1) if inside else urljoin(url, "/").rstrip("/"))
            if found:
                return found
        return self._collection(url) if inside else self._sitemap(url)

    def _bulk(self, url, base):
        out = []
        for page in range(1, self.MAX_PAGES + 1):
            address = f"{base}/products.json?limit=250&page={page}"
            try:
                items = json.loads(self.fetch.get(address)).get("products") or []
            except (HttpError, OffSite, ValueError):
                return []  # this store has no such list
            except Blocked as e:
                if "robots.txt" in str(e):
                    return []
                raise Blocked(f"{e}. The store refuses its product list. Ask the user before setting BULK = False in the parser, which reads only the product pages")
            for p in items:
                u = urljoin(url, "/products/" + p["handle"])
                self.listed[u] = p
                out.append({"url": u, "changed": p.get("updated_at")})
            if len(items) < 250:
                return out
        raise ScoutError(f"Over {self.MAX_PAGES} pages at {base}")

    @staticmethod
    def _as_js(p):
        """A product of products.json in the shape of its /products/x.js."""
        cents = lambda v: round(float(v) * 100) if v else 0
        variants = [{"sku": v.get("sku"), "available": v.get("available", True), "options": [v.get(f"option{i}") for i in (1, 2, 3)][:len(p.get("options") or [])]} for v in p["variants"]]
        images = p.get("images") or []
        return {"title": p["title"], "type": p.get("product_type"), "price_min": min((cents(v["price"]) for v in p["variants"]), default=0),
                "compare_at_price_max": max((cents(v.get("compare_at_price")) for v in p["variants"]), default=0), "available": any(v["available"] for v in variants),
                "options": p.get("options") or [], "variants": variants, "featured_image": images[0]["src"] if images else None, "images": [i["src"] for i in images], "published_at": p.get("published_at"),
                "tags": p.get("tags") or [], "description": p.get("body_html")}

    def _collection(self, url):
        base, seen = url.split("?")[0], {}
        for page in range(1, self.MAX_PAGES + 1):
            markup = self.fetch.get(f"{base}?page={page}")
            main = re.search(r"<main\b[\s\S]*?</main>", markup)
            if not main:
                raise ScoutError(f"No <main> on {base}?page={page}; override discover()")
            found = [urljoin(base, "/products/" + h) for h in re.findall(r'href="[^"]*?/products/([^"#?/]+)', main.group())]
            new = [u for u in found if u not in seen]
            if not new:
                return list(seen)
            seen.update(dict.fromkeys(new))
        raise ScoutError(f"Over {self.MAX_PAGES} pages at {base}")

    def _sitemap(self, url):
        index, final = self.fetch.resolve(urljoin(url, "/sitemap.xml"))
        out = []
        for loc in re.findall(r"<loc>([^<]+)", index):
            loc = html.unescape(loc)
            if urlsplit(loc).path.startswith("/sitemap_products_"):  # skips translated copies
                out += [html.unescape(u) for u in re.findall(r"<loc>([^<]+/products/[^<]+)</loc>", self.fetch.get(loc))]
        return out

    def parse(self, url):
        js = self._as_js(self.listed[url]) if url in self.listed else json.loads(self.fetch.get(url + ".js"))
        page = self.fetch.get(url)
        currency = re.search(r'Shopify\.currency\s*=\s*\{"active":"([A-Z]{3})"', page)
        options = {o["name"].lower(): i for i, o in enumerate(js["options"])}

        def values(pattern, variants):
            i = next((i for n, i in options.items() if re.search(pattern, n)), None)
            return list(dict.fromkeys(v["options"][i] for v in variants)) if i is not None else []

        size = r"talla|size|taille"
        image = js.get("featured_image")
        product = {
            "title": js["title"], "category": js.get("type") or None, "price": js["price_min"] / 100,
            "price_original": (js.get("compare_at_price_max") or 0) / 100 or None,
            "currency": currency.group(1) if currency else None, "available": js["available"],
            "colors": values(r"colou?r|couleur", js["variants"]), "sizes": values(size, js["variants"]),
            "sizes_available": values(size, [v for v in js["variants"] if v["available"]]),
            "skus": [v["sku"] for v in js["variants"]], "published_at": js.get("published_at"), "tags": js.get("tags") or [],
            "image": urljoin(url, image) if image else None, "images": [urljoin(url, i) for i in js.get("images") or [] if isinstance(i, str)],
            "description": " ".join(visible_lines(js.get("description") or "")),
        }
        read = Page(page, url)
        ref, category = read.fact("style_ref") or (read._named(names_for("style_ref")[1:]) or [None])[0], product["category"]
        product.update(composition=read.composition, origin=read.fact("origin"), style_ref=ref or _shared(product["skus"]), category=category or read.category)
        product.update(self.details(visible_lines(page), product))
        return product

    def details(self, lines, product):
        """Return only the fields the base reads wrong, such as composition, origin or style_ref. Wording differs per theme."""
        return {}

    def banners(self, url):
        page, final = self.fetch.resolve(urljoin(url, "/"))
        out, seen = [], set()
        for part in re.split(r'(?=<[^>]+\bid="shopify-section-)', page)[1:]:
            name = re.search(r'\bid="shopify-section-([^"]+)"', part).group(1).split("__", 1)[-1]
            if not re.search(r"announcement|banner|hero|slideshow", name):
                continue
            part = re.sub(r"<(script|style)\b[\s\S]*?</\1>", "", part)
            b = {"section": name, "text": " | ".join(dict.fromkeys(visible_lines(part)))[:500],
                 "links": list(dict.fromkeys(h for h in re.findall(r'href="([^"]+)"', part) if re.search(r"/(collections|pages|products|blogs)/", h)))[:8],
                 "images": list(dict.fromkeys(urljoin(final, html.unescape(s)) for s in re.findall(r'<img[^>]+src="([^"]+)"', part)))[:4]}
            sig = json.dumps([b["text"], b["links"]])
            if (b["text"] or b["images"]) and sig not in seen:
                seen.add(sig)
                out.append(b)
        return out
