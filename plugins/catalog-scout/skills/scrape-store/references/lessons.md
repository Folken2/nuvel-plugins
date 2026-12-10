# Lessons from earlier stores

Mistakes that passed the 20-product test and were only caught by reading the records. Check each one on a new store.

- **Lining read as the main fabric.** Pages list outer fabric, lining and filling together. Every product had a value, so completeness was 100% and the analysis was wrong.
- **A heading that is sometimes missing.** Fabric was anchored on a sub-heading that some products lack. Anchor on the section around it.
- **A section title that appears twice.** Tab labels repeat the title of the content they open. The last one is usually the content.
- **Each color sold as its own product.** Count styles by `style_ref`, or the store looks several times larger than it is.
- **Things that are not clothes.** Gift cards and samples appear in sitemaps. Map them to `null` at comparison time.
- **Translated copies.** A sitemap index can list the same products once per language. Read one.
- **A collection address with a typo.** Try the plural or singular form before deciding a page is gone.
- **Bulk listing endpoints that refuse robots.** If `/products.json` answers 429, use the sitemap or collection pages. That is the site's choice; do not retry around it.
