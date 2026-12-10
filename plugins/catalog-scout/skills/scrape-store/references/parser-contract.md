# Parser contract

A parser is one file, `scout-data/parsers/<site>.py`, with a class `Parser(fetch)`. Use only `self.fetch.get(url)`, which returns text, or `self.fetch.resolve(url)`, which returns `(text, final_url)`.

The engine refuses a parser that tries anything else. Allowed imports, at the top of the file: `re`, `json`, `html`, `math`, names from `urllib.parse`, `collections`, `datetime` and `itertools`, plus `from shopify import ShopifyParser` and `from scout import visible_lines, fibres, ScoutError, HttpError`. No `open`, `getattr`, `.format()` (use f-strings), `match` statements, assignments to attributes of anything but `self`, or double-underscore attributes other than `__init__`. A refusal names the line; rewrite that line rather than looking for a way around it.

| Method | Returns |
|---|---|
| `discover(url)` | Every product URL, following pagination until a page adds nothing new. Must raise if a page fails, so a partial catalog never looks complete. |
| `parse(url)` | One product as a dict |
| `banners(url)` | List of `{section, text, links, images}` from the home page |

Product fields:

| Field | Notes |
|---|---|
| `title`, `category`, `style_ref`, `image` | `style_ref` is the model code, so colors sold as separate products count as one style |
| `price`, `price_original`, `currency` | Numbers. The engine only counts a sale when original is above price |
| `available`, `colors`, `sizes`, `sizes_available`, `skus` | |
| `composition` | Raw fabric text, outer fabric first. The engine turns it into percentages |
| `origin`, `published_at`, `tags`, `description` | None or empty when not published |

## Shopify stores

Subclass the base and write only `details`, which reads fabric, origin and model code from the visible lines of the page.

```python
from shopify import ShopifyParser


class Parser(ShopifyParser):
    def details(self, lines, product):
        return {"composition": None, "origin": None, "style_ref": None}
```

## Other stores

Look for data in this order: JSON-LD (`application/ld+json`), JSON embedded in scripts, then HTML. Prefer the sitemap over pagination for finding products. `from scout import visible_lines` gives the page as clean text lines.
