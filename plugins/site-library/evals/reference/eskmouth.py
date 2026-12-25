"""Lost-property list: one block per day (h2.day) in the main column; each entry is a div.find with item, line and depot in p.find-meta, a reference and a status."""
import re
import html as htmllib
from urllib.parse import urljoin
from general import PageParser


class Parser(PageParser):
    FIELDS = {"reference": 0.8, "item": 0.8, "line": 0.8, "depot": 0.8, "date_found": 0.8, "status": 0.8}
    def discover(self, url):
        # The first list page links to two older pages; the last one has no further link.
        pages = [url]
        if url.rstrip("/").endswith("/lost-property"):
            pages = [url, urljoin(url, "/lost-property/2"), urljoin(url, "/lost-property/3")]
        out = []
        seen = set()
        for page_url in pages:
            for rec in self.read_page(page_url):
                if rec["url"] not in seen:
                    seen.add(rec["url"])
                    out.append(rec)
        return out

    def read_page(self, url):
        text, final = self.fetch.resolve(url)
        main = text.split('<div class="side"', 1)[0]
        pieces = re.compile(r'<h2 class="day">(.*?)</h2>|<div class="find[^"]*">(.*?)</div>', re.S)
        date = ""
        records = []
        for m in pieces.finditer(main):
            if m.group(1) is not None:
                date = htmllib.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
                continue
            block = m.group(2)
            ref = re.search(r'class="find-ref">(.*?)</p>', block, re.S)
            item = re.search(r'class="find-what">(.*?)</p>', block, re.S)
            meta = re.search(r'class="find-meta">(.*?)</p>', block, re.S)
            tag = re.search(r'class="tag[^"]*">(.*?)</span>', block, re.S)
            bolds = re.findall(r'<b[^>]*>(.*?)</b>', meta.group(1), re.S) if meta else []
            clean = lambda s: htmllib.unescape(re.sub(r"<[^>]+>", "", s)).strip()
            code = clean(ref.group(1)).replace("Ref.", "").strip() if ref else ""
            if not code:
                continue
            records.append({"url": url + "#" + code.lower().replace(" ", "-"),
                            "record": {"reference": code,
                                       "item": clean(item.group(1)) if item else "",
                                       "line": clean(bolds[0]) if len(bolds) > 0 else "",
                                       "depot": clean(bolds[1]) if len(bolds) > 1 else "",
                                       "date_found": date,
                                       "status": clean(tag.group(1)) if tag else ""}})
        return records
