"""Board game pages: author is the 'von ...' line under the title, status is the
'Zurzeit:' line, and the facts are the list items inside the entry content
(players, duration, age, year). The 'Ähnliche Spiele' list is not read."""
import re
from general import PageParser


class Parser(PageParser):
    FIELDS = {"game": 0.8, "author": 0.8, "players": 0.8, "duration": 0.8, "age": 0.8, "year": 0.8, "status": 0.8}
    LINKS = r"/spiele/[^/?#]+/"

    def fix(self, page, record):
        out = {}
        for el in page.dom.select("p.has-small-font-size"):
            text = el.text.strip()
            if text.startswith("von "):
                out["author"] = text[4:].strip()
                break
        for el in page.dom.select("p.leihstatus"):
            text = el.text.strip()
            if text.startswith("Zurzeit:"):
                out["status"] = text[len("Zurzeit:"):].strip()
                break
        for el in page.dom.select(".entry-content li"):
            text = el.text.strip()
            if re.match(r"^\d{4}$", text):
                out["year"] = text
            elif re.match(r"^\d{1,2}(\s*[–-]\s*\d{1,2})?$", text):
                out["players"] = text
            elif "Minute" in text:
                out["duration"] = text
            elif text.startswith("ab ") and "Jahr" in text:
                out["age"] = text
        return out
