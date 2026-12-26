import re

from shopify import ShopifyParser


class Parser(ShopifyParser):
    def details(self, lines, product):
        model = [m.group(1) for m in (re.match(r"(?:Modelo|Référence) (\S+)$", x) for x in lines) if m]
        fabric = [x for x in lines if re.search(r"\d+%", x) and not re.search(r"envíos|remboursés", x)]
        return {"composition": fabric[0] if fabric else None, "style_ref": model[0] if model else None}
