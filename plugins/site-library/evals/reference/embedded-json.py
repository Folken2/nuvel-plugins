import json
import re
from urllib.parse import urljoin


class Parser:
    def __init__(self, fetch):
        self.fetch = fetch

    def props(self, url):
        page = self.fetch.get(url)
        return json.loads(re.search(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S).group(1))["props"]["pageProps"]

    def discover(self, url):
        out, n = [], 1
        while True:
            part = self.props(urljoin(url, f"/catalogo?pagina={n}"))["products"]
            if not part:
                return out
            out += [urljoin(url, x["href"]) for x in part]
            n += 1

    def parse(self, url):
        p = self.props(url)["product"]
        cost, sold = p["pricing"], [v for v in p["variants"] if v["stock"]]
        return {
            "title": p["name"], "category": p["taxonomy"][-1], "style_ref": p["modelCode"], "image": p["gallery"][0]["src"],
            "price": (cost["saleAmount"] or cost["listAmount"]) / 100, "price_original": cost["listAmount"] / 100, "currency": cost["currency"],
            "available": bool(sold), "colors": sorted({v["colour"] for v in p["variants"]}), "sizes": sorted({v["size"] for v in p["variants"]}),
            "composition": [a["text"] for a in p["attributes"] if a["key"] == "materiali"][0],
        }

    def banners(self, url):
        return []
