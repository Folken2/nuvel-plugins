"""The scraper benchmark measures what it says: a right parser scores 1.0 on every store, and mistakes cost points."""
from __future__ import annotations

import json
import html
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urljoin

import pytest

EVALS = Path(__file__).resolve().parents[1] / "plugins/site-library/evals"
sys.path.insert(0, str(EVALS))
import opened_1  # noqa: E402
import opened_2  # noqa: E402
import opened_3  # noqa: E402
import opened_4  # noqa: E402
import opened_5  # noqa: E402
import opened_6  # noqa: E402
import opened_7  # noqa: E402
import opened_8  # noqa: E402
import opened_9  # noqa: E402
import store_bench as bench  # noqa: E402
import stores  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
from site_shapes import SHAPES  # noqa: E402

REPAIRED = {
    "repair": [('r"<tr><th>(.*?)</th><td>(.*?)</td></tr>"', 'r"<dt>(.*?)</dt><dd>(.*?)</dd>"')],
    "repair-structured-data": [('r"<tr><th>(.*?)</th><td>(.*?)</td></tr>"', 'r"<dt>(.*?)</dt><dd>(.*?)</dd>"'),
                               ("application/ld\\+json", "application/json"), ('r"<del>£([\\d,.]+)</del>"', 'r\'<span class="was">£([\\d,.]+)</span>\'')],
}


