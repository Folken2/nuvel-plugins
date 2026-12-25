from general import PageParser


class Parser(PageParser):
    FIELDS = {"title": 0.8, "author": 0.8, "publisher": 0.8, "year": 0.8, "subject": 0.8, "shelfmark": 0.8, "copies": 0.8}
    ROWS = "li.registro"
    SELECT = {"subject": "before: h3.materia", "shelfmark": "p.signatura code", "copies": "label: Ejemplares"}
