import json
import re
from html import unescape
from urllib.parse import urljoin


class Parser:
    def __init__(self, fetch):
        self.fetch = fetch

    def discover(self, url):
        out = []
        while url:
            page = self.fetch.get(url)
            out += [urljoin(url, x) for x in re.findall(r'class="tile" href="([^"]+)"', page)]
            after = re.search(r'data-next="([^"]+)"', page)
            url = urljoin(url, after.group(1)) if after else None
        return out

    def parse(self, url):
        p = json.loads(unescape(re.search(r"data-product='([^']+)'", self.fetch.get(url)).group(1)))
        return {"title": p["title"], "category": p["group"], "style_ref": p["sku"], "image": urljoin(url, p["photo"]), "price": p["amount"], "price_original": p["rrp"],
                "currency": p["cur"], "available": p["sellable"], "colors": p["shades"], "sizes": p["volumes"], "composition": None}

    def banners(self, url):
        return []
