"""Drafted from wikivalsorda.example: correct only what the test shows wrong."""
from general import PageParser


class Parser(PageParser):
    FIELDS = {"name": 0.8, "river": 0.8, "year_built": 0.8, "length": 0.8, "material": 0.8}
    LISTS = ["/index.php?title=Categoria:Ponti_della_Valsorda&pagefrom=Ponte_Morto"]
    LINKS = r"/wiki/Ponte_[^/?#]+"
    SELECT = {"river": "label: Attraversa",
              "year_built": "label: Anno di costruzione",
              "length": "label: Lunghezza",
              "material": "label: Materiale"}
