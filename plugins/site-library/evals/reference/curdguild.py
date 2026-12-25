"""Drafted from curdguild.example: correct only what the test shows wrong."""
import re
from general import PageParser


class Parser(PageParser):
    FIELDS = {"cheese": 0.8, "region": 0.8, "milk": 0.8, "aged": 0.5, "maker": 0.8}
    ROWS = 'ul.cheeses > li'
    SELECT = {"region": "before: h2", "aged": "p", "maker": "p.by"}

    def fix(self, page, record):
        out = {}
        if record.get("aged"):
            m = re.search(r"aged\s+(.+)$", record["aged"])
            out["aged"] = m.group(1).strip() if m else ""
        if record.get("maker"):
            out["maker"] = re.sub(r"^Made by\s+", "", record["maker"]).strip()
        return out
