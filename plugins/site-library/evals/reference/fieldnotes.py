import re

from general import PageParser


class Parser(PageParser):
    FIELDS = {"session": 0.8, "speaker": 0.8, "day": 0.8, "start_time": 0.8, "room": 0.8, "track": 0.8}
    ROWS = "article.talk"
    LISTS = ["/programme/day-2", "/programme/day-3"]
    SELECT = {"speaker": ".talk__by", "day": "before: h2", "start_time": "before: h3", "track": ".pill"}

    def fix(self, page, record):
        record["speaker"] = re.sub(r"^with ", "", record["speaker"] or "")
        return record
