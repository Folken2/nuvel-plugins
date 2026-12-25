# Repairs and corrections

## The site changed

`repair URL` writes a new parser and saves it only if every known record and correction still reads right. If it says `Repaired`, no approval is needed: tell the user in one line, and crawl.

If it does not:

1. `check URL` lists what broke and saves affected pages. `look PAGE_URL WORD`, with a value the check expected, says where it is now. Did the layout change, or did the site really stop publishing this?
2. Layout: correct the field the message names, usually with one `SELECT` line ([parsers.md](parsers.md)), in `scout-data/parsers/<site>.py`, then `test URL` and `save URL --notes "what changed"`. `save` compares with the known records again. If it asks for your own reading of two pages, add `--seen`, as when a site is first saved.
3. After three failed attempts, or if the site really changed its data: stop and show the user old and new values side by side. Only if they agree, `save URL --accept-changes`. It picks new known records and keeps the corrections.

Never change a check to make a repair pass. The previous parser stays as `parser.previous.py`.

## A value was wrong

1. Open the live page and confirm the right value.
2. `correct RECORD_URL --field composition --value "100% Lana" --why "lining was read as the outer fabric"`. Use the address as the crawl wrote it. From now on every check and repair must reproduce it.
3. Repair the parser as above. If many records change because the old reading was wrong, show the user three and use `--accept-changes` once they agree.
