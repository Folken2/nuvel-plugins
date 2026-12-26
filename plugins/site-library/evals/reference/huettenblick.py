from general import PageParser


class Parser(PageParser):
    FIELDS = {"hut": 0.7, "canton": 0.7, "altitude": 0.7, "beds": 0.7, "season": 0.7, "warden": 0.7, "phone": 0.7}
    LINKS = r"/huette/[^/?#]+/"
    SELECT = {"canton": "label: Kanton", "altitude": "label: Höhe", "beds": "label: Schlafplätze", "season": "label: Bewartet",
              "warden": "label: Hüttenwart/in", "phone": "label: Telefon"}
