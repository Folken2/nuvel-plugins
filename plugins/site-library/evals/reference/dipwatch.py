"""Drafted from dipwatch.example: correct only what the test shows wrong."""
from general import PageParser


class Parser(PageParser):
    FIELDS = {"name": 0.8, "county": 0.8, "water_quality": 0.8, "temperature": 0.8, "lifeguard": 0.8}
    LISTS = ["/east/", "/west/", "/north/"]
    ROWS = 'details.spot'
    SELECT = {"name": "summary",
              "county": "before: h2",
              "water_quality": "mark.q",
              "temperature": "span",
              "lifeguard": "label: Lifeguard"}

    def fix(self, page, record):
        name = record["name"]
        quality = record["water_quality"]
        if quality and name.endswith(" " + quality):
            name = name[: len(name) - len(quality) - 1]
        return {"name": name}
