# Ecommerce Research

Reads online stores politely and compares them on pricing, sales, new products, fabrics and colors.

1. Ask: "Scrape https://store.com/collections/women"
2. Claude checks the store's rules, writes a parser, and shows 20 sample products.
3. You approve the sample, and Claude saves the site: its parser, notes and known-good products.
4. It crawls everything. Then "Compare the stores" publishes a page with every product photo, price and link.

Next time it re-checks the known products and crawls straight away. If the store was redesigned, Claude repairs the parser, and the repair only counts if every check passes. When you correct a value, that becomes a check too.

Sites saved by you live in `scout-data/sites/`. Keep that folder: it is what Claude has learned.

Needs Python 3.9 or newer and open internet access. The comparison page also needs Pillow, which Claude installs in a local `.venv`. Results stay in `scout-data/`.

Install: `claude plugin marketplace add Folken2/nuvel-plugins`, then `claude plugin install ecommerce-research@nuvel`.
