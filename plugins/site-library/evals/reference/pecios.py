"""Drafted from pecios-del-sur.example: correct only what the test shows wrong."""
from general import PageParser


class Parser(PageParser):
    FIELDS = {"ship": 0.8, "zone": 0.8, "type": 0.8, "year_sunk": 0.8, "maximum_depth": 0.8, "length": 0.8, "cause": 0.8}
    LISTS = ["/zonas/bahia-honda", "/zonas/cabo-ceniza", "/zonas/golfo-de-arenas", "/zonas/islas-cormoran"]
    LINKS = r"/pecio/[^/?#]+"
    SELECT = {"zone": "label: Zona", "type": "label: Tipo de barco", "year_sunk": "label: Año del hundimiento", "maximum_depth": "label: Profundidad máxima", "length": "label: Eslora", "cause": "label: Causa"}
