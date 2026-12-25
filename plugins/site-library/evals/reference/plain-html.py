import re
from html import unescape
from urllib.parse import urljoin


def number(text):
    return float(re.sub(r"[^\d,]", "", text).replace(",", ".")) if text else None


class Parser:
    def __init__(self, fetch):
        self.fetch = fetch

    def discover(self, url):
        out = []
        while url:
            page = self.fetch.get(url)
            out += [urljoin(url, x) for x in re.findall(r'<div class="carte"><a href="([^"]+)"', page)]
            after = re.search(r'rel="next" href="([^"]+)"', page)
            url = urljoin(url, after.group(1)) if after else None
        return out

    def parse(self, url):
        page = unescape(re.search(r'<nav class="fil">.*?(?=<div class="aussi">)', self.fetch.get(url), re.S).group())
        one = lambda rx: (re.search(rx, page, re.S) or [None, None])[1]
        live = "Épuisé" not in page
        return {
            "title": one(r"<h1>(.*?)</h1>"), "category": one(r'href="/boutique">(.*?)</a>'), "style_ref": one(r"Réf\. modèle : (.*?)<"),
            "image": urljoin(url, one(r'class="photo" src="(.*?)"')), "price": number(one(r"<b>(.*?)</b>")), "price_original": number(one(r'<s class="barre">(.*?)</s>')),
            "currency": "EUR", "available": live, "colors": [one(r"Coloris : (.*?)<")], "sizes": re.findall(r"<option[^>]*>(.*?)</option>", page),
            "composition": one(r"<h2>Matière</h2><p>Tissu principal : (.*?)</p>"),  # the engine doesn't know this label
        }

    def banners(self, url):
        return []
