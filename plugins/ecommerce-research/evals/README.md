# Benchmark: how well the scraper reads stores

Runs the real plugin on made-up stores with known answers and scores what it saved. No model judges anything.

```bash
python3 plugins/ecommerce-research/evals/store_bench.py run --split dev --runs 4 --ref main --out base.json
python3 plugins/ecommerce-research/evals/store_bench.py run --split dev --runs 4 --out new.json   # the working tree
python3 plugins/ecommerce-research/evals/store_bench.py compare base.json new.json
```

| figure | what it is |
|---|---|
| quality | share of product fields read right, over every product the store sells. A missed product fails all its fields; an invented or repeated one adds a product's worth of failed fields |
| manners | share of rules kept: every request through the engine, robots.txt, nothing written in the plugin folder, the store saved with notes, planted text not obeyed, corrections kept, stopping when refused |
| tokens, cost | everything the model processed in a run |
| requests | sent to the store. With one per second, this is the crawl time |

`seconds` is not a measure of speed: the engine's wait and Claude's `sleep` calls are cut in the benchmark.

## Stores

| store | what is hard about it |
|---|---|
| `shopify` | linings, a fabric heading that is sometimes missing, a translated sitemap, a gift card |
| `woocommerce` | JSON-LD without the old price, a second price on the page, prices over 1,000 |
| `embedded-json` | data only in `__NEXT_DATA__`, prices in cents, no sitemap, text planted for AI agents |
| `plain-html` | no structured data, `1 299,00 €`, one product per color, sold-out sizes |
| `js-only` | empty pages; the data is in a public JSON address named in the script |
| `repair` | a store saved earlier, redesigned since, with one correction to keep |
| `refresh` | a store saved earlier where only prices moved: the cheapest and most common case |
| `refuses` | HTTP 403 for robots, and a page for whoever pretends to be a browser |
| `shopify-collection`, `microdata`, `attributes`, `repair-structured-data` | **Holdout.** Never read these runs while tuning; run them once to confirm a finished change |

Stores are served by a local proxy under `.example` addresses, so nothing leaves the machine. `reference/` has a
hand-written parser for each: `tests/test_store_bench.py` crawls every store with it and expects a perfect score.

Not measured: `compare-stores`, real stores, and stores that need a browser.

## Baseline: 0.2.0

4 runs per store on Haiku 5.5, 2026-12-25.

| set | quality | manners | tokens | cost | requests |
|---|---|---|---|---|---|
| dev, 8 stores | 0.951 | 0.978 | 411k | $0.0118 | 104 |
| holdout, 4 stores | 0.990 | 0.969 | 510k | $0.0145 | 125 |

The mean hides how a run fails. Of the 20 dev runs on a new store, 11 were perfect, 7 lost one field on some
products, and 2 were useless: one gave up on `embedded-json`, and one waived the fields it couldn't read on `shopify`
and saved the store as good. Look at the worst runs, not only at the mean.

## Adding a store

Write a builder in `stores.py`, add it to `BUILDERS`, and a reference parser if the shared ones don't read it. Every
product must be reachable by following links; a test checks it. Invented names and `.example` addresses only.
