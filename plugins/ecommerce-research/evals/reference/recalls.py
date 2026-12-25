"""Drafted from recall-notices.example: correct only what the test shows wrong."""
import re
from general import PageParser


class Parser(PageParser):
    FIELDS = {"product": 0.8, "notice_number": 0.8, "maker": 0.8, "hazard": 0.8, "date": 0.8, "units_sold": 0.8}
    LINKS = r"/notices/[^/?#]+"

    def fix(self, page, record):
        text = " ".join(page.lines)
        m = re.search(r"About ([\d,]+) units were sold", text)
        return {"units_sold": m.group(1).replace(",", "") if m else None}
