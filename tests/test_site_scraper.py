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

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/ecommerce-research/scripts"))
import browser  # noqa: E402
import scout  # noqa: E402
from dom import dom  # noqa: E402
from general import next_page  # noqa: E402
from pages import Page, number  # noqa: E402


class Site:
    """`pages` maps a path to its text; every request is written down."""

    def __init__(self) -> None:
        self.pages: dict[str, str] = {}
        self.asked: list[tuple[str, str]] = []
        site = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                site.asked.append((self.command, self.path))
                body = site.pages.get(self.path)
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


def run(folder: Path, *args: str) -> tuple[int, str]:
    out = io.StringIO()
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
