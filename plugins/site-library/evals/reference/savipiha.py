"""Drafted from savipiha.example: correct only what the test shows wrong."""
import re
from general import PageParser


class Parser(PageParser):
    LISTS = ["/", "/kauppa/mukit.html", "/kauppa/kulhot.html", "/kauppa/lautaset.html", "/kauppa/maljakot.html", "/kauppa/kannut.html"]
    LINKS = r"/tuotteet/[^/?#]+"
    SELECT = {"colors": "label: Värit",
              "sizes": "label: Koot"}

    def fix(self, page, record):
        text = page.dom.one("body").text
        out = {}
        m = re.search(r"»\s*(\w+)", text)
        if m:
            out["category"] = m.group(1)
        m = re.search(r"Tuotenumero:\s*([A-Za-z0-9-]+)", text)
        if m:
            out["style_ref"] = m.group(1)
        return out
