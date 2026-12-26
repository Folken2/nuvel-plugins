from general import PageParser


class Parser(PageParser):
    LINKS = r"/(?!tricotaje\.html)[a-z0-9-]+\.html"
    SELECT = {"category": "crumb: 1",
              "style_ref": "label: Cod produs",
              "composition": "label: Compoziție",
              "origin": "label: Țara de origine"}
