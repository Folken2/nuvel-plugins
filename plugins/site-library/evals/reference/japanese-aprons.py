import re

from general import PageParser


class Parser(PageParser):
    LISTS = ["/list"]
    LINKS = r"/item/[^/?#]+"

    def fix(self, page, record):
        trail = page.dom.one("#pankuzu").text
        return {"category": re.split(r"\s*＞\s*", trail)[-2]}
