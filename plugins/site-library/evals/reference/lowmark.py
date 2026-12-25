"""Drafted from lowmark-trials.example: correct only what the test shows wrong."""
from general import PageParser


class Parser(PageParser):
    FIELDS = {"title": 0.8, "condition": 0.8, "phase": 0.8, "status": 0.8, "participants": 0.8, "sponsor": 0.8, "start_date": 0.8}
    LINKS = r"/studies/[^/?#]+"
    SELECT = {"status": ["span.tag"]}
