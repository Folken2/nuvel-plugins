"""The photos of a crawl: which are downloaded, from where, and what happens when a host refuses or answers something else."""
from __future__ import annotations

import csv
from pathlib import Path

import pytest
from test_site_scraper import Site, run, site  # noqa: F401  (`site` is a fixture)

import photos
import scout

JPG, PNG = "\xff\xd8\xff" + "j" * 200, "\x89PNG\r\n\x1a\n" + "p" * 200


@pytest.fixture
def cdn(site: Site, monkeypatch: pytest.MonkeyPatch):  # noqa: F811
    """A second host, reached as `localhost`, that counts as a public one."""
    monkeypatch.setattr(photos, "public", lambda host: True)
    s = Site()
    s.url = s.url.replace("127.0.0.1", "localhost")
    yield s
    s.server.shutdown()
    s.server.server_close()


@pytest.fixture(autouse=True)
def bytes_as_written(monkeypatch: pytest.MonkeyPatch) -> None:
    """The made-up sites hold text; a picture's text stands for its bytes."""
    real = scout.Fetcher._once

    def once(self: scout.Fetcher, url: str):
        body, charset, location = real(self, url)
        return (body.decode().encode("latin-1") if isinstance(self, photos.Photos) and "robots" not in url else body), charset, location
    monkeypatch.setattr(scout.Fetcher, "_once", once)


def homes(site: Site, picture: str, n: int = 24) -> None:  # noqa: F811
    site.pages["/homes"] = "<main><h1>Homes</h1>" + "".join(f'<li><a href="/home/{i}-flat">Flat {i}</a></li>' for i in range(n)) + "</main>"
    for i in range(n):
        site.pages[f"/home/{i}-flat"] = f'<main><h1>Flat {i}</h1><img src="{picture.format(i=i)}"><dl><dt>City</dt><dd>Kiel</dd><dt>Rent</dt><dd>€{i + 400}</dd></dl></main>'


def crawl(site: Site, folder: Path, *extra: str, fields: str = "title,city,rent,image") -> str:  # noqa: F811
    code, out = run(folder, "draft", site.url + "/homes", "--fields", fields)
    assert code == 0, out
    code, out = run(folder, "crawl", site.url + "/homes", *extra)
    assert code == 0, out
    return out


