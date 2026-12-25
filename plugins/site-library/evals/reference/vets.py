from general import PageParser


class Parser(PageParser):
    FIELDS = {"name": 0.8, "street": 0.8, "town": 0.8, "county": 0.8, "postcode": 0.8, "phone": 0.8, "lead_vet": 0.8}
    LISTS = ["/county/eastmarch", "/county/northwold", "/county/southmere", "/county/westfold"]
    LINKS = r"/practice/[^/?#]+"

    def fix(self, page, record):
        lines = [x.strip() for x in page.dom.one("address").children if isinstance(x, str)]
        record["street"], record["town"], record["county"], record["postcode"] = lines
        return record
