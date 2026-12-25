import re
from html import unescape
from urllib.parse import urljoin


class Parser:
    def __init__(self, fetch):
        self.fetch = fetch

    def discover(self, url):
        return re.findall(r"<loc>([^<]+\.html)</loc>", self.fetch.get(urljoin(url, "/1_de_0_sitemap.xml")))

    def parse(self, url):
        page = unescape(self.fetch.get(url))
        one = lambda rx: (re.search(rx, page, re.S) or [None, None])[1]
        old = one(r'class="regular-price">(.*?) €')
        return {
            "title": one(r'<h1 itemprop="name">(.*?)<'), "category": re.findall(r'<li itemprop="itemListElement" itemscope><span itemprop="name">(.*?)<', page)[-2],
            "style_ref": one(r'itemprop="sku">(.*?)<'), "image": one(r'itemprop="image" src="(.*?)"'), "price": float(one(r'itemprop="price" content="(.*?)"')),
            "price_original": float(old.replace(".", "").replace(",", ".")) if old else None, "currency": one(r'itemprop="priceCurrency" content="(.*?)"'),
            "available": "schema.org/InStock" in page, "colors": re.findall(r'class="sr-only">(.*?)<', page), "sizes": re.findall(r"<option>(.*?)<", page),
            "composition": one(r"<dt>Material</dt><dd>(.*?)</dd>"),
        }

    def banners(self, url):
        return []
