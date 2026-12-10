"""Base parser for Shopify stores. A site parser subclasses it and overrides `details`."""
from __future__ import annotations

import html, json, re
from urllib.parse import urljoin, urlsplit

from scout import Frozen, ScoutError, visible_lines


class ShopifyParser(metaclass=Frozen):
    MAX_PAGES = 500

    def __init__(self, fetch):
        self.fetch = fetch

    def discover(self, url):
        """A /collections/ address crawls that collection; any other address crawls the whole store."""
        if "/collections/" in urlsplit(url).path:
            return self._collection(url)
        return self._sitemap(url)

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
        js = json.loads(self.fetch.get(url + ".js"))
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
            "image": urljoin(url, image) if image else None,
            "description": " ".join(visible_lines(js.get("description") or "")),
        }
        product.update(self.details(visible_lines(page), product))
        return product

    def details(self, lines, product):
        """Return composition, origin and style_ref. Wording differs per theme, so each site overrides this."""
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
