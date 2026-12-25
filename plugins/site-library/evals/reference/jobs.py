import re
from html import unescape
from urllib.parse import urljoin


class Parser:
    FIELDS = {"title": 0.8, "company": 0.8, "location": 0.8, "contract": 0.8, "salary": 0.1, "closing_date": 0.8}

    def __init__(self, fetch):
        self.fetch = fetch

    def discover(self, url):
        out = []
        while url:
            page = unescape(self.fetch.get(url))
            out += [urljoin(url, x) for x in re.findall(r'result__link" href="([^"]+)"', page)]
            after = re.search(r'rel="next" href="([^"]+)"', page)
            url = urljoin(url, after.group(1)) if after else None
        return out

    def parse(self, url):
        page = unescape(self.fetch.get(url))
        facts = dict(re.findall(r"<dt>(.*?)</dt><dd>(.*?)</dd>", page))
        return {"title": re.search(r"<h1>(.*?)</h1>", page).group(1), "company": re.search(r'class="employer">(.*?)<', page).group(1), "location": facts["Location"],
                "contract": facts["Contract type"], "salary": facts.get("Salary"), "closing_date": facts["Apply by"]}
