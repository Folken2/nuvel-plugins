from general import PageParser


class Parser(PageParser):
    FIELDS = {"course": 0.7, "teacher": 0.7, "start_date": 0.7, "time": 0.7, "fee": 0.7, "room": 0.7, "level": 0.7, "places": 0.7}
    LINKS = r"/curs/[^/?#]+"
    SELECT = {"teacher": "label: Docent", "start_date": "label: Data d'inici", "time": "label: Hora", "fee": "label: Preu", "room": "label: Espai",
              "level": "label: Nivell", "places": "label: Places"}
