"""Drafted from airwaves-register.example: correct only what the test shows wrong."""
import re
from general import PageParser


class Parser(PageParser):
    FIELDS = {"station": 0.8, "county": 0.8, "frequency": 0.8, "on_air_since": 0.8, "language": 0.8, "phone": 0.8}
    ROWS = 'ul.station-list > li'
    SELECT = {"station": "h3", "county": "before: h2", "frequency": "span.freq"}

    def fix(self, page, record):
        out = {}
        text = " ".join(str(v) for v in record.values() if v is not None)
        m = re.search(r"^\s*(\d{4})", str(record.get("on_air_since") or ""))
        if m:
            out["on_air_since"] = m.group(1)
        m = re.search(r"Broadcasts in ([A-Za-z]+(?: and [A-Za-z]+)?)", text)
        if m:
            out["language"] = m.group(1)
        m = re.search(r"(\d{3} \d{4})", text)
        if m:
            out["phone"] = m.group(1)
        return out
