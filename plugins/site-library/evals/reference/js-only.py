import json
from urllib.parse import urljoin


class Parser:
    def __init__(self, fetch):
        self.fetch = fetch

    def discover(self, url):
        out, n = [], 1
        while True:
            part = json.loads(self.fetch.get(urljoin(url, f"/api/v2/products?page={n}&limit=20")))["items"]
            if not part:
                return out
            out += [urljoin(url, f"/p/{x['slug']}") for x in part]
            n += 1

    def parse(self, url):
        p = json.loads(self.fetch.get(urljoin(url, "/api/v2/products/" + url.rsplit("/", 1)[1])))
        was = p["price"]["was"]
        return {"title": p["name"], "category": p["family"], "style_ref": p["model"], "image": p["media"][0], "price": float(p["price"]["now"]),
                "price_original": float(was) if was else None, "currency": p["currency"], "available": p["in_stock"], "colors": p["finishes"], "sizes": [],
                "composition": None}

    def banners(self, url):
        return []
