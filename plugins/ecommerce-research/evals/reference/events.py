import json
import re
from html import unescape
from urllib.parse import urljoin


class Parser:
    FIELDS = {"name": 0.8, "date": 0.8, "venue": 0.8, "price": 0.8, "status": 0.8}

    def __init__(self, fetch):
        self.fetch = fetch

    def discover(self, url):
        out = []
        while url:
            page = unescape(self.fetch.get(url))
            out += [urljoin(url, x) for x in re.findall(r'<article><a href="([^"]+)"', page)]
            after = re.search(r'siguiente" href="([^"]+)"', page)
            url = urljoin(url, after.group(1)) if after else None
        return out

    def parse(self, url):
        p = json.loads(re.search(r"ld\+json\">(.*?)</script>", self.fetch.get(url), re.S).group(1))
        return {"name": p["name"], "date": p["startDate"][:10], "venue": p["location"]["name"], "price": float(p["offers"]["price"]),
                "status": "sold out" if "SoldOut" in p["offers"]["availability"] else "on sale"}
