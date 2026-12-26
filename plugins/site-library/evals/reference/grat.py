from general import PageParser


class Parser(PageParser):
    LINKS = r"/p/[^/?#]+"
    SITEMAPS = ["/sitemap.xml"]
    SELECT = {"style_ref": "json: key"}
