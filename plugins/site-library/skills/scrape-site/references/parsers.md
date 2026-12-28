# Correcting a parser

A parser is one file, `scout-data/parsers/<site>.py`, with a class `Parser`. The drafted one inherits a reader that already looks in structured data, the page's JSON, labels ("Color: Blue"), tables and visible text. Correct what it gets wrong and leave the rest.

```python
from general import PageParser


class Parser(PageParser):
    LINKS = r"/product/[^/?#]+"            # path of a record's page
    SELECT = {"category": "json: family",  # where a field is
              "style_ref": ["label: Model", "span.sku", "img.main@alt"]}  # tries each in turn

    def fix(self, page, record):           # for what SELECT cannot say: return the fields to change
        return {"location": record["location"].split(",")[0]}
```

| Setting | Says |
|---|---|
| `FIELDS = {"company": .8}` | Columns of a site that isn't a store, and the share of records that must have each. Lower it for a column that is often empty |
| `LINKS`, `SITEMAPS`, `LISTS` | Which addresses are records; the sitemaps, or more list pages, that name them. `START = "/fr/shop"` when the sitemaps stand for a list deeper than the first level. Following pages are found by themselves |
| `ROWS = "div.card"`, `TABLE = ["Club", "City"]`, `ITEMS = True` | The list itself has everything: repeated blocks, the table with these headings, or JSON in a script. `ROWS = "h3"` is each such heading with what follows it. No request per record |
| `DATA = "/api/items?page={page}"`, `RECORD = "/api/items/{slug}"`, `ADDRESS = "/p/{slug}"` | The site's JSON: the list (`{page}` or `{offset}`), one record if the list lacks fields, and the address people see. `draft URL --data ADDRESS` sets these |
| `CENTS = True` | Prices in the site's JSON are in cents |
| `RENDER = True` | Run the page's JavaScript in Chrome first. Slow: prefer `DATA` |

`SELECT` places: `"css"`, `"css@attribute"`, `"label: Text"`, `"json: path.to[0].value"`, `"schema: offers.price"`, `"crumb: 1"` (counted from 0, or from the end with -1). In a `ROWS` parser they are relative to the row, and `"before: h3"` is the last such heading above it, for lists in groups.

`fix` gets a `page` with `.title`, `.lines` (clean text), `.facts` (label to value), `.data` (the page's JSON), `.schema` (the record's structured data; all of it is in `.schemas`), `.crumbs` (breadcrumb names, in order), `.dom.select("css")`, `.dom.one("css")`; elements have `.text` and `.get("attribute")`.

Shopify stores use `from shopify import ShopifyParser` and need code only for a field the base reads wrong: override `details(self, lines, product)` and return it.

Store fields: `title`, `category`, `price`, `price_original`, `currency`, `available`, `colors`, `sizes`, `style_ref` (the model code, so colors sold as separate products count as one style), `composition` (raw fabric text, outer fabric first), `origin`, `image`. `image` is the main photo's address, the largest the page offers; the crawl downloads it. `images`, a list, is the whole gallery, for `--gallery`; correct it in `fix` when it holds pictures of other records. Other sites get both with a column named `image`. The engine turns `composition` into percentages and counts a sale only when the original price is higher.

## From nothing

When no setting fits, write the class yourself: `discover(url)` returns every record's address, or `{"url": ..., "record": {...}}` when the list has it all, and raises if a page fails; `parse(url)` returns one record as a dict; `banners(url)` returns a list, may be empty. Add `FIELDS` if it isn't a store. `self.fetch` has `.get(url)`, `.resolve(url)` (text, final address) and `.render(url)` (after JavaScript).

Allowed imports: `re`, `json`, `html`, `math`, names from `urllib.parse`, `collections`, `datetime`, `itertools`, `from pages import Page, flat, money, number`, `from scout import visible_lines, fibres, ScoutError, HttpError`. No `open`, `getattr`, `.format()`, `match` statements, or setting attributes of anything but `self`. A refusal names the line; rewrite it.

## Mistakes that passed a test before

- The logo, or a "no photo" drawing, read as every record's `image`. The crawl says so when many share one.
- Lining read as the main fabric: every record had a value, and every one was wrong.
- A heading some pages lack. Anchor on the section around it.
- Gift cards and samples in a store's sitemap: leave them; comparisons map them out.
- Translated copies: a sitemap can list each record once per language. Read one.
- The first page of a list twice, as `/items` and `/items?page=1`, or a list of 25 that really has 24 more pages. Compare the total with what the site says.
