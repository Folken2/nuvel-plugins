"""Tribunal decisions on tenancy-tribunal-ardmore.example: labelled fields per decision page."""
from general import PageParser


class Parser(PageParser):
    FIELDS = {"case": 0.8, "reference": 0.8, "decision_date": 0.8, "judge": 0.8, "outcome": 0.8, "award": 0.3}
    LINKS = r"/decisions/[^/?#]+"
    SELECT = {"case": "h1.page-title",
              "reference": "div.field--name-field-reference div.field__item",
              "decision_date": "div.field--name-field-decided div.field__item",
              "award": "div.field--name-field-award div.field__item"}