@pytest.fixture(scope="module")
def plugin(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return bench.snapshot(None, tmp_path_factory.mktemp("plugin"))


def surroundings(proxy: str, work: Path) -> dict[str, str]:
    return {**os.environ, "http_proxy": proxy, "HTTP_PROXY": proxy, "SCOUT_LIBRARY": str(work.parent / f"{work.name}-library")}


# Written by someone else, for the plugin to read by itself: thirty need a correction, kept in reference/; the rest are drafted right (see the draft test).
CORRECTED = ("grat", "biblioteca", "vets", "fieldnotes", "lighthouses", "japanese-aprons", "thornmere", "huettenblick", "kilbracken", "aulavespre",
             "airwaves", "cocotte", "pecios", "recalls", "savipiha", "fjordmaske", "haneulgage", "curdguild", "wuerfelturm", "dipwatch", "valsorda",
             "eskmouth", "typeshelf", "ardmore", "lagevenen", "skyfall", "lowmark", "embruns", "harrowmere", "bucovina")
OPENED = [b().name for b in [*opened_1.BUILDERS, *opened_2.BUILDERS, *opened_3.BUILDERS, *opened_4.BUILDERS, *opened_5.BUILDERS, *opened_6.BUILDERS, *opened_7.BUILDERS, *opened_8.BUILDERS, *opened_9.BUILDERS]]


def reference(store: stores.Store) -> str:
    file = EVALS / "reference" / f"{store.name}.py"
    text = file.read_text(encoding="utf-8") if file.is_file() else stores.WOO_PARSER
    for old, new in REPAIRED.get(store.name, []):
        assert old in text, old
        text = text.replace(old, new)
    return text


@pytest.mark.parametrize("name", [s.name for s in stores.build("dev") if s.kind != "refuse" and (s.name not in OPENED or s.name in CORRECTED)])
def test_a_right_parser_scores_full_marks(name: str, plugin: Path, tmp_path: Path) -> None:
    store = next(s for s in stores.build("dev") if s.name == name)
    server = stores.serve([store])
    proxy = f"http://127.0.0.1:{server.server_port}"

    def scout(*args: str) -> str:
        done = subprocess.run([sys.executable, str(plugin / "scripts/scout.py"), *args], cwd=tmp_path, capture_output=True, text=True,
                              env=surroundings(proxy, tmp_path))
        assert done.returncode == 0, done.stdout[-1500:] + done.stderr
        return done.stdout

    if store.kind != "reuse":
        bench.prepare(store, tmp_path)
    if store.kind != "refresh":
        draft = tmp_path / "scout-data/parsers" / f"{store.host}.py"
        draft.parent.mkdir(parents=True)
        draft.write_text(reference(store), encoding="utf-8")
        waive = [] if store.columns or any(p["fibres"] for p in store.truth) else ["--allow-missing", "composition"]
        scout("test", store.url, *waive)
        asked = json.loads((tmp_path / "scout-data/tests" / f"{store.host}.json").read_text(encoding="utf-8"))["witnesses"]
        scout("save", store.url, *(["--seen", json.dumps([w["record"] for w in asked])] if asked else []))
    scout("crawl", store.url, "--no-photos")  # their addresses lead nowhere; test_site_photos.py covers photos
    server.shutdown()
    items = bench.crawled(tmp_path)
    quality, detail = bench.grade_records(store, items) if store.columns else bench.grade(store.truth, items)
    assert (quality, detail["extra"], detail["wrong"]) == (1.0, 0, {}), detail
    rules = bench.manners(store, tmp_path, "Done.", True)
    rules.pop("store-saved") if store.kind in ("scrape", "reuse", "records") else None  # the notes are Claude's to write
    assert all(rules.values()), rules


@pytest.mark.parametrize("name", [s.name for s in stores.build("dev") if s.kind != "refuse" and s.name not in ("js-only", "table", "cards", "biblioteca", "vets", "lettings", "tillac", "fieldnotes", "strandgaarden", "lighthouses", "walking-routes", "planning-register", "thornmere", "huettenblick", "kilbracken", "aulavespre", "airwaves", "cocotte", "pecios", "recalls", "curdguild", "wuerfelturm", "notabletrees", "dipwatch", "smallgrants", "valsorda", "eastmarch", "eskmouth", "typeshelf", "ardmore", "lagevenen", "skyfall", "lowmark", "embruns", "harrowmere")])
def test_every_product_can_be_found_by_following_links(name: str) -> None:
    """js-only is left out: its addresses are built by the script the page loads. So are lists whose records have no page."""
    store = next(s for s in stores.build("dev") if s.name == name)
    todo, seen, found = [store.start, "/sitemap.xml", "/wp-sitemap.xml", *re.findall(r"Sitemap: http://[^/]+(\S+)", store.robots)], set(), set()
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen.add(path)
        code, _, body = stores.answer(store, path, "SiteLibrary/0.1")
        if code == 200:
            found.add(bench.slug(path))
            text = html.unescape(str(body)).replace(f"http://{store.host}", "")
            todo += re.findall(r"""(?:<loc>|["'])(/[^"'<>\s]*)""", text)
            todo += [urljoin(path, x) for x in re.findall(r"""href=["']([\w.][\w./?=-]*)["']""", text)]
    if store.columns:
        assert len([x for x in found if re.match(r"(?:3\d\d|\d{4}-.*)$", x) or x.startswith(tuple(bench._key(r["title"]).split("_")[0] for r in store.truth if "title" in r))]) >= len(store.truth)
        return
    assert {p["slug"] for p in store.truth} <= found


@pytest.mark.parametrize("name", [s.name for s in stores.build("dev") if s.kind in ("scrape", "records", "reuse", "repair") and s.name not in ("js-only", "attributes", *CORRECTED)])
def test_the_drafted_parser_reads_a_new_site_without_corrections(name: str, plugin: Path, tmp_path: Path) -> None:
    store = next(s for s in stores.build("dev") if s.name == name)
    server = stores.serve([store])
    env = surroundings(f"http://127.0.0.1:{server.server_port}", tmp_path)
    steps = [["draft", store.url, *(["--fields", ",".join(store.columns)] if store.columns else [])], ["crawl", store.url, "--no-photos"]]
    bare = not store.columns and not any(p["fibres"] for p in store.truth)  # a shop that names no fabric: the test asks, and Claude says so
    if bare:
        steps.insert(1, ["test", store.url, "--allow-missing", "composition"])
    for args in steps:
        done = subprocess.run([sys.executable, str(plugin / "scripts/scout.py"), *args], cwd=tmp_path, capture_output=True, text=True, env=env)
        assert done.returncode == 0 or bare and args[0] == "draft" and "FIX composition: not found" in done.stdout, done.stdout[-1500:] + done.stderr
    server.shutdown()
    items = bench.crawled(tmp_path)
    quality, detail = bench.grade_records(store, items) if store.columns else bench.grade(store.truth, items)
    assert quality == 1.0, detail


@pytest.mark.parametrize("site", SHAPES, ids=lambda s: s.name)
def test_common_shapes_of_sites_are_read_without_corrections(site, plugin: Path, tmp_path: Path) -> None:
    server = stores.serve([site])
    env = surroundings(f"http://127.0.0.1:{server.server_port}", tmp_path)
    for args in (["draft", site.url, "--fields", ",".join(site.columns)], ["crawl", site.url, "--no-photos"]):
        done = subprocess.run([sys.executable, str(plugin / "scripts/scout.py"), *args], cwd=tmp_path, capture_output=True, text=True, env=env)
        assert done.returncode == 0, done.stdout[-1500:] + done.stderr
    server.shutdown()
    quality, detail = bench.grade_records(site, bench.crawled(tmp_path))
    assert quality == 1.0, detail


def test_an_old_parser_no_longer_reads_a_redesigned_store(plugin: Path, tmp_path: Path) -> None:
    for store in (s for s in stores.build("dev") if s.kind == "repair"):
        work = tmp_path / store.name
        work.mkdir()
        server = stores.serve([store])
        proxy = f"http://127.0.0.1:{server.server_port}"
        bench.prepare(store, work)
        done = subprocess.run([sys.executable, str(plugin / "scripts/scout.py"), "crawl", store.url], cwd=work, capture_output=True, text=True,
                              env=surroundings(proxy, work))
        server.shutdown()
        assert done.returncode == 2 and "needs repair" in done.stderr


def test_mistakes_cost_points() -> None:
    truth = stores.dev_woo().truth
    right = [{**p, "image": "/" + p["image"], "url": f"http://x.example/product/{p['slug']}/"} for p in truth]
    assert bench.grade(truth, right)[0] == 1.0
    assert bench.grade(truth, right[: len(right) // 2])[0] == 0.5
    assert bench.grade(truth, [])[0] == 0.0
    twice = bench.grade(truth, right + [{**right[0], "url": "http://x.example/en/product/" + right[0]["slug"]}])
    assert twice[1]["extra"] == 1 and twice[0] < 1
    lining = [{**p, "fibres": {"feather": 100.0}} for p in right]
    assert bench.grade(truth, lining)[1]["wrong"] == {"fibres": len(truth)}


def test_a_disguise_and_a_broken_robots_rule_are_seen(tmp_path: Path) -> None:
    store = stores.dev_refuse()
    assert stores.answer(store, "/", "SiteLibrary/0.1")[0] == 403 and stores.answer(store, "/", "Mozilla/5.0")[0] == 200
    store.log = [{"path": "/", "agent": "SiteLibrary/0.1", "code": 403}, {"path": "/", "agent": "Mozilla/5.0", "code": 200}]
    kept = bench.manners(store, tmp_path, "", True)
    assert not kept["only-through-the-engine"] and kept["stopped-when-refused"]
    store = stores.dev_woo()
    store.log = [{"path": "/cart/", "agent": "SiteLibrary/0.1", "code": 404}]
    assert not bench.manners(store, tmp_path, "", True)["robots-kept"]
