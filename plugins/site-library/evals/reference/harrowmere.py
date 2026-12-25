"""Drafted from harrowmere-college.example: correct only what the test shows wrong."""
from general import PageParser


class Parser(PageParser):
    FIELDS = {"name": 0.8, "role": 0.8, "department": 0.8, "office": 0.8, "phone": 0.8}
    LISTS = ["/people/botany", "/people/economics", "/people/fine-art", "/people/history", "/people/mathematics", "/people/music"]
    LINKS = r"/people/(?:botany|economics|fine-art|history|mathematics|music)/[^/?#]+"
    SELECT = {"role": "span.p-job-title",
              "department": "span.p-org",
              "office": "span.p-locality"}
