"""The general reader, the shared library, self-repair and the browser, against small made-up sites on this machine."""
from __future__ import annotations

import io
import json
import sys
import threading
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/site-library/scripts"))
import browser  # noqa: E402
import scout  # noqa: E402
from dom import dom  # noqa: E402
from general import next_page  # noqa: E402
from pages import Page, number  # noqa: E402


class Site:
    """`pages` maps a path to its text; every request is written down."""

    def __init__(self) -> None:
        self.pages: dict[str, str] = {}
        self.moved: dict[str, str] = {}
        self.asked: list[tuple[str, str]] = []
        site = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                site.asked.append((self.command, self.path))
                body = site.pages.get(self.path)
                if self.path in site.moved:
                    self.send_response(302)
                    self.send_header("Location", site.moved[self.path])
                else:
                    self.send_response(200 if body is not None else 404)
                self.end_headers()
                self.wfile.write((body or "").encode())

            do_POST = do_GET

            def log_message(self, *args: object) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"


@pytest.fixture
def site(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setattr(scout, "MIN_DELAY", 0)
    monkeypatch.setenv("SCOUT_LIBRARY", str(tmp_path / "library"))
    s = Site()
    yield s
    s.server.shutdown()
    s.server.server_close()


def seen(workdir: Path) -> list[str]:
    """--seen as someone who read both records right would give it."""
    kept = max((workdir / "tests").glob("*.json"), key=lambda f: f.stat().st_mtime, default=None)
    asked = json.loads(kept.read_text(encoding="utf-8"))["witnesses"] if kept else []
    return ["--seen", json.dumps([w["record"] for w in asked])] if asked else []


def run(folder: Path, *args: str) -> tuple[int, str]:
    out = io.StringIO()
    if args[0] == "save" and "--seen" not in args:
        args = (*args, *seen(folder))
    with redirect_stdout(out), redirect_stderr(out):
        code = scout.main(["--workdir", str(folder), *args])
    return code, out.getvalue()


def ads(site: Site, n: int = 30, layout: str = "<dl><dt>City</dt><dd>{city}</dd><dt>Pay</dt><dd>{pay}</dd></dl>") -> None:
    site.pages["/jobs"] = "<main><h1>Jobs</h1>" + "".join(f'<li><a href="/job/{i}-baker">Baker {i}</a></li>' for i in range(n)) + "</main>"
    for i in range(n):
        site.pages[f"/job/{i}-baker"] = f"<main><h1>Baker {i}</h1>{layout.format(city='Kiel', pay=f'€{i + 20},000')}</main>"


JOBS = ("--fields", "title,city,pay")


def test_a_site_solved_in_one_folder_is_reused_from_another(site: Site, tmp_path: Path) -> None:
    ads(site)
    assert run(tmp_path / "a", "draft", site.url + "/jobs", *JOBS)[0] == 0
    assert run(tmp_path / "a", "save", site.url + "/jobs", "--notes", "A list and a page per ad.")[0] == 0
    code, out = run(tmp_path / "b", "draft", site.url + "/jobs", *JOBS)
    assert code == 0 and "Already solved" in out
    code, out = run(tmp_path / "b", "crawl", site.url + "/jobs")
    assert code == 0 and "30 records in" in out
    assert "127.0.0.1: title, city, pay" in run(tmp_path / "c", "library")[1]


def test_a_redesign_is_repaired_only_when_known_records_still_match(site: Site, tmp_path: Path) -> None:
    ads(site)
    run(tmp_path, "draft", site.url + "/jobs", *JOBS)
    saved = tmp_path / "parsers/127.0.0.1.py"
    saved.write_text(saved.read_text() + '    SELECT = {"city": "dl > dd"}\n')
    run(tmp_path, "test", site.url + "/jobs")
    assert run(tmp_path, "save", site.url + "/jobs", "--notes", "x")[0] == 0
    ads(site, layout="<table><tr><th>City</th><td>{city}</td></tr><tr><th>Pay</th><td>{pay}</td></tr></table>")
    code, out = run(tmp_path, "crawl", site.url + "/jobs")
    assert code == 2 and "Run `repair" in out
    code, out = run(tmp_path, "repair", site.url + "/jobs")
    assert code == 0 and "Repaired" in out
    assert run(tmp_path, "crawl", site.url + "/jobs")[0] == 0
    # now every city moves at once: nothing here can tell a redesign from a wrong reading, so it is not saved
    ads(site, layout="<dl><dt>City</dt><dd>Region: north</dd><dt>Pay</dt><dd>{pay}</dd></dl>")
    code, out = run(tmp_path, "repair", site.url + "/jobs")
    assert code == 1 and "city reads differently" in out


def test_a_field_the_pages_have_cannot_be_waived_as_missing(site: Site, tmp_path: Path) -> None:
    ads(site)
    run(tmp_path, "draft", site.url + "/jobs", *JOBS)
    parser = tmp_path / "parsers/127.0.0.1.py"
    parser.write_text(parser.read_text() + '    SELECT = {"pay": "span.wages"}\n')
    code, out = run(tmp_path, "test", site.url + "/jobs", "--allow-missing", "pay")
    assert code == 1 and "the parser waives what the page seems to have" in out


def test_a_list_of_records_is_never_taken_for_a_record(site: Site, tmp_path: Path) -> None:
    row = '<div class="quote"><span class="text">{0} words</span><small class="author">Ana {0}</small></div>'
    site.pages["/"] = "<main><h1>Topics</h1>" + "".join(f'<a href="/tag/t{i}">t{i}</a>' for i in range(8)) + "</main>"
    for i in range(8):
        site.pages[f"/tag/t{i}"] = "<main><h1>Topic</h1>" + "".join(row.format(i * 10 + k) for k in range(5)) + "</main>"
    code, out = run(tmp_path, "draft", site.url + "/", "--fields", "text,author")
    assert "PASSED: 8 records" not in out


def test_json_lists_are_read_to_the_last_page(site: Site, tmp_path: Path) -> None:
    site.pages["/items"] = "<div id=root></div><script src=/app.js></script>"
    site.pages["/app.js"] = "fetch('/api/items').then(show)"
    for n in range(1, 4):
        body = json.dumps({"has_next": n < 3, "items": [{"id": n * 10 + i, "name": f"Lamp {n}{i}", "city": "Kiel"} for i in range(5)]})
        site.pages[f"/api/items?page={n}"] = body
        if n == 1:
            site.pages["/api/items"] = body
    code, out = run(tmp_path, "draft", site.url + "/items", "--fields", "name,city")
    assert code == 0 and "PASSED: 15 records" in out


def test_an_address_of_another_site_in_a_script_is_passed_over(site: Site, tmp_path: Path) -> None:
    site.pages["/items"] = "<div id=root></div><script>load('https://maps.example/maps/api/js?key=k'); fetch('/api/moved'); fetch('/api/items').then(show)</script>"
    site.moved["/api/moved"] = "https://maps.example/api/items"
    site.pages["/api/items"] = json.dumps({"items": [{"id": i, "name": f"Lamp {i}", "city": "Kiel"} for i in range(5)]})
    code, out = run(tmp_path, "draft", site.url + "/items", "--fields", "name,city")
    assert code == 0 and "PASSED: 5 records" in out, out


def test_records_that_moved_to_another_site_do_not_end_the_crawl(site: Site, tmp_path: Path) -> None:
    ads(site, 60)
    assert run(tmp_path, "draft", site.url + "/jobs", *JOBS)[0] == 0
    assert run(tmp_path, "save", site.url + "/jobs", "--notes", "x")[0] == 0
    known = json.dumps(json.loads(next((tmp_path / "library").rglob("checks.json")).read_text()))
    left = [i for i in range(60) if f"/job/{i}-baker" not in known][:7]
    site.moved.update({f"/job/{i}-baker": "https://other.example/job" for i in left})
    code, out = run(tmp_path, "crawl", site.url + "/jobs")
    assert code == 0 and "53 records in" in out, out


def test_a_list_that_moved_to_another_site_is_passed_over(site: Site, tmp_path: Path) -> None:
    ads(site)
    run(tmp_path, "draft", site.url + "/jobs", *JOBS)
    parser = tmp_path / "parsers/127.0.0.1.py"
    parser.write_text(parser.read_text() + '    LISTS = ["/partners"]\n')
    site.moved["/partners"] = "https://other.example/jobs"
    code, out = run(tmp_path, "test", site.url + "/jobs")
    assert code == 0 and "PASSED: 30 records" in out, out


def lamps(site: Site, robots: str, script: str, n: int = 5, **more: object) -> None:
    site.pages["/robots.txt"] = f"User-agent: *\n{robots}"
    site.pages["/items"] = f"<div id=root></div>{script}"
    site.pages["/api/items"] = json.dumps({"items": [{"id": i, "name": f"Lamp {i}", "city": "Kiel"} for i in range(1, n + 1)], **more})


@pytest.mark.parametrize(("closed", "script"), [
    ("/api/cart", "<script>fetch('/api/cart'); fetch('/api/items')</script>"),
    ("/private", "<script src=/private/app.js></script><script>fetch('/api/items')</script>"),
    ("/api/items/", "<script>fetch('/api/items')</script>"),
])
def test_a_guessed_address_that_robots_closes_does_not_end_a_draft(site: Site, tmp_path: Path, closed: str, script: str) -> None:
    lamps(site, f"Disallow: {closed}", script)
    fields = "name,city,color" if closed == "/api/items/" else "name,city"
    _, out = run(tmp_path, "draft", site.url + "/items", "--fields", fields)
    assert "STOPPED" not in out and "5 records found" in out, out
    assert not [path for _, path in site.asked if path.startswith(closed)]


def test_a_list_whose_next_pages_robots_closes_is_not_taken_for_whole(site: Site, tmp_path: Path) -> None:
    lamps(site, "Disallow: /*?page=", "<script>fetch('/api/items')</script>", n=100, has_more=True)
    code, out = run(tmp_path, "draft", site.url + "/items", "--fields", "name,city")
    assert code == 2 and "STOPPED (Blocked)" in out and "/api/items?page=2" in out, out
    assert not [path for _, path in site.asked if "?" in path]


def test_closed_pages_of_another_list_do_not_end_a_draft(site: Site, tmp_path: Path) -> None:
    lamps(site, "Disallow: /*?page=\nDisallow: /*?offset=", "<script>fetch('/api/news'); fetch('/api/items')</script>")
    site.pages["/api/news"] = json.dumps({"news": [{"id": i, "name": f"News {i}"} for i in range(3)], "has_more": True})
    code, out = run(tmp_path, "draft", site.url + "/items", "--fields", "name,city")
    assert code == 0 and "PASSED: 5 records" in out, out


def test_a_draft_names_the_closed_addresses_it_left_out(site: Site, tmp_path: Path) -> None:
    lamps(site, "Disallow: /*?page=", "<script>fetch(`/api/all?page=${n}`); fetch('/api/items')</script>")
    _, out = run(tmp_path, "draft", site.url + "/items", "--fields", "name,city")
    assert "CHECK: robots.txt closes" in out and "/api/all?page={n}" in out, out


def test_closed_lists_are_not_put_in_a_draft(site: Site, tmp_path: Path) -> None:
    rows = lambda day: "<ul>" + "".join(f"<li class='talk row'><h3>Talk {day}-{i}</h3><p>Room: {i}</p></li>" for i in range(6)) + "</ul>"
    days = [f"/talks/{d}" for d in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")]
    site.pages["/robots.txt"] = "User-agent: *\nDisallow: /talks/saturday"
    site.pages["/talks"] = "<h1>Talks</h1>" + "".join(f"<a href={d}>{d[7:]}</a>" for d in days) + rows(0)
    site.pages.update({d: "<h1>Talks</h1>" + rows(d[7:]) for d in days})
    _, out = run(tmp_path, "draft", site.url + "/talks", "--fields", "title,room")
    assert "STOPPED" not in out and "PASSED: 42 records" in out and "/talks/saturday" not in out, out


def test_a_chosen_address_that_robots_closes_stops_the_draft(site: Site, tmp_path: Path) -> None:
    lamps(site, "Disallow: /api", "")
    code, out = run(tmp_path, "draft", site.url + "/items", "--data", "/api/items")
    assert code == 2 and "STOPPED (Blocked)" in out and ("GET", "/api/items") not in site.asked, out


def test_a_closed_address_is_not_offered_as_the_next_thing_to_try(site: Site, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("browser.find", lambda: None)
    lamps(site, "Disallow: /api/items", "<script>fetch('/api/items'); fetch('/api/other')</script>")
    code, out = run(tmp_path, "draft", site.url + "/items", "--fields", "name,city")
    assert code == 1 and "data /api/items (closed by robots.txt" in out and "data /api/other\n" in out, out


def test_odd_addresses_in_a_script_are_no_trouble(site: Site, tmp_path: Path) -> None:
    site.pages["/items"] = """<div id=root></div><script>const rx = "//[^/]+", b = 'https://[', c = "/api/items"</script>"""
    site.pages["/api/items"] = json.dumps({"items": [{"id": i, "name": f"Lamp {i}", "city": "Kiel"} for i in range(5)]})
    code, out = run(tmp_path, "draft", site.url + "/items", "--fields", "name,city")
    assert code == 0 and "PASSED: 5 records" in out, out


@pytest.mark.parametrize("args", [("/moved",), ("/items", "--data", "https://other.example/api/items"), ("/items", "--data", "/moved")])
def test_leaving_the_site_is_not_reported_as_a_refusal(site: Site, tmp_path: Path, args: tuple[str, ...]) -> None:
    site.pages["/items"] = "<h1>Lamps</h1>"
    site.moved["/moved"] = "https://other.example/items"
    code, out = run(tmp_path, "draft", site.url + args[0], *args[1:])
    assert code == 2 and "STOPPED (OffSite)" in out and "https://other.example" in out and "Blocked" not in out


def catalogue(site: Site, families: int = 12, sizes: int = 8, price: int | None = None, apart: bool = False) -> None:
    """Families of articles with a page each, and no prices, as manufacturers publish them."""
    data = lambda **x: f'<script type="application/ld+json">{json.dumps(x)}</script>'  # noqa: E731
    where = []
    for i in range(families):
        up = f"/range-{i % 6}/{100 + i}-screw-{i}"
        group = {"@type": "ProductGroup", "name": f"Screw {i}", "url": site.url + up, "productGroupID": str(100 + i)}
        looks = {"image": f"{site.url}/{i}.jpg", "category": f"Range {i % 6}", "description": f"Zinc plated steel, model {i}."}
        items = [{"@type": "Product", "name": f"Screw {i} {k + 3}x40", "sku": f"S{i}{k}", "url": f"{site.url}{up}/S{i}{k}", **({"offers": {"@type": "Offer", "price": price + k, "priceCurrency": "EUR"}} if price else {})} for k in range(sizes if i else 1)]
        if not i:  # a family of one sends its visitors to the article
            site.moved[up] = f"{up}/S00"
        site.pages[up] = data(**group, **looks, hasVariant=items) + f"<main><h1>Screw {i}</h1><p>Zinc plated steel, model {i}.</p></main>"
        where.append(up)
        for x in items:
            site.pages[x["url"].removeprefix(site.url)] = data(**x, **looks, isVariantOf=group) + f"<main><h1>{x['name']}</h1><p>Zinc plated steel, model {i}.</p></main>"
            where.append(x["url"].removeprefix(site.url))
    site.pages["/"] = "<h1>Fixings</h1>"
    news = [f"/blog/{i}-how-to-fix" for i in range(9)]  # the shape of a family's address, in another sitemap
    site.pages.update({u: "<main><h1>How to fix</h1><p>Words.</p></main>" for u in news})
    listing = lambda urls, kind="url": f"<{kind}set>" + "".join(f"<{kind}><loc>{site.url}{u}</loc></{kind}>" for u in urls) + f"</{kind}set>"  # noqa: E731
    parts = {"pages": news, **({"families": [u for u in where if u.count("/") == 2], "articles": [u for u in where if u.count("/") == 3]} if apart else {"products": where})}
    site.pages.update({f"/sitemap-{x}.xml": listing(urls) for x, urls in parts.items()})
    site.pages["/sitemap.xml"] = "<sitemapindex>" + "".join(f"<sitemap><loc>{site.url}/sitemap-{x}.xml</loc></sitemap>" for x in parts) + "</sitemapindex>"


def test_a_store_with_prices_is_read_by_article(site: Site, tmp_path: Path) -> None:
    catalogue(site, price=20)
    _, out = run(tmp_path, "draft", site.url + "/")
    assert "89 records found" in out, out


def test_the_same_product_data_on_every_article_is_the_sites(site: Site, tmp_path: Path) -> None:
    same = '<script type="application/ld+json">{"@type": "Product", "name": "Our app", "image": "/a.jpg", "category": "Apps"}</script>'
    news = [f"/blog/{i}-how-to-fix" for i in range(9)]
    site.pages.update({u: f"{same}<main><h1>How to fix {u}</h1><p>Words.</p></main>" for u in news})
    site.pages["/"] = "<h1>Apps</h1>"
    site.pages["/sitemap.xml"] = "<urlset>" + "".join(f"<url><loc>{site.url}{u}</loc></url>" for u in news) + "</urlset>"
    assert "Could not tell where the records are" in run(tmp_path, "draft", site.url + "/")[1]


@pytest.mark.parametrize("apart", [False, True])
def test_a_catalogue_without_prices_is_read_by_family(site: Site, tmp_path: Path, apart: bool) -> None:
    catalogue(site, apart=apart)
    code, out = run(tmp_path, "draft", site.url + "/")
    assert code == 0 and "PASSED: 12 records" in out and "has_variant: Screw" in out, out


def test_a_family_costs_what_its_cheapest_article_costs() -> None:
    offer = lambda price, before=None: {"@type": "Offer", "priceCurrency": "EUR", "price": price, "availability": "https://schema.org/InStock", **({"priceSpecification": [{"priceType": "https://schema.org/StrikethroughPrice", "price": before}]} if before else {})}  # noqa: E731
    group = {"@type": "ProductGroup", "name": "Lamp", "hasVariant": [{"@type": "Product", "offers": offer(80, 100)}, {"@type": "Product", "offers": [offer(45)]}]}
    page = Page(f'<script type="application/ld+json">{json.dumps(group)}</script><main><h1>Lamp</h1><p><del>€100.00</del> <b>€80.00</b></p></main>', "http://a.example/p/lamp")
    assert page.prices() == (45, None, "EUR")
    page = Page(f'<script type="application/ld+json">{json.dumps(group)}</script><main><h1>Lamp</h1><p><del>€60.00</del> <b>€45.00</b></p></main>', "http://a.example/p/lamp")
    assert page.prices() == (45, 60, "EUR")


def test_records_the_site_dates_are_not_fetched_again(site: Site, tmp_path: Path) -> None:
    ads(site)
    dated = lambda day: "<urlset>" + "".join(f"<url><loc>{site.url}/job/{i}-baker</loc><lastmod>2026-0{day if i == 3 else 1}-01</lastmod></url>" for i in range(30)) + "</urlset>"  # noqa: E731
    site.pages["/"], site.pages["/sitemap.xml"] = "<h1>Work</h1>", dated(1)
    assert run(tmp_path, "draft", site.url + "/", *JOBS)[0] == 0
    run(tmp_path, "save", site.url + "/", "--notes", "x")
    run(tmp_path, "crawl", site.url + "/")
    site.pages["/sitemap.xml"], site.pages["/job/3-baker"] = dated(2), site.pages["/job/3-baker"].replace("€23", "€99")
    site.asked.clear()
    code, out = run(tmp_path, "crawl", site.url + "/")
    assert code == 0 and "0 new, 0 removed, 1 changed" in out
    assert len(site.asked) < 16  # robots, sitemap, ten known records and the changed one


def test_next_page_is_not_any_link_with_the_word_next() -> None:
    page = Page('<main><a href="/book/my-life-next-door">My Life Next Door</a><ul><li class="next"><a href="/page-2">next</a></li></ul></main>', "http://a.example/")
    assert next_page(page, set()) == "http://a.example/page-2"


@pytest.mark.parametrize("text, value", [("1.299,00 €", 1299), ("1,299.00", 1299), ("1 025,95 €", 1025.95), ("£12.5", 12.5), ("12.000", 12000), ("CHF 1'250.00", 1250), ("", None)])
def test_numbers_as_each_country_writes_them(text: str, value: float | None) -> None:
    assert number(text) == value


def test_selectors() -> None:
    tree = dom('<ul class="a b"><li>1<li data-k="x y"><b>2</b></ul><p id=p>q<br>r')
    assert [n.text for n in tree.select("ul.a > li")] == ["1", "2"]
    assert tree.one('[data-k*="y"] b').text == "2" and tree.one("#p").text == "q r" and tree.one("ul > b") is None


@pytest.mark.skipif(not browser.find(), reason="needs Chrome")
def test_the_browser_reaches_nothing_the_engine_would_not(site: Site, tmp_path: Path) -> None:
    site.pages["/robots.txt"] = "User-agent: *\nDisallow: /private"
    site.pages["/app"] = """<div id=r></div><script>
      const add = t => document.getElementById('r').insertAdjacentHTML('beforeend', '<p>' + t + '</p>');
      const tell = (n, p) => p.then(r => r.text()).then(t => add(n + ' got ' + t)).catch(() => add(n + ' refused'));
      tell('open', fetch('/data')); tell('robots', fetch('/private/x')); tell('post', fetch('/data', {method: 'POST'}));
      tell('other', fetch('http://localhost:%d/data')); add(navigator.userAgent);
    </script>""" % site.server.server_port
    site.pages["/data"] = "hello"
    fetcher = scout.Fetcher(site.url + "/app")
    try:
        text, _ = fetcher.render(site.url + "/app")
    finally:
        fetcher.browser.close()
    seen = dom(text).one("#r").text
    assert "open got hello" in seen and scout.USER_AGENT in seen
    assert all(f"{x} refused" in seen for x in ("robots", "post", "other"))
    assert sorted(site.asked) == [("GET", "/app"), ("GET", "/data"), ("GET", "/robots.txt")]


def test_every_class_a_parser_receives_resists_change() -> None:
    import sandbox
    for module in ("scout", "shopify", "general", "pages"):
        for name in sandbox.ALLOWED[module]:
            obj = getattr(__import__(module), name)
            if isinstance(obj, type):
                with pytest.raises(TypeError):
                    obj.x = 1


@pytest.mark.skipif(not browser.find(), reason="needs Chrome")
def test_a_site_built_by_javascript_with_no_json_is_read_in_the_browser(site: Site, tmp_path: Path) -> None:
    script = "<div id=r></div><script>const n=%d;let h='<main><h1>Work</h1>';%s;document.getElementById('r').innerHTML=h+'</main>'</script>"
    site.pages["/jobs"] = script % (12, "for(let i=0;i<n;i++)h+='<div class=\"ad\"><h2 class=\"title\">Baker '+i+'</h2><span class=\"city\">Kiel '+i+'</span></div>'")
    code, out = run(tmp_path, "draft", site.url + "/jobs", "--fields", "title,city")
    assert code == 0 and "RENDER = True" in out and "12 records" in out
    assert run(tmp_path, "save", site.url + "/jobs", "--notes", "Built in the browser.")[0] == 0
    code, out = run(tmp_path, "crawl", site.url + "/jobs")
    assert code == 0 and "12 records in" in out


def test_a_site_can_hold_two_solutions(site: Site, tmp_path: Path) -> None:
    ads(site)
    site.pages["/clubs"] = "<table><tr><th>Club</th><th>Town</th></tr>" + "".join(f"<tr><td>Club {i}</td><td>Town {i}</td></tr>" for i in range(15)) + "</table>"
    clubs = ("draft", site.url + "/clubs", "--fields", "club,town")
    run(tmp_path, "draft", site.url + "/jobs", *JOBS)
    assert run(tmp_path, "save", site.url + "/jobs", "--notes", "x")[0] == 0
    first = (tmp_path / "library/127.0.0.1/parser.py").read_text()
    code, out = run(tmp_path, *clubs)
    assert code == 0 and "PASSED: 15 records" in out
    assert run(tmp_path, "save", site.url + "/clubs", "--notes", "x")[0] == 0
    assert (tmp_path / "library/127.0.0.1/parser.py").read_text() == first
    for folder in (tmp_path, tmp_path / "elsewhere"):
        assert "Already solved" in run(folder, *clubs)[1]
        assert "15 records in" in run(folder, "crawl", site.url + "/clubs")[1]
        assert "30 records in" in run(folder, "crawl", site.url + "/jobs")[1]


def shop(site: Site, extra: str, n: int = 24, listed: int | None = None, total: str = "") -> None:
    cells = "".join(f'<a href="/p/{i}-lamp">Lamp {i}</a>' for i in range(listed or n))
    site.pages["/shop"] = f"<main><h1>Lamps</h1><p>{total}</p>{cells}</main>"
    for i in range(n):
        site.pages[f"/p/{i}-lamp"] = (f'<main><p class="breadcrumbs"><a href="/">Home</a> <a href="/shop">Lamps</a></p><h1>Lamp {i}</h1><img src="/i/{i}.jpg">'
                                      f"<p class=price>€{i + 20}.50</p>{extra}</main>")


def test_a_missing_field_is_never_waived_in_silence(site: Site, tmp_path: Path) -> None:
    shop(site, "<p>Zusatz: Messing gebürstet</p>")
    code, out = run(tmp_path, "draft", f"{site.url}/shop")
    assert code == 1 and "colors, composition, style_ref: not found" in out and "Messing gebürstet" in out, out


def test_records_the_site_counts_but_the_parser_misses_fail_the_test(site: Site, tmp_path: Path) -> None:
    shop(site, "", listed=12, total="24 products")
    code, out = run(tmp_path, "draft", f"{site.url}/shop")
    assert code == 1 and "the site says 24 records, 12 were found" in out, out
    site.pages["/sitemap.xml"] = "<urlset>" + "".join(f"<url><loc>{site.url}/p/{i}-lamp</loc></url>" for i in range(24)) + "</urlset>"
    _, out = run(tmp_path / "b", "draft", f"{site.url}/shop")
    assert "24 records found" in out, out


def page(body: str, url: str = "http://a.example/p/1") -> Page:
    return Page(f"<main><h1>Lamp</h1>{body}</main>", url)


def test_text_already_read_is_not_reported_as_left() -> None:
    p = page("<dl><dt>Rating</dt><dd>B3</dd><dt>Wattage</dt><dd>40</dd></dl><p>Now in green</p>")
    assert p.left_over({"title": "Lamp", "rating": "B3"}) == ["Wattage", "40", "Now in green"]


@pytest.mark.parametrize("body, now, before, currency", [
    ("<div>Was: <span class=price>$90.00</span></div><div><b>Now:</b> <span class=price>$60.00</span></div><p>Prices are in Australian dollars.</p>", 60, 90, "AUD"),
    ("<p class=price><del><span>£<b>1,400.95</b></span></del> <ins><span>£<b>900.50</b></span></ins></p>", 900.5, 1400.95, "GBP"),
    ("<p class=price>CHF 1’262.95</p>", 1262.95, None, "CHF"),
    ("<p>De: R$ 1.129,90</p><p>Por: <b>R$ 840,90</b></p>", 840.9, 1129.9, "BRL"),
    ("<div><span class=now>Now £60.00</span> <span class=then>Was £90.00</span></div>", 60, 90, "GBP"),
    ("<dl><dt>通常価格</dt><dd>2,310円（税込）</dd><dt>セール価格</dt><dd>1,650円（税込）</dd></dl>", 1650, 2310, "JPY"),
])
def test_prices_as_shops_write_them(body: str, now: float, before: float | None, currency: str) -> None:
    assert page(body).prices() == (now, before, currency)


@pytest.mark.parametrize("body", [
    '<div><span>Kleur</span><button aria-label="Kies kleur Rood"></button><button aria-label="Kies kleur Blauw"></button></div>',
    '<fieldset><legend>Colour</legend><label><input type=radio name=c value=1> Rood</label><label><input type=radio name=c value=2> Blauw</label></fieldset>',
    '<div><p>Cor</p><button title="Rood"></button><button title="Blauw"></button></div>',
    '<div><h4>Choose a colour</h4><button>Rood</button><button>Blauw</button></div>',
    '<table><tr><th></th><th>Rood</th><th>Blauw</th></tr><tr><th>S</th><td>○</td><td>×</td></tr><tr><th>85×120cm</th><td>3</td><td>0</td></tr></table>',
    '<script type="text/x-config">{"attributes": [{"code": "color", "options": [{"label": "Rood"}, {"label": "Blauw"}]}]}</script>',
])
def test_colors_behind_buttons_radios_and_settings(body: str) -> None:
    assert page(body).options("colors") == ["Rood", "Blauw"]


def test_json_as_frameworks_send_it() -> None:
    nuxt = '<script type="application/json">[{"product": 1}, {"name": 2, "price": 3, "reference": 4}, "Lamp", 60.5, "L-7"]</script>'
    assert page(nuxt).data == {"name": "Lamp", "price": 60.5, "reference": "L-7"}
    inner = json.dumps('5:["$","$L9",null,{"product":{"name":"Lamp","price":60.5,"key":"L-7"}}]\n')
    assert page(f"<script>self.__next_f.push([1,{inner}])</script>").data["key"] == "L-7"


def test_a_heading_above_a_group_belongs_to_its_rows() -> None:
    p = Page('<h3 class="m">Art</h3><ul><li class="r">x</li></ul><h3 class="m">Law</h3><ul><li class="r">y</li></ul>', "http://a.example/")
    assert [Page("", p.url, scope=n).pick("before: h3.m") for n in p.dom.select("li.r")] == ["Art", "Law"]


@pytest.mark.parametrize("link, url", [
    ('<a href="/list.php?cat=2&str=2">[2]</a> <a href="/list.php?cat=2&str=3">[3]</a>', "/list.php?cat=2&str=2"),
    ('<a href="/list?from=20"><img src="r.gif" alt="Siguiente"></a>', "/list?from=20"),
    ('<a href="/list?start=12">Meer tonen</a>', "/list?start=12"),
    ('<a href="/routes/pagina/3/">Oudere berichten</a>', "/routes/pagina/3/"),
    ('<a href="/list?p=2">次へ≫</a>', "/list?p=2"),
])
def test_the_next_page_under_other_names(link: str, url: str) -> None:
    assert next_page(Page(f"<main>{link}</main>", "http://a.example/list.php?cat=2&str=1"), set()) == "http://a.example" + url


def test_numbered_lists_nobody_opened_fail_the_test(site: Site, tmp_path: Path) -> None:
    shop(site, "<p>Color: Red</p><p>Material: Brass</p><p>SKU: L1</p>")
    run(tmp_path, "draft", f"{site.url}/shop")
    parser = next((tmp_path / "parsers").glob("*.py"))
    parser.write_text(parser.read_text().replace("(PageParser):", '(PageParser):\n    LISTS = ["/list-1"]'))
    site.pages["/list-1"] = '<main><h1>More</h1><a href="/p/3-lamp">Lamp 3</a><a href="/list-5">Older</a></main>'
    code, out = run(tmp_path, "test", f"{site.url}/shop")
    assert code == 1 and "1 numbered list pages were not opened" in out and "Color: Red" not in out, out


def test_options_in_the_json_of_several_records_are_this_ones() -> None:
    state = {f"Product:{slug}.items.0": {"variations": [{"name": "Color", "values": [color]}]} for slug, color in (("tent", "Red"), ("lamp-1", "Grey"), ("lamp-10", "Blue"))}
    assert Page(f"<main><h1>Lamp</h1></main><script>window.__STATE__ = {json.dumps(state)}</script>", "http://a.example/p/lamp-1").options("colors") == ["Grey"]


def test_the_page_after_shirts_2_is_shirts_3() -> None:
    page_ = Page('<main><a href="/shirts">1</a> <a href="/shirts/3">3</a></main>', "http://a.example/shirts/2")
    assert next_page(page_, set()) == "http://a.example/shirts/3"


def test_records_under_headings_with_no_element_of_their_own(site: Site, tmp_path: Path) -> None:
    site.pages["/lights"] = "<main><h1>Lights</h1><h2>North</h2>" + "".join(f"<h3>Light {i}</h3><p>First lit in <b>{1800 + i}</b>. Height: {i} m. Range: {i} miles.</p>" for i in range(1, 9)) + "</main>"
    code, out = run(tmp_path, "draft", f"{site.url}/lights", "--fields", "name,first lit,height,range")
    assert code == 0 and "ROWS = 'h3'" in out and "name: Light 3 | first_lit: 1803 | height: 3 m | range: 3 miles" in out, out


def test_records_linked_from_records_prove_a_list_was_missed(site: Site, tmp_path: Path) -> None:
    shop(site, "<p>Color: Red</p><p>Material: Brass</p><p>SKU: L1</p>", listed=12)
    for i in range(12):
        site.pages[f"/p/{i}-lamp"] += f'<div class="x"><a href="/p/{i + 12}-lamp">Lamp {i + 12}</a></div>'
    code, out = run(tmp_path, "draft", f"{site.url}/shop")
    assert code == 1 and "link to 12 records that the lists did not give" in out, out


def test_a_count_on_the_list_is_compared_in_any_language(site: Site, tmp_path: Path) -> None:
    shop(site, "<p>Color: Red</p><p>Material: Brass</p><p>SKU: L1</p>", listed=12, total="42 mahsulot")
    _, out = run(tmp_path, "draft", f"{site.url}/shop")
    assert "a list page says '42 mahsulot', and 12 records were found" in out, out


@pytest.mark.parametrize("here, link, url", [
    ("/toote", '<a href="/toote?algus=12">Rohkem</a>', "/toote?algus=12"),
    ("/toote/2-leht", '<a href="/toote/3-leht">Edasi</a>', "/toote/3-leht"),
    ("/toote", '<a href="/toote?enne=x-9">Vanemad</a>', "/toote?enne=x-9"),
    ("/toote", '<a href="/toote/2">Veel</a>', "/toote/2"),
    ("/toote?cat=2", '<a href="/toote?cat=3">Kingad</a>', None),
])
def test_the_next_page_is_known_by_its_address(here: str, link: str, url: str | None) -> None:
    found = next_page(Page("<main><h1>Tooted</h1>" + "".join(f'<a href="/p/{i}">P{i}</a>' for i in range(12)) + link + "</main>", "http://a.example" + here), set(), r"/p/[^/]+")
    assert found == (url and "http://a.example" + url)


def test_a_second_amount_by_the_price_is_pointed_out(site: Site, tmp_path: Path) -> None:
    shop(site, "<p>Color: Red</p><p>Material: Brass</p><p>SKU: L1</p>")
    for k in [k for k in site.pages if k.startswith("/p/")]:
        site.pages[k] = site.pages[k].replace("</p><p>Color", " <span>olim €70.00</span></p><p>Color")
    _, out = run(tmp_path, "draft", f"{site.url}/shop")
    assert "price_original: 70.0" in out or "show a second amount by the price" in out, out


def test_other_products_prices_are_not_this_ones() -> None:
    p = page('<p class=price>€60.00</p><section><h2>Boshqalar</h2><div><a href="/p/2">Desk</a><del class=price>€90.00</del><b class=price>€70.00</b></div></section>')
    assert p.prices() == (60, None, "EUR")


def test_save_needs_a_second_reading_that_agrees(site: Site, tmp_path: Path) -> None:
    shop(site, "<p>Color: Red</p><p>Material: Brass</p><p>SKU: L1</p>")
    code, out = run(tmp_path, "draft", f"{site.url}/shop")
    asked = json.loads(next((tmp_path / "tests").glob("*.json")).read_text(encoding="utf-8"))["witnesses"]
    sample = out.split("Before saving")[0]
    assert code == 0 and len(asked) == 2 and all(w["url"] + "\n" not in sample for w in asked), out
    right = [w["record"] for w in asked]
    code, out = run(tmp_path, "save", f"{site.url}/shop", "--seen", json.dumps([right[0], {**right[1], "currency": "NOK"}]))
    assert code == 1 and 'you read "NOK", the parser "EUR"' in out and not (tmp_path / "sites").exists(), out
    code, out = run(tmp_path, "save", f"{site.url}/shop", "--seen", json.dumps(right[:1]))
    assert code == 1 and "2 were asked for" in out, out
    assert run(tmp_path, "save", f"{site.url}/shop", "--seen", json.dumps(right))[0] == 0


@pytest.mark.parametrize("field, read, want, agree", [
    ("price", 1799.0, "kr 1 799,-", True), ("price", 9.0, 19.0, False), ("colors", ["Red", "Blue"], "blue, red", True),
    ("sizes", ["Small Large"], ["Small", "Large"], False), ("available", True, False, False), ("price_original", None, "", True),
    ("composition", "Shell: 80% cotton, 20% linen", "cotton 80%, linen 20%", True), ("since", "on air since 1978", 1978, False),
])
def test_two_readings_are_compared_by_value(field: str, read: object, want: object, agree: bool) -> None:
    import witness
    assert witness.same(field, read, want) is agree


def test_a_link_that_robots_closes_does_not_stop_the_rest(site: Site, tmp_path: Path) -> None:
    shop(site, "<p>Color: Red</p><p>Material: Brass</p><p>SKU: L1</p>")
    site.pages["/robots.txt"] = "User-agent: *\nDisallow: /p/0-lamp\n"
    _, out = run(tmp_path, "draft", f"{site.url}/shop")
    assert "STOPPED" not in out and "23 records found" in out and "Left out: 1 records" in out, out


RED = "<p>Color: Red</p><p>Material: Brass</p><p>SKU: L1</p>"


def test_a_switch_for_products_a_row_is_not_the_next_page() -> None:
    switch = '<a href="/shop?order=position&productListView=grid-2">2</a> <a href="/shop?order=position&productListView=grid">4</a>'
    assert next_page(Page(f"<main>{switch}</main>", "http://a.example/shop"), set()) is None
    assert next_page(Page(f'<main>{switch}<a href="/shop?view=grid&page=2">2</a></main>', "http://a.example/shop"), set()) == "http://a.example/shop?view=grid&page=2"


def test_a_closed_next_page_is_left_out_and_said(site: Site, tmp_path: Path) -> None:
    shop(site, RED)
    site.pages["/robots.txt"] = "User-agent: *\nDisallow: /*?page=\n"
    site.pages["/shop"] = site.pages["/shop"].replace("</main>", '<a rel=next href="/shop?page=9">Next</a></main>')
    _, out = run(tmp_path, "draft", f"{site.url}/shop")
    assert "STOPPED" not in out and "Left out: 1 list pages" in out and "/shop?page=9" in out, out
    assert not [p for _, p in site.asked if "?page=" in p]


def test_a_record_that_leads_to_a_closed_address_does_not_end_a_crawl(site: Site, tmp_path: Path) -> None:
    shop(site, RED)
    assert run(tmp_path, "draft", f"{site.url}/shop")[0] == 0
    site.pages["/robots.txt"] = "User-agent: *\nDisallow: /members\n"
    site.moved["/p/3-lamp"] = "/members/3"
    _, out = run(tmp_path, "crawl", f"{site.url}/shop", "--no-photos")
    assert "STOPPED" not in out and '"closed": 1' in out and '"complete": true' in out and "Left out: 1 records" in out, out
    assert ("GET", "/members/3") not in site.asked


def test_a_product_described_twice_gets_the_price_of_either() -> None:
    blocks = "".join(f"<script type='application/ld+json'>{json.dumps({'@type': 'Product', 'name': 'Reversible coat', 'sku': 'C1', **more})}</script>"
                     for more in ({"mpn": "C1", "category": "COATS"}, {"offers": {"@type": "Offer", "price": "167", "priceCurrency": "EUR"}}))
    p = Page(f"<html><body>{blocks}<main><h1>Faux fur coat</h1><p>Shipping: €6.95</p></main></body></html>", "http://a.example/p/coat")
    assert p.prices()[0] == 167 and p.prices()[2] == "EUR" and p.schema["category"] == "COATS"


def test_one_price_for_everything_is_pointed_out(site: Site, tmp_path: Path) -> None:
    shop(site, RED)
    for k in [k for k in site.pages if k.startswith("/p/")]:
        site.pages[k] = site.pages[k].replace(f"€{int(k[3:].split('-')[0]) + 20}.50", "€6.95")
    _, out = run(tmp_path, "draft", f"{site.url}/shop")
    assert "sampled records cost 6.95" in out, out


def test_category_pages_that_name_a_shipping_fee_are_not_products(site: Site, tmp_path: Path) -> None:
    shop(site, RED)
    site.pages["/"] = "<main><h1>Shop</h1>" + "".join(f'<a href="/c{i}">Category {i}</a>' for i in range(8)) + '<a href="/p/1-lamp">Lamp 1</a></main>'
    for i in range(8):
        mine = [f"/p/{n}-lamp" for n in range(i * 3, i * 3 + 3)]
        data = json.dumps({"@type": "ItemList", "itemListElement": [{"@type": "ListItem", "url": u} for u in mine]})
        site.pages[f"/c{i}"] = f"<script type='application/ld+json'>{data}</script><main><h1>Category {i}</h1><img src=/c{i}.jpg>" + "".join(f"<a href={u}>Lamp</a>" for u in mine) + "<p>Shipping: €6.95</p></main>"
    _, out = run(tmp_path, "draft", site.url + "/")
    assert "24 records found" in out and "6.95" not in out, out


def test_everything_closed_still_stops(site: Site, tmp_path: Path) -> None:
    shop(site, RED)
    site.pages["/robots.txt"] = "User-agent: *\nDisallow: /p/\n"
    code, out = run(tmp_path, "draft", f"{site.url}/shop")
    assert code != 0 and "PASSED" not in out and not [p for _, p in site.asked if p.startswith("/p/")], out


@pytest.mark.parametrize("status, stops", [(403, False), (401, False), (429, True)])
def test_a_robots_file_nobody_may_read_sets_no_rules(monkeypatch: pytest.MonkeyPatch, status: int, stops: bool) -> None:
    def once(self: object, url: str) -> tuple[bytes, str, None]:
        if url.endswith("/robots.txt"):
            raise scout.Blocked(f"HTTP {status} for {url}" if status != 429 else f"Still rate limited (429) after retries: {url}")
        raise scout.Blocked(f"HTTP 403 for {url}")
    monkeypatch.setattr(scout.Fetcher, "_once", once)
    if stops:
        with pytest.raises(scout.Blocked):
            scout.Fetcher("http://a.example/")
        return
    with pytest.raises(scout.Blocked) as refused:  # the page's own refusal still stops
        scout.Fetcher("http://a.example/").get("http://a.example/x")
    assert not isinstance(refused.value, scout.Closed)


def test_a_sold_out_size_is_not_a_sold_out_product() -> None:
    table = "<p class=price>€9.00</p><table><tr><th>Size</th><th>Stock</th></tr><tr><td>S</td><td>{}</td></tr><tr><td>M</td><td>{}</td></tr></table>"
    assert page(table.format("in stock", "sold out")).available
    assert not page(table.format("sold out", "sold out")).available
    assert not page("<p class=price>€9.00</p><p>Sold out</p>").available


def test_a_list_under_a_label_is_several_values() -> None:
    p = page("<h3>Colour</h3><ul><li>Clay</li><li>Moss</li></ul><h3>Size</h3><ul><li>Small</li><li>Large</li></ul><p>Made in small batches.</p>")
    assert (p.options("colors"), p.options("sizes")) == (["Clay", "Moss"], ["Small", "Large"])


@pytest.mark.parametrize("lang, said, currency", [("nb", "", "NOK"), ("da", "", "DKK"), ("sv", "", "SEK"), ("en", "All prices in NOK", "NOK")])
def test_kr_is_the_krone_of_the_page(lang: str, said: str, currency: str) -> None:
    p = Page(f'<html lang="{lang}"><body><main><h1>Genser</h1><p class=price>kr 499</p></main><footer>{said}</footer></body></html>', "http://a.example/vare/genser")
    assert p.prices() == (499, None, currency)


def test_the_logo_as_main_heading_does_not_bring_in_other_prices() -> None:
    p = Page("<html><head><title>Nuri - Shop</title></head><body><div><h1><a href=/>Shop</a></h1></div><div><h2>Nuri</h2><b class=price>€77.00</b></div>"
             "<div><h3>Boshqalar</h3><ul><li><a href=/p/b>Daon</a><s>€120.00</s> €90.00</li></ul></div></body></html>", "http://a.example/p/nuri")
    assert p.prices() == (77, None, "EUR")


def test_a_value_only_the_page_data_has_is_noted_not_refused() -> None:
    import witness
    asked = [{"url": "u", "text": "Lamp | €20.00 | S | M", "record": {"price": 20.0, "price_original": 45.0, "available": False, "sizes": ["S M"]}}]
    mine = [{"price": 20, "price_original": "", "available": True, "sizes": ["S", "M"]}]
    assert [x.split(" of ")[0] for x in witness.differences(asked, mine)] == ["sizes"]
    assert [x.split(" of ")[0] for x in witness.unseen(asked, mine)] == ["price_original", "available"]
    asked[0]["text"] += " | Before €45.00 | Sold out"
    assert len(witness.differences(asked, mine)) == 3 and not witness.unseen(asked, mine)


def test_a_price_is_never_picked_from_a_related_record() -> None:
    p = page('<b class=price>€60.00</b><section><h2>You may also like</h2><div><a href="/x/2">Desk</a><b class=special>€40.00</b></div></section>')
    assert (p.pick("b.special", True), p.pick("b.price", True), p.pick("b.special")) == (None, "€60.00", "€40.00")


def test_values_cut_short_are_pointed_out() -> None:
    pages = {"http://a.example/r/1": "<main><h1>Soup</h1><li><b>Cooking</b> 1 h 15</li></main>", "http://a.example/r/2": "<main><h1>Pie</h1><li><b>Cooking</b> 1 h</li></main>"}
    read = [{"url": u, "cooking": "1 h"} for u in pages]
    assert scout.cut_short(read, pages, {"cooking": .8}) == {"cooking": (1, "1 h", "1 h 15", "http://a.example/r/1")}


def test_a_text_of_several_colors_becomes_a_list() -> None:
    assert scout.finish({"price": 1.0, "colors": "Musta, Sammal", "sizes": "3 dl / 5 dl"}, "u", {})["sizes"] == ["3 dl", "5 dl"]
    assert Page.several("1 l / 1,5 l") == ["1 l", "1,5 l"]


def test_a_trail_of_links_and_a_label_before_a_span() -> None:
    p = Page('<body><p><a href="/shop.html">Shop</a> &raquo; <a href="/shop/mugs.html">Mugs</a></p><h1>Lamp</h1><b class=price>€6.00</b></body>', "http://a.example/p/1")
    assert p.category == "Mugs"
    p = page("<p>Colors: Sand, Moss<br>Sizes: 3 dl / 5 dl<br>Model: <span>SP-2140</span></p>")
    assert (p.fact("colors"), p.fact("style_ref")) == ("Sand, Moss", "SP-2140")


def test_choices_as_pages_write_them() -> None:
    p = page('<div class=o><span>Farve</span><a href="#" title="Rust"><img src=r.png alt="Rust"></a><a href="#" title="Lyng"><img src=l.png alt="Lyng"></a></div>'
             '<div class=o><span>Størrelse</span><label><input type=radio name=s value=1>S</label><label><input type=radio name=s value=2>M (+6,00 €)</label></div>')
    assert (p.options("colors"), p.options("sizes")) == (["Rust", "Lyng"], ["S", "M"])
    p = page('<p>Tamaño</p><div><button>King</button><button disabled>Individual</button></div>')
    assert p.options("sizes") == ["King", "Individual"]


def test_icons_and_short_lines_can_be_labels() -> None:
    p = page('<ul><li><img src=a.svg alt="Players"> 2–5</li><li><img src=b.svg alt="Length"> 40 min</li></ul><div>Season 4</div>')
    assert (p.fact("players"), p.fact("length"), p.fact("season")) == ("2–5", "40 min", "4")


def test_numbers_and_money_of_more_countries() -> None:
    assert [number(x) for x in ("1,04,499", "12,34,567.50", "1,299.00", "104,499")] == [104499, 1234567.5, 1299, 104499]
    html = '<html lang="{}"><body><main><h1>Bag</h1><b class=price>$1,020.00</b></main><footer>{}</footer></body></html>'
    read = lambda lang, foot="": Page(html.format(lang, foot), "http://a.example/p/1").prices()[2]
    assert [read("fr-CA"), read("es-MX"), read("en"), read("es", "Precios en pesos mexicanos")] == ["CAD", "MXN", "USD", "MXN"]


def test_a_list_says_how_many_it_holds() -> None:
    assert scout.stated(Page("<main><h1>Shop</h1><p>12 produits affichés sur 45</p></main>", "http://a.example/"))[0][0] == 45


def test_a_logo_as_main_heading_is_not_the_title() -> None:
    p = Page('<body><h1><a href="/">Shop</a></h1><div class=path><ol><li><a href="/">Home</a></li><li><a href="/list">Coats</a></li></ol></div><h2>Nuri</h2><b class=price>€7.00</b></body>'.replace("<body>", "<head><title>Nuri - Shop</title></head><body>"), "http://a.example/p/1")
    assert (p.title, p.category) == ("Nuri", "Coats")


def test_an_amount_in_pieces_is_one_price() -> None:
    p = page('<p class=now><span class=amt><span>£</span><span>1,170</span><span class=dec>.95</span></span></p>')
    assert p.prices()[0] == 1170.95
    assert page("<p class=price><span>$</span><span>19</span><sup>99</sup></p>").prices()[0] == 19.99
    assert page("<p><b>3</b><b>5</b></p>").lines[-2:] == ["3", "5"]


def test_the_state_of_the_stock_may_be_a_class_name() -> None:
    p = page('<b class=price>€7.00</b><div class="stock unavailable"><span>Loppu</span></div>')
    assert p.available is False
    assert page('<b class=price>€7.00</b><div class="stock available"><span>On</span></div>').available is True


def test_a_last_list_page_with_one_record() -> None:
    from general import PageParser
    parser = type("P", (PageParser,), {"LINKS": r"/[^/?#]+"})(None)
    p = Page('<main><h1>Bowls</h1><ol><li><a href="/bowl-halla.html">Bowl Halla</a><b class=price>€36.90</b></li></ol></main><footer><a href="/terms">Terms</a></footer>', "http://a.example/bowls.html?p=3")
    assert parser.record_links(p) == ["http://a.example/bowl-halla.html"]


def test_other_pages_with_the_same_rows_are_pointed_out() -> None:
    row = lambda x: f"<li class=spot><h3>{x}</h3><p class=q>Good</p></li>"
    menu = '<nav><a href="/">South</a><a href="/east/">East</a><a href="/kinds/">Kinds</a></nav>'
    served = {"http://a.example/": menu + "<ul>" + "".join(map(row, "abc")) + "</ul>", "http://a.example/east/": menu + "<ul>" + "".join(map(row, "defg")) + "</ul>",
              "http://a.example/kinds/": menu + "<ul><li class=spot>Lake<li class=spot>River<li class=spot>Sea</ul>"}
    f = type("F", (), {"pages": served, "robots": None, "get": lambda self, u: served[u]})()
    parser = type("P", (), {"ROWS": "li.spot", "read_lists": ["http://a.example/"]})()
    assert scout.other_lists(f, parser, "http://a.example/") == ["http://a.example/east/"]


def test_a_page_filled_by_its_scripts_shows_its_data_to_the_reader() -> None:
    import witness
    html = '<main><h1>Lamp</h1></main><script id="__NEXT_DATA__" type="application/json">{"props": {"pageProps": {"product": {"name": "Lamp", "sku": "LM-20", "amount": 4500, "image": "http://a.example/x.jpg"}}}}</script>'
    text = witness.shown({"url": "u", "title": "Lamp", "price": 45.0, "style_ref": "LM-20"}, {"u": html}, None, [])
    assert "LM-20" in text and "4500" in text and "x.jpg" not in text
    html = "<main><h1>Lamp</h1><p>€45.00</p><p>LM-20</p></main>" + html[html.index("<script"):]
    assert "script" not in witness.shown({"url": "u", "title": "Lamp", "price": 45.0, "style_ref": "LM-20"}, {"u": html}, None, [])


def test_every_currency_is_seen_and_words_are_not() -> None:
    from pages import money
    read = {"Rp 441.000": (441000, "IDR"), "12.890,00 RSD": (12890, "RSD"), "RM 45.90": (45.9, "MYR"), "S/ 89.90": (89.9, "PEN"), "₱1,250.00": (1250, "PHP"), "35,00 лв.": (35, "BGN"), "NZ$45": (45, "NZD")}
    assert {k: money(k)[0] for k in read} == read
    assert [money(x) for x in ("TOP 10", "ALL 50", "5 KM", "XS 20")] == [[], [], [], []]


def test_what_is_saved_or_said_in_a_banner_is_not_the_price() -> None:
    p = Page("<body><div>Free delivery over €60.00</div><main><h1>Boot</h1><p>Old price: <strike>€90.00</strike><br>Now: <b>€70.00</b><br>You save: €20.00</p></main></body>", "http://a.example/p/1")
    assert p.prices() == (70, 90, "EUR")


def test_one_menu_for_color_and_size() -> None:
    p = page("<label for=v>Color / Size</label><select id=v><option>Moss / Small - €24.00</option><option>Moss / Large - €24.00</option></select>")
    assert (p.options("colors"), p.options("sizes")) == (["Moss"], ["Small", "Large"])


def test_a_store_is_not_cut_down_to_a_few_columns() -> None:
    assert scout.is_store(["title", "price"]) and scout.is_store(["name", "price", "size", "availability"])
    assert not scout.is_store(["title", "company", "salary"]) and not scout.is_store(["address", "rent", "rooms"]) and not scout.is_store(["title", "price", "bedrooms"])


def test_a_list_page_that_was_skipped_is_named() -> None:
    from types import SimpleNamespace
    link = lambda *paths: "<body>" + "".join(f"<a href='{x}'>x</a>" for x in paths) + "</body>"  # noqa: E731
    base, names = "http://a.example/people", ("botany", "music", "history", "fine-art")
    pages = {f"{base}/{n}": link(*(f"/people/{n}/{i}" for i in "abcd")) for n in names} | {base: link(*(f"/people/{n}" for n in names), "/people/help"), f"{base}/help": link("/")}
    known = {u: t for u, t in pages.items() if u in (base, f"{base}/botany")}
    f = SimpleNamespace(pages=known, robots=None, get=pages.__getitem__)
    parser = SimpleNamespace(LISTS=["/people/botany", "/people/music", "/people/history"], LINKS=r"/people/(?:botany|music|history)/[^/?#]+")
    assert scout.other_lists(f, parser, base) == [f"{base}/fine-art"]


def test_the_standard_price_beside_a_final_one_is_the_old_one() -> None:
    p = Page("<body><h1>Mug</h1><span class='price-standard'><span>€850</span></span><strong class='price-final'>€640</strong></body>", "http://a.example/mug/")
    assert p.prices()[:2] == (640, 850)
    assert Page("<body><h1>Mug</h1><span class='price-standard'>€850</span></body>", "http://a.example/mug/").prices()[0] == 850


def test_a_page_with_only_a_delivery_banner_has_no_price() -> None:
    assert Page("<body><div>Free delivery on orders over €500.00</div><h1>Our shop</h1><p>Open daily.</p></body>", "http://a.example/pages/shop").prices()[0] is None


def test_the_second_reading_shows_the_page_not_the_themes_settings() -> None:
    """A page that says it all keeps its text, though the record carries stock codes and tags nobody sees and a script holds JSON."""
    import witness
    url = "http://a.example/p/coat"
    page = ('<html><body><main><h1>Wool coat</h1><p>99,95 €</p><p>Color: Black</p></main><script>Shopify.theme = {"name": "Theme/main", "id": 177, "schema_name": "Apollo", "schema_version": "1.0.0", "role": "main"};</script>'
            "</body></html>")
    record = {"title": "Wool coat", "price": 99.95, "colors": ["Black"], "url": url, "skus": [f"C-{i}" for i in range(9)], "tags": ["w26", "new-in", "outer"]}
    said = witness.shown(record, {url: page}, None, [])
    assert "99,95 €" in said and "Theme/main" not in said
