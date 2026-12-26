import re

from general import PageParser


class Parser(PageParser):
    FIELDS = {"name": 1, "country": 1, "year": 1, "class": 1, "mass": .8}
    ROWS = "div.ln"  # switches on row reading; _rows below does the reading

    def _rows(self, page):
        out, country = [], None
        for el in page.dom.select("h2.land, div.ln"):
            classes = (el.get("class") or "").split()
            if "land" in classes:
                country = el.text.strip()
                continue
            if "ln" not in classes or "hd" in classes:
                continue
            text = re.sub(r"\s+", " ", el.text or "").strip()
            m = re.match(r"^(.+?)\s+(\d{4})\s+(.+?)(?:\s+([\d.,]+\s*(?:g|kg|t)))?$", text)
            if not m:
                continue
            out.append({"name": m.group(1), "country": country, "year": m.group(2),
                        "class": m.group(3), "mass": m.group(4)})
        return out
