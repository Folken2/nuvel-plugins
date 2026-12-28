# The dashboard of one site

`../../scripts/scout.py` is relative to the skill's folder. To set two stores side by side, use compare-stores instead.

## Build

The page needs Pillow, once: `python3 -m venv scout-data/.venv && scout-data/.venv/bin/pip install pillow`. Then:

```
scout-data/.venv/bin/python3 ../../scripts/scout.py dashboard URL --lang es
```

It writes `scout-data/dashboards/<site>/`, with a title, figures and sections taken from the records, so it is complete without anything else. The photos are the ones the crawl downloaded; after `--gallery`, each record shows all of its own. Read the output: `without_photo` says which are missing and why.

Three optional files make it better. Keep them, and pass them again on every rebuild:

- `--brand scout-data/brand-<site>.json`: the look of the site itself. Read its home page for the fonts and colors, and download its logo (SVG or PNG, dark on a clear or white ground). The format is in the compare-stores skill, step 3; here only `own` counts, not `rival`. Without it the page is neutral black and white.
- `--findings scout-data/findings-<site>.json`: `{"names": {"shop.com": "Shop"}, "title": "...", "lead": "...", "points": [{"h": "...", "p": "...", "cta": "See them", "go": {"tab": "precio", "cat": "Coats"}}]}`. All optional. Write it when the user asked a question the data answers: the title is then the answer, under 80 characters, and each point a claim with its numbers. `tab` is `precio`, `color`, `tejido`, `campanas` or `productos`. Check every number against the records. `banners` says what a home page image without text shows, after looking at it, or `null` to leave it out: `{"shop.com": {"section_id": "..."}}`.
- `--mapping scout-data/mapping-<site>.json`: for a store whose names are untidy: `{"category": {"Jersei": "Jerseys"}, "color": {"AVENA": "Beige"}, "color_css": {"Beige": "#d8c3a0"}}`. `no_color_swatch` in the output lists the colors shown without a swatch.

`--lang` is `es` or `en`: the user's language, or the nearer of the two.

## Publish

1. Open it once first, on every tab: `python3 -m http.server -d scout-data/dashboards/<site>`.
2. Publish the whole folder with the artifact tool that takes files from disk. It is private; the user can share it.
3. Save `{"<start URL>": {"slug": "...", "url": "..."}}` in `scout-data/artifact.json`, beside what is there. When the start URL is in it already, republish that artifact, so its link stays the same, and remove the `sheet-*` and `banner-*` files that no longer exist.

No artifact tool: give the user the folder. It opens through a web server, as in step 1, not by double-clicking `index.html`.

Never edit the built page: the next build replaces it. The template is `../../templates/page.html`. To answer later questions about it, read its `data.json`.