def table(folder: Path) -> list[dict[str, str]]:
    with open(next((folder / "reports").glob("*.csv")), encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def test_each_record_gets_its_photo_once(site: Site, tmp_path: Path) -> None:  # noqa: F811
    homes(site, "/img/{i}.jpg")
    site.pages.update({f"/img/{i}.jpg": JPG + str(i) for i in range(24)})
    out = crawl(site, tmp_path)
    assert "24 of 24 photos" in out
    for r in table(tmp_path):
        i = r["title"].split()[-1]
        assert Path(r["image_file"]).name.startswith(f"flat-{i}-")
        assert (tmp_path / r["image_file"]).read_bytes().endswith(b"j" + i.encode())
    site.asked.clear()
    assert run(tmp_path, "crawl", site.url + "/homes")[0] == 0
    assert not [p for _, p in site.asked if p.startswith("/img/")]


def test_photos_can_be_left_out_and_fetched_later(site: Site, tmp_path: Path) -> None:  # noqa: F811
    homes(site, "/img/{i}.png")
    site.pages.update({f"/img/{i}.png": PNG + str(i) for i in range(24)})
    crawl(site, tmp_path, "--no-photos")
    assert not (tmp_path / "images").exists()
    assert {r["image_file"] for r in table(tmp_path)} == {""}
    site.asked.clear()
    code, out = run(tmp_path, "photos", site.url + "/homes")
    assert code == 0, out
    assert all(r["image_file"].endswith(".png") for r in table(tmp_path))
    assert not [p for _, p in site.asked if p.startswith("/home/")], "the records were read again"


def test_no_image_column_no_photos(site: Site, tmp_path: Path) -> None:  # noqa: F811
    homes(site, "/img/{i}.jpg")
    assert "Downloading" not in crawl(site, tmp_path, fields="title,city,rent")
    assert "image_file" not in table(tmp_path)[0]
    assert run(tmp_path, "photos", site.url + "/homes")[0] == 2


def test_another_host_follows_its_own_robots(site: Site, cdn: Site, tmp_path: Path) -> None:  # noqa: F811
    homes(site, cdn.url + "/open/{i}.jpg")
    cdn.pages.update({f"/open/{i}.jpg": JPG + str(i) for i in range(24)})
    assert "24 of 24 photos" in crawl(site, tmp_path / "a")
    cdn.pages["/robots.txt"] = "User-agent: *\nDisallow: /open"
    cdn.asked.clear()
    out = crawl(site, tmp_path / "b")
    assert "PHOTOS REFUSED by localhost: robots.txt disallows" in out and "0 of 24 photos" in out
    assert [p for _, p in cdn.asked] == ["/robots.txt"]
    assert len(table(tmp_path / "b")) == 24


def test_a_page_cannot_send_us_into_the_private_network(site: Site, tmp_path: Path) -> None:  # noqa: F811
    inside = Site()
    homes(site, inside.url.replace("127.0.0.1", "localhost") + "/admin/{i}.jpg")
    out = crawl(site, tmp_path)
    inside.server.shutdown()
    inside.server.server_close()
    assert "inside a private network" in out and not inside.asked


@pytest.mark.parametrize("host", ["10.0.0.1", "169.254.169.254", "127.0.0.1", "192.168.1.1", "localhost"])
def test_private_addresses(host: str) -> None:
    assert not photos.public(host)


def test_an_error_page_is_not_a_photo_and_a_shared_one_is_pointed_out(site: Site, tmp_path: Path) -> None:  # noqa: F811
    homes(site, "/img/{i}.jpg")
    site.pages.update({f"/img/{i}.jpg": "<html>Please wait</html>" * 9 if i == 3 else JPG for i in range(24)})
    out = crawl(site, tmp_path / "a")
    assert "23 of 24 photos" in out and "Not a picture" in out
    homes(site, "/img/none.jpg")
    site.pages["/img/none.jpg"] = JPG
    assert "24 of 24 records have the same picture" in crawl(site, tmp_path / "b")


def test_missing_photos_stop_the_download_not_the_crawl(site: Site, tmp_path: Path) -> None:  # noqa: F811
    homes(site, "/img/{i}.jpg", 40)
    out = crawl(site, tmp_path)
    assert "PHOTOS STOPPED: 20 in a row failed" in out and "photos URL" not in out
    assert sum(p.startswith("/img/") for _, p in site.asked) == 20
    assert len(table(tmp_path)) == 40


def test_shopify_is_asked_for_a_size_on_the_stores_own_address(tmp_path: Path) -> None:
    album = photos.Photos("https://shop.example/", tmp_path)
    url = "https://cdn.shopify.com/s/files/1/2/files/coat.jpg?v=12&crop=center"
    assert album._sized(url, "https://shop.example/products/coat") == "https://shop.example/cdn/shop/files/coat.jpg?v=12&width=1200"
    album.mirror = False
    assert album._sized(url, "https://shop.example/products/coat") == "https://cdn.shopify.com/s/files/1/2/files/coat.jpg?v=12&width=1200"


def test_a_parser_cannot_import_the_photo_downloader() -> None:
    import sandbox
    with pytest.raises(sandbox.UnsafeParser):
        sandbox.check("from photos import Photos", "x.py")


def test_the_comparison_page_uses_the_photos_of_the_crawl(site: Site, cdn: Site, tmp_path: Path) -> None:  # noqa: F811
    image = pytest.importorskip("PIL.Image")
    import io
    import json

    import page
    raw = io.BytesIO()
    image.new("RGB", (40, 60), "red").save(raw, "PNG")
    for name in ("a", "b"):
        cdn.pages[f"/{name}.png"] = raw.getvalue().decode("latin-1")
    db = scout.open_db(tmp_path)
    for n, (key, start, picture) in enumerate((("own.example", site.url + "/", cdn.url + "/a.png"), ("rival.example", site.url + "/r", cdn.url + "/b.png")), 1):
        product = {"title": "Coat", "url": start + "p", "image": picture, "price": 10.0, "price_original": None, "discount_pct": 0, "currency": "EUR",
                   "available": True, "category": "Coats", "colors": [], "composition": None, "fibres": {}}
        db.execute("INSERT INTO run VALUES(?,?,?,?,?,?)", (n, key, start, "x", "2026-01-01", "2026-01-01"))
        db.execute("INSERT INTO item(run_id,url,status,data) VALUES(?,?,?,?)", (n, start + "p", "ok", json.dumps(product)))
    photos.Photos(site.url + "/", tmp_path, "own.example").take(cdn.url + "/a.png", site.url + "/p", "Coat")
    cdn.asked.clear()
    cdn.pages["/robots.txt"] = "User-agent: *\nDisallow: /b.png"
    made = page.build(db, tmp_path, "own.example", "rival.example", {}, {}, {}, "en", log=lambda *a, **k: None)
    assert "sheet-0.webp" in made["files"] and made["products"] == 2
    assert len(made["without_photo"]) == 1 and "robots.txt" in made["without_photo"][0]
    assert [p for _, p in cdn.asked] == ["/robots.txt"]
