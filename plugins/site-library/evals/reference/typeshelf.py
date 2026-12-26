"""Drafted from typeshelf.example: correct only what the test shows wrong."""
from general import PageParser


class Parser(PageParser):
    FIELDS = {"name": 0.8, "designer": 0.8, "category": 0.8, "styles": 0.8, "licence": 0.8, "released": 0.8}
    LISTS = ["/browse/b", "/browse/c", "/browse/d", "/browse/e", "/browse/f", "/browse/g", "/browse/h", "/browse/i", "/browse/k", "/browse/l", "/browse/m"]
    LINKS = r"/typefaces/[^/?#]+"
    SELECT = {"designer": "label: Designed by",
              "category": "label: Classification",
              "styles": "main.mx-auto.max-w-5xl > div.flex.items-end > span.rounded-full.bg-zinc-100"}
