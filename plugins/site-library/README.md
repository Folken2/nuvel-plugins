# Site Library

Turns a website into a dashboard you can search, politely, and keeps every solution so nobody solves the same site twice. It also compares online stores.

It works on stores, and on any other site that lists things: job ads, events, properties, recipes, directories, articles, tables.

1. Ask: "Scrape https://store.com/collections/women", or "Get title, company and salary of every job on https://site.com/jobs".
2. Claude checks the site's rules, and the plugin works out by itself where the records are and drafts a parser. You see a sample of 20.
3. You approve it, and Claude saves the site: its parser, notes and known-good records.
4. It reads everything and downloads the main photo of each record, named after it, when the records are things people look at: products, properties, recipes. Say "without photos" to skip them, or "all the photos" for the whole gallery of each record.
5. You get a dashboard, a private page with every record, its photos, search and filters. For stores it also has prices, colors, fabrics and the home page's campaigns. Claude then asks whether you also want the data as CSV or Excel.

With two stores read, "Compare the stores" puts them side by side on one page.

## Solved once, reused everywhere

Saved sites also go to a library, `~/.agents/site-library` (or the folder in `SCOUT_LIBRARY`). Any later session, in any folder, with any agent that has this plugin, finds the site there and crawls straight away. To share it with a team or another computer, copy or version that folder.

Each crawl first re-reads the known records. If the site was redesigned, `repair` writes a new parser, and it only counts if every known record still reads the same. When you correct a value, that becomes a check too.

## What it won't do

It follows `robots.txt`, sends one request a second, and says who it is. Photos kept on a separate image host are fetched under that host's rules too, and they still belong to the site. When a site refuses, it stops and tells you. It doesn't log in, submit forms or get around blocks.

Sites that need JavaScript are read through the JSON they load, or in Chrome if it is installed (macOS and Linux).

Needs Python 3.9 or newer and open internet access. The dashboards also need Pillow, which Claude installs in a local `.venv`. Results stay in `scout-data/`.

Install: `claude plugin marketplace add Folken2/nuvel-plugins`, then `claude plugin install site-library@nuvel`.
