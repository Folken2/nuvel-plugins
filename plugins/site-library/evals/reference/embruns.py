from general import PageParser
import re


class Parser(PageParser):
    FIELDS = {"title": 0.8, "director": 0.8, "country": 0.8, "year": 0.8, "length": 0.8, "award": 0.05}
    LINKS = r"/film/[^/?#]+"
    LISTS = ["/films/lettre/a", "/films/lettre/b", "/films/lettre/c", "/films/lettre/d", "/films/lettre/e", "/films/lettre/f", "/films/lettre/g", "/films/lettre/h", "/films/lettre/l", "/films/lettre/m", "/films/lettre/n", "/films/lettre/p", "/films/lettre/q", "/films/lettre/r", "/films/lettre/s", "/films/lettre/t", "/films/lettre/u"]
    SELECT = {"title": "main.film > h1", "award": "p.palme"}

    def fix(self, page, record):
        main = page.dom.one("main.film").text
        director = page.dom.one("p.de").text.replace("Un film de", "").strip()
        rest = main.split(page.dom.one("p.de").text, 1)[1]
        m = re.search(r"^\s*(.+?)\s+(\d{4})\s+(\d+)\s*min", rest)
        out = {"director": director}
        if m:
            out["country"] = m.group(1).strip()
            out["year"] = m.group(2)
            out["length"] = m.group(3) + " min"
        award = record.get("award") or ""
        out["award"] = award.replace("★", "").strip()
        return out
