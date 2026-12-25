from general import PageParser


class Parser(PageParser):
    FIELDS = {"name": 0.8, "coast": 0.8, "height": 0.8, "first_lit": 0.8, "light": 0.8, "range": 0.8}
    ROWS = "h3"
    LISTS = ["/lights/east-and-south/", "/lights/west/"]
    SELECT = {"coast": "before: h2"}
