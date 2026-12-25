import re
from html import unescape
from urllib.parse import urljoin


class Parser:
    FIELDS = {"club": 0.8, "city": 0.8, "founded": 0.8, "members": 0.8, "division": 0.8}

    def __init__(self, fetch):
        self.fetch = fetch

    def discover(self, url):
        out, start = [], url
        while url:
            page = unescape(self.fetch.get(url))
            for row in re.findall(r'<tr><td>([^<]*)</td><td>([^<]*)</td><td>([^<]*)</td><td>([^<]*)</td><td>([^<]*)</td></tr>', page):
                out.append({"url": f"{start}#{row[0]}", "record": dict(zip(self.FIELDS, row))})
            after = re.search(r'href="([^"]+)">Older', page)
            url = urljoin(url, after.group(1)) if after else None
        return out
