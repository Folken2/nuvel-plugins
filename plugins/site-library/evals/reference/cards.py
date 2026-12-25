import re
from html import unescape
from urllib.parse import urljoin


class Parser:
    FIELDS = {"name": 0.8, "code": 0.8, "finish": 0.8, "coverage": 0.8}

    def __init__(self, fetch):
        self.fetch = fetch

    def discover(self, url):
        out, start = [], url
        while url:
            page = unescape(self.fetch.get(url))
            for row in re.findall(r'swatch__name">(.*?)</h3><span class="swatch__code">(.*?)</span><ul><li>Finish: (.*?)</li><li>Coverage: (.*?)</li>', page):
                out.append({"url": f"{start}#{row[0]}", "record": dict(zip(self.FIELDS, row))})
            after = re.search(r'class="more" href="([^"]+)"', page)
            url = urljoin(url, after.group(1)) if after else None
        return out
