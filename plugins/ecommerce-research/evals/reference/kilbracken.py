from general import PageParser


class Parser(PageParser):
    FIELDS = {"name": 0.7, "breed": 0.7, "sex": 0.7, "age": 0.7, "weight": 0.7, "centre": 0.7, "good_with_cats": 0.7, "status": 0.7}
    LINKS = r"/dogs/[^/?#]+"
    SELECT = {"status": "span.rounded-full"}
