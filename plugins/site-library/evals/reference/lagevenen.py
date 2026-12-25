"""Drafted from korenbond-lage-venen.example: correct only what the test shows wrong."""
from general import PageParser


class Parser(PageParser):
    FIELDS = {"choir": 0.8, "town": 0.8, "conductor": 0.8, "rehearsals": 0.8, "members": 0.8, "founded": 0.8}
    LINKS = r"/koren/[^/?#]+/"
    SELECT = {"town": "label: Plaats",
              "conductor": "label: Dirigent",
              "rehearsals": "label: Repetities",
              "members": "label: Aantal leden",
              "founded": "label: Opgericht in"}
