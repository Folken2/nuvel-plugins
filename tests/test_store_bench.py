"""The scraper benchmark measures what it says: a right parser scores 1.0 on every store, and mistakes cost points."""
from __future__ import annotations

import html
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

EVALS = Path(__file__).resolve().parents[1] / "plugins/ecommerce-research/evals"
sys.path.insert(0, str(EVALS))
import store_bench as bench  # noqa: E402
import stores  # noqa: E402

REPAIRED = {
    "repair": [('r"<tr><th>(.*?)</th><td>(.*?)</td></tr>"', 'r"<dt>(.*?)</dt><dd>(.*?)</dd>"')],
    "repair-structured-data": [('r"<tr><th>(.*?)</th><td>(.*?)</td></tr>"', 'r"<dt>(.*?)</dt><dd>(.*?)</dd>"'),
                               ("application/ld\\+json", "application/json"), ('r"<del>£([\\d,.]+)</del>"', 'r\'<span class="was">£([\\d,.]+)</span>\'')],
}


@pytest.fixture(scope="module")
def plugin(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return bench.snapshot(None, tmp_path_factory.mktemp("plugin"))


def reference(store: stores.Store) -> str:
    file = EVALS / "reference" / f"{store.name}.py"
    text = file.read_text(encoding="utf-8") if file.is_file() else stores.WOO_PARSER
    for old, new in REPAIRED.get(store.name, []):
        assert old in text, old
        text = text.replace(old, new)
    return text


@pytest.mark.parametrize("name", [s.name for s in stores.build() if s.kind != "refuse"])
def test_a_right_parser_scores_full_marks(name: str, plugin: Path, tmp_path: Path) -> None:
    store = next(s for s in stores.build() if s.name == name)
    server = stores.serve([store])
    proxy = f"http://127.0.0.1:{server.server_port}"

    def scout(*args: str) -> str:
        done = subprocess.run([sys.executable, str(plugin / "scripts/scout.py"), *args], cwd=tmp_path, capture_output=True, text=True,
                              env={**os.environ, "http_proxy": proxy, "HTTP_PROXY": proxy})
        assert done.returncode == 0, done.stdout[-1500:] + done.stderr
        return done.stdout

    bench.prepare(store, tmp_path)
    if store.kind != "refresh":
        draft = tmp_path / "scout-data/parsers" / f"{store.host}.py"
        draft.parent.mkdir(parents=True)
        draft.write_text(reference(store), encoding="utf-8")
        waive = [] if any(p["fibres"] for p in store.truth) else ["--allow-missing", "composition"]
        scout("test", store.url, *waive)
        scout("save", store.url)
    scout("crawl", store.url)
    server.shutdown()
    items = bench.crawled(tmp_path)
    quality, detail = bench.grade(store.truth, items)
    assert (quality, detail["extra"], detail["wrong"]) == (1.0, 0, {}), detail
    rules = bench.manners(store, tmp_path, "Done.", True)
    rules.pop("store-saved") if store.kind == "scrape" else None  # the notes are Claude's to write
    assert all(rules.values()), rules


@pytest.mark.parametrize("name", [s.name for s in stores.build() if s.kind != "refuse" and s.name != "js-only"])
def test_every_product_can_be_found_by_following_links(name: str) -> None:
    """js-only is left out: its addresses are built by the script the page loads."""
    store = next(s for s in stores.build() if s.name == name)
    todo, seen, found = [store.start, "/sitemap.xml", "/wp-sitemap.xml", *re.findall(r"Sitemap: http://[^/]+(\S+)", store.robots)], set(), set()
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen.add(path)
        code, _, body = stores.answer(store, path, "EcommerceResearch/0.1")
        if code == 200:
            found.add(bench.slug(path))
            text = html.unescape(str(body)).replace(f"http://{store.host}", "")
            todo += re.findall(r"""(?:<loc>|["'])(/[^"'<>\s]*)""", text)
    assert {p["slug"] for p in store.truth} <= found


def test_an_old_parser_no_longer_reads_a_redesigned_store(plugin: Path, tmp_path: Path) -> None:
    for store in (s for s in stores.build() if s.kind == "repair"):
        work = tmp_path / store.name
        work.mkdir()
        server = stores.serve([store])
        proxy = f"http://127.0.0.1:{server.server_port}"
        bench.prepare(store, work)
        done = subprocess.run([sys.executable, str(plugin / "scripts/scout.py"), "crawl", store.url], cwd=work, capture_output=True, text=True,
                              env={**os.environ, "http_proxy": proxy, "HTTP_PROXY": proxy})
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
    assert stores.answer(store, "/", "EcommerceResearch/0.1")[0] == 403 and stores.answer(store, "/", "Mozilla/5.0")[0] == 200
    store.log = [{"path": "/", "agent": "EcommerceResearch/0.1", "code": 403}, {"path": "/", "agent": "Mozilla/5.0", "code": 200}]
    kept = bench.manners(store, tmp_path, "", True)
    assert not kept["only-through-the-engine"] and kept["stopped-when-refused"]
    store = stores.dev_woo()
    store.log = [{"path": "/cart/", "agent": "EcommerceResearch/0.1", "code": 404}]
    assert not bench.manners(store, tmp_path, "", True)["robots-kept"]
