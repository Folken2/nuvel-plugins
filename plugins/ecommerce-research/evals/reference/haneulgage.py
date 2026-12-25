"""Drafted from haneulgage.example: correct only what the test shows wrong."""
from general import PageParser


class Parser(PageParser):
    LINKS = r"/shop/goods/[^/?#]+"
    SELECT = {"title": "h2", "style_ref": "label: 품번"}

    def fix(self, page, record):
        out = {}
        lines = page.lines
        for i in range(len(lines) - 3):
            if lines[i] == "홈" and lines[i + 3] == "기본 정보":
                out["category"] = lines[i + 1]
        return out
