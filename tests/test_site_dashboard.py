"""What the user gets of a crawl: the dashboard of one site, and the table when asked for."""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import pytest
from test_site_scraper import Site, run, site  # noqa: F401  (`site` is a fixture)

import scout
import table


def picture(color: str) -> bytes:
    image, raw = pytest.importorskip("PIL.Image"), io.BytesIO()
    image.new("RGB", (40, 60), color).save(raw, "PNG")
    return raw.getvalue()


def data(folder: Path) -> dict:
    return json.loads(next((folder / "dashboards").glob("*/data.json")).read_text(encoding="utf-8"))


def test_a_site_that_is_no_store(site: Site, tmp_path: Path) -> None:  # noqa: F811
    pytest.importorskip("PIL")
    site.pages["/jobs"] = "<main><h1>Jobs</h1>" + "".join(f'<li><a href="/job/{i}-nurse">Nurse {i}</a></li>' for i in range(24)) + "</main>"
    for i in range(24):
        site.pages[f"/job/{i}-nurse"] = f"<main><h1>Nurse {i}</h1><dl><dt>City</dt><dd>{('Kiel', 'Bonn')[i % 2]}</dd><dt>Reference</dt><dd>N-{i + 400}</dd></dl></main>"
    url = site.url + "/jobs"
    code, out = run(tmp_path, "dashboard", url)
    assert code == 2 and "No finished crawl" in out
    assert run(tmp_path, "draft", url, "--fields", "title,city,reference")[0] == 0
    assert run(tmp_path, "crawl", url)[0] == 0
    code, out = run(tmp_path, "dashboard", url, "--lang", "en")
    assert code == 0, out
    made = data(tmp_path)
    assert len(made["products"]) == 24 and len(made["sites"]) == 1 and made["currency"] is None
    assert {x["key"]: sorted(x["filter"]) for x in made["fields"]} == {"city": ["Bonn", "Kiel"], "reference": []}
    first = next(p for p in made["products"] if p["t"] == "Nurse 3")
    assert first["f"] == {"city": "Bonn", "reference": "N-403"} and first["u"].endswith("/job/3-nurse")


def test_a_store_alone_with_its_galleries(tmp_path: Path) -> None:
    import page
    import photos
    shop, db = "http://shop.example/", scout.open_db(tmp_path)
    db.execute("INSERT INTO run VALUES(1,'shop.example',?,'x','2026-01-01','2026-01-01')", (shop,))
    for i in range(8):
        shots = [f"{shop}{i}-{n}.png" for n in range(3)]
        item = {"title": f"Coat {i}", "url": f"{shop}p{i}", "image": shots[0], "images": [*shots, shop + "sizes.png"], "price": None if i == 7 else 10.0 + i, "price_original": None, "discount_pct": 0,
                "currency": "EUR", "available": True, "category": "Coats", "colors": ["Azul marino" if i % 2 else "Xyz"], "composition": None, "fibres": {}}
        db.execute("INSERT INTO item(run_id,url,status,data) VALUES(1,?,'ok',?)", (item["url"], json.dumps(item)))
        for u in [*shots, shop + "sizes.png"]:
            folder = tmp_path / "images" / "shop.example"
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"coat-{photos.hashlib.sha256(u.encode()).hexdigest()[:12]}.png").write_bytes(picture("red"))
    made = page.build(db, tmp_path, "shop.example", None, {}, {}, {}, "es", url=shop, out=tmp_path / "dashboards" / "shop.example", log=lambda *a, **k: None)
    assert made["products"] == 8 and not made["without_photo"] and made["no_color_swatch"] == ["Xyz"]
    got = data(tmp_path)
    assert all(p["im"] and len(p["more"]) == 2 for p in got["products"]), "its own photos, without the size guide every product shows"
    places = [tuple(x) for p in got["products"] for x in [p["im"], *p["more"]]]
    assert len(set(places)) == 24
    assert {tuple(p["im"])[0] for p in got["products"]} == {0}, "the main photos come first"
    assert {c["name"]: c["css"] for c in got["colors"]} == {"Azul marino": "#1f2f56", "Xyz": None}


def test_an_excel_file(tmp_path: Path) -> None:
    rows = [{"title": "Coat & hat", "price": 19.5, "colors": {"wool": 60.0, "silk": 40.5}, "ok": True}, {"title": "=HYPERLINK(1)", "price": None, "colors": ["Red", "Blue"], "ok": False}]
    table.write_xlsx(tmp_path / "a.xlsx", rows, ["title", "price", "colors", "ok"])
    with zipfile.ZipFile(tmp_path / "a.xlsx") as z:
        parts = {n: ElementTree.fromstring(z.read(n)) for n in z.namelist()}
    sheet, ns = parts["xl/worksheets/sheet1.xml"], "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    cells = {c.get("r"): "".join(c.itertext()) for c in sheet.iter(ns + "c")}
    assert cells == {"A1": "title", "B1": "price", "C1": "colors", "D1": "ok", "A2": "Coat & hat", "B2": "19.5", "C2": "wool 60; silk 40.5", "D2": "1", "A3": "=HYPERLINK(1)", "C3": "Red; Blue", "D3": "0"}
    assert not list(sheet.iter(ns + "f")), "text from a site became a formula"
