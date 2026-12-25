"""Drafted from fjordmaske.example: correct only what the test shows wrong."""
from general import PageParser


class Parser(PageParser):
    LINKS = r"/vare/[^/?#]+"
    SELECT = {"style_ref": "p.text-xs.text-slate-500"}

    def fix(self, page, record):
        ref = record.get("style_ref")
        if ref:
            return {"style_ref": ref.replace("Art.nr. ", "")}
        return {}
