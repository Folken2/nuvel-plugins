from general import PageParser


class Parser(PageParser):
    FIELDS = {"market": 0.7, "county": 0.7, "day": 0.7, "hours": 0.7, "venue": 0.7, "stalls": 0.7, "parking": 0.7}
    ROWS = "div.market"
    SELECT = {"market": "h3", "county": "before: h2", "hours": "span.time"}
