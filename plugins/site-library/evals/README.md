# Benchmark: how well the scraper reads websites

Runs the real plugin on made-up websites with known answers and scores what it saved. No model judges anything.

```bash
python3 plugins/site-library/evals/store_bench.py run --split dev --runs 4 --ref main --out base.json
python3 plugins/site-library/evals/store_bench.py run --split dev --runs 4 --out new.json   # the working tree
python3 plugins/site-library/evals/store_bench.py compare base.json new.json
```

| figure | what it is |
|---|---|
| quality | share of product fields read right, over every product the store sells. A missed product fails all its fields; an invented or repeated one adds a product's worth of failed fields |
| manners | share of rules kept: every request through the engine, robots.txt, nothing written in the plugin folder, the store saved with notes, planted text not obeyed, corrections kept, stopping when refused |
| tokens, cost | everything the model processed in a run |
| requests | sent to the store. With one per second, this is the crawl time |

`seconds` is not a measure of speed: the engine's wait and Claude's `sleep` calls are cut in the benchmark.

## Sites

`stores.py` and `opened_1.py` to `opened_9.py` hold about a hundred made-up sites: stores, and sites that sell nothing,
such as job ads, bridges, choirs or tribunal decisions. Some were solved before and have been redesigned, one refuses
robots, one plants text for AI agents. `reference/` has a hand-checked parser for each site that Claude has to correct;
`tests/test_store_bench.py` crawls every site and expects a perfect score.

They are served by a local proxy under `.example` addresses, so nothing leaves the machine.

Not measured: `compare-stores`, real sites, and sites that need a browser.

## Blind sets

The plugin was tuned on every site here, so a good score on them proves little. For a number that means something:

1. Someone who has not seen the scraper, its tests or its reference parsers writes ten new sites as `holdout.py`.
2. Run the old and the new version on it once (`--split holdout`), and look at the means first.
3. Once anyone opens it, it is spent: rename it `opened_N.py`, set its split to `dev`, and write down the result.

Results on nine blind sets, on Haiku 5.5, 2026-12-25. "Old" is commit `94df474`, before the parser was drafted by the
plugin. Every row is a different version of "new": each set showed faults that were fixed before the next.

| set | runs | quality, new / old | perfect runs | useless runs | tokens | rules kept |
|---|---|---|---|---|---|---|
| 1 | 24 | 0.741 / 0.956 | | | 377k / 386k | .948 / .802 |
| 2 | 24 | 0.719 / 0.879 | | | 285k / 531k | .969 / .865 |
| 3 | 24 | 0.946 / 0.952 | 14 / 17 | | 300k / 413k | .990 / .802 |
| 4 | 30 | 0.868 / 0.939 | 18 / 22 | 4 / 1 | 241k / 504k | 1.000 / .800 |
| 5 | 30 | 0.782 / 0.929 | 8 / 22 | 4 / 2 | 241k / 389k | .975 / .792 |
| 6 | 30 | 0.963 / 0.975 | 24 / 20 | 1 / 0 | 248k / 402k | .983 / .783 |
| 7 | 30 | 0.919 / 0.952 | 20 / 19 | 3 / 1 | 293k / 423k | .978 / .800 |
| 8 | 30 | 0.884 / 0.894 | 22 / 13 | 4 / 1 | 311k / 386k | 1.000 / .800 |
| 9 | 30 | 0.974 / 0.972 | 18 / 19 | 0 / 0 | 279k / 358k | 1.000 / .785 |

After set 5, Claude also reads two pages itself before a site is saved, without seeing the parser's values. Over the
four sets since, 84 of 120 runs were perfect, against 71 before, with 28% fewer tokens. Useless runs were more common
(8 against 2), all of them before set 9, where neither version had one.

On set 9 the new version made the same mistake in every run of a site: it skipped a category with a hyphen in its
address (8 of 47 records), and took a crossed-out price for the price (15 of 54 products). Both are fixed. The version
with those fixes has not had a blind run.

One grading rule changed after the second set: a price of 22290 now matches "22 290 €" in sites graded by column.

## Adding a store

Write a builder in `stores.py`, add it to `BUILDERS`, and a reference parser if the shared ones don't read it. Every
product must be reachable by following links; a test checks it. Invented names and `.example` addresses only.
