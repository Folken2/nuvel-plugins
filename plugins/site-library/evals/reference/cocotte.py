"""Recipes on cocotte-de-lise.example: details sit in the ul.infos list and the byline."""
import re
from general import PageParser


class Parser(PageParser):
    FIELDS = {"recipe": 0.8, "course": 0.8, "author": 0.8, "preparation_time": 0.8, "cooking_time": 0.8, "servings": 0.8, "difficulty": 0.8}
    LINKS = r"/recette/[^/?#]+/"

    def fix(self, page, record):
        out = {}
        for li in page.dom.select("ul.infos li"):
            t = li.text.strip()
            if t.startswith("Préparation"):
                out["preparation_time"] = t[len("Préparation"):].strip()
            elif t.startswith("Cuisson"):
                out["cooking_time"] = t[len("Cuisson"):].strip()
            elif t.startswith("Pour "):
                out["servings"] = t[len("Pour "):].strip()
        for a in page.dom.select("p.byline a"):
            out["course"] = a.text.strip()
            break
        byline = page.dom.one("p.byline")
        if byline is not None:
            m = re.search(r"Une recette de (.+?) ,", byline.text)
            if m:
                out["author"] = m.group(1).strip()
        return out
