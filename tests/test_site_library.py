import io, json, os, sys, tempfile, threading, unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/site-library/scripts"))
import scout

PARSER = '''
class Parser:
    def __init__(self, fetch): self.fetch = fetch
    def discover(self, url): return [url + f"p{i}" for i in range(30)]
    def parse(self, url):
        self.fetch.get(url)
        return dict(title="t" + url, price=10.0, price_original=10.0, currency="EUR", image="i", category="c", colors=["x"],
                    composition="100% Lana", style_ref=url[-3:], available=True, sizes=[], sizes_available=[])
    def banners(self, url): return []
'''


class Site(BaseHTTPRequestHandler):
    hits, broken, throttle, missing, body = {}, set(), set(), set(), b"ok"

    def do_GET(self):
        Site.hits[self.path] = Site.hits.get(self.path, 0) + 1
        if self.path == "/away":
            self.send_response(302); self.send_header("Location", "http://example.com/"); self.end_headers(); return
        if self.path == "/sneaky":
            self.send_response(302); self.send_header("Location", "/secret/x"); self.end_headers(); return
        if self.path in Site.throttle:
            self.send_response(429); self.send_header("Retry-After", "0"); self.end_headers(); return
        if self.path in Site.missing:
            self.send_response(404); self.end_headers(); return
        if self.path in Site.broken:
            self.send_response(400); self.end_headers(); return
        self.send_response(200); self.end_headers()
        self.wfile.write(b"User-agent: *\nDisallow: /secret" if self.path == "/robots.txt" else Site.body)

    def log_message(self, *a): pass


class RobotsTest(unittest.TestCase):
    def test_wildcards_and_longest_match(self):
        r = scout.Robots("User-agent: *\nAllow: /\nDisallow: /account\nAllow: /account/login\nDisallow: /collections/*sort_by*\nDisallow: /*.pdf$\n\nUser-agent: ClaudeBot\nDisallow: /")
        for path, ok in {"/": True, "/account": False, "/account/login": True, "/collections/a?page=2": True,
                         "/collections/a?sort_by=x": False, "/a.pdf": False, "/a.pdf?x": True}.items():
            self.assertEqual(r.allowed("https://s.com" + path), ok, path)

    def test_own_group_replaces_star(self):
        r = scout.Robots("User-agent: *\nAllow: /\nUser-agent: Other\nUser-agent: SiteLibrary\nCrawl-delay: 7\nDisallow: /")
        self.assertFalse(r.allowed("https://s.com/x"))
        self.assertEqual(r.delay, 7)


class FibresTest(unittest.TestCase):
    def test_outer_fabric_wins_over_lining(self):
        for raw, want in {
            "EXTERIOR: 100% Lana FORRO: 100% Poliéster": {"lana": 100},
            "EXTERIOR: 77% Algodón 18% Viscosa 5% Lino FORRO: 65% Poliéster 35% Algodón": {"algodón": 77, "viscosa": 18, "lino": 5},
            "55% Alpaca 45% Poliamida": {"alpaca": 55, "poliamida": 45},
            "Algodón 65%. Nylon 35% | FORRO: Algodón 100%": {"algodón": 65, "nylon": 35},
            "Poliéster reciclado 94%. Elastán 6%": {"poliéster reciclado": 94, "elastán": 6},
            "EXTERIOR Exterior: 64% Algodón 25% Lyocell 11% Cáñamo FORRO: 64% Poliéster": {"algodón": 64, "lyocell": 25, "cáñamo": 11},
            "Exterior: 100% Lana Tejido Secundario: 100% Algodón": {"lana": 100},
            "53% Algodón - 47% Elastano Tejido Secundario: 55% Poliéster": {"algodón": 53, "elastano": 47},
            "50% Lana": {}, None: {}}.items():
            self.assertEqual(scout.fibres(raw), want, raw)


class StoreCase(unittest.TestCase):
    def setUp(self):
        scout.MIN_DELAY = 0
        Site.hits, Site.broken, Site.throttle, Site.missing, Site.body = {}, set(), set(), set(), b"100% Lana"
        self.server = HTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}/"
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        os.environ["SCOUT_LIBRARY"] = str(self.dir / "library")
        (self.dir / "parsers").mkdir()
        self.parser = self.dir / "parsers" / "127.0.0.1.py"
        self.parser.write_text(PARSER)

    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.tmp.cleanup()

    def run_cli(self, *args):
        kept = max((self.dir / "tests").glob("*.json"), key=lambda f: f.stat().st_mtime, default=None)
        asked = json.loads(kept.read_text(encoding="utf-8"))["witnesses"] if kept and args[0] == "save" else []
        if asked:
            args = (*args, "--seen", json.dumps([w["record"] for w in asked]))
        buf = io.StringIO()
        err, sys.stderr = sys.stderr, io.StringIO()
        try:
            with redirect_stdout(buf):
                code = scout.main(["--workdir", str(self.dir), *args])
        finally:
            sys.stderr = err
        return code, buf.getvalue()


class CrawlTest(StoreCase):
    def test_fetcher_refuses(self):
        f = scout.Fetcher(self.url)
        for path, why in (("secret/x", scout.Blocked), ("sneaky", scout.Blocked), ("away", scout.OffSite)):
            with self.assertRaises(why, msg=path):
                f.get(self.url + path)
        self.assertNotIn("/secret/x", Site.hits)

    def test_persistent_429_stops(self):
        Site.throttle = {"/x"}
        with self.assertRaises(scout.Blocked):
            scout.Fetcher(self.url).get(self.url + "x")
        self.assertEqual(Site.hits["/x"], 3)

    def test_crawl_needs_a_test_of_this_exact_parser(self):
        self.assertEqual(self.run_cli("crawl", self.url)[0], 2)
        self.assertEqual(self.run_cli("test", self.url)[0], 0)
        self.parser.write_text(PARSER + "\n# edited")
        self.assertEqual(self.run_cli("crawl", self.url)[0], 2)

    def test_stops_then_resumes_without_refetching(self):
        self.run_cli("test", self.url)
        Site.hits.clear()
        Site.broken = {f"/p{i}" for i in range(10, 30)}
        self.assertEqual(self.run_cli("crawl", self.url)[0], 2)
        Site.broken = set()
        self.assertEqual(self.run_cli("crawl", self.url)[0], 0)
        self.assertEqual(Site.hits["/p0"], 1)
        self.assertEqual(Site.hits["/p10"], 2)
        self.assertIn("\n127.0.0.1,t", (self.dir / "reports/127.0.0.1.csv").read_text(encoding="utf-8-sig"))

    def test_report_tracks_changes_and_neutralises_formulas(self):
        self.run_cli("test", self.url); self.run_cli("crawl", self.url)
        self.parser.write_text(PARSER.replace('"t" + url', '"=HYPERLINK(1)" + url').replace("price=10.0,", "price=8.0,"))
        self.run_cli("test", self.url); self.run_cli("crawl", self.url)
        self.assertEqual(self.run_cli("report")[0], 0)
        site = json.loads((self.dir / "reports/report.json").read_text())["sites"][self.url]
        self.assertEqual(site["sale"]["median_discount_pct"], 20)
        self.assertEqual(len(site["since_last_crawl"]["price_changes"]), 30)
        self.assertIn("'=HYPERLINK", (self.dir / "reports/products.csv").read_text())


class SandboxTest(unittest.TestCase):
    def refused(self, code):
        import sandbox
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "p.py"
            p.write_text(code)
            with self.assertRaises((sandbox.UnsafeParser, ImportError, NameError), msg=code):
                sandbox.load(p)

    def test_escapes_are_refused(self):
        for code in (
            "import os", "import urllib.request", "from urllib import request", "from scout import Fetcher", "from scout import *",
            "import re\nre.enum.sys.modules['os']", "import re\nx = re", "from re import enum", "import json as j\nj.codecs.open('x')",
            "class A:\n    import re\nA.re.enum", "().__class__.__base__.__subclasses__()", "'{0.__class__}'.format(1)", "str.format_map",
            "def g(): yield\ng().gi_frame.f_back", "__builtins__", "open('x')", "eval('1')", "getattr(1, 'x')", "__import__('os')",
            "type(1).mro()", "def f(self):\n    import os", "def f(x): return x.fetch.get.__closure__",
            "import re\nre.match = lambda *a: None", "import re\ndel re.match", "import re\nfor re.match in [1]: pass",
            "import re\nre.match += 1", "from scout import HttpError\nHttpError.status = 1",
            "from scout import HttpError\ndef f(self): self.__init__ = 1"):
            self.refused(code + "\nclass Parser: pass")
        if sys.version_info >= (3, 10):
            self.refused("match 1:\n    case int(real=x): pass\nclass Parser: pass")

    def test_self_cannot_stand_for_an_engine_class(self):
        import sandbox
        from collections import Counter
        bodies = (
            "self = HttpError\nself.status = 1",
            "def f(self): self.status = 1\nf(HttpError)",
            "class A:\n    def f(self): self.status = 1\nA.f(HttpError)",
            "class A:\n    def __init__(self): self.status = 1\nA.__init__(Counter)",
            "def f(self): self.status = 1\nf(HttpError(1, 'u'))",
            "self = HttpError\nfor self.status in [1]: pass",
            "def f(self):\n    del self.most_common\nf(Counter)",
            "def __own__(x): return x", "from scout import HttpError as __own__", "def f(__own__): pass",
            "class __own__: pass", "def f():\n    global __own__", "try: pass\nexcept ValueError as __own__: pass")
        for body in bodies:
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / "p.py"
                p.write_text("from scout import HttpError\nfrom collections import Counter\n" + body + "\nclass Parser: pass")
                with self.assertRaises((sandbox.UnsafeParser, TypeError), msg=body):
                    sandbox.load(p)
        self.assertFalse(hasattr(scout.HttpError, "status"))
        self.assertTrue(hasattr(Counter, "most_common"))

    def test_engine_classes_are_frozen_by_any_route(self):
        import sandbox, shopify
        for body in ("ShopifyParser.__init__(ShopifyParser, 1)", "class A(ShopifyParser): pass\nsuper(A, A).__init__(ShopifyParser, 1)"):
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / "p.py"
                p.write_text("from shopify import ShopifyParser\n" + body + "\nclass Parser: pass")
                with self.assertRaises(TypeError, msg=body):
                    sandbox.load(p)
        for cls in (scout.ScoutError, scout.HttpError, scout.Blocked, scout.NetworkError, shopify.ShopifyParser):
            with self.assertRaises(TypeError):
                cls.status = 1
        with self.assertRaises(TypeError):
            del scout.HttpError.__init__

    def test_every_class_a_parser_can_import_resists_change(self):
        import importlib, sandbox
        for module, names in sandbox.ALLOWED.items():
            for obj in (getattr(importlib.import_module(module), n) for n in names):
                if isinstance(obj, type) and module in ("scout", "shopify"):
                    self.assertIsInstance(obj, scout.Frozen, msg=obj)

    def test_a_parser_can_set_its_own_attributes(self):
        import sandbox
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "p.py"
            p.write_text("class Parser:\n    def __init__(self, fetch):\n        self.n = 1\n        self.n += 1")
            self.assertEqual(sandbox.load(p)(None).n, 2)

    def test_a_parser_never_holds_the_engines_modules(self):
        import re, sandbox
        self.assertIsNot(sandbox._import("re"), re)
        self.assertFalse(hasattr(sandbox._import("re"), "enum"))

    def test_photos_the_page_will_not_decode(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("needs Pillow")
        import page
        with tempfile.TemporaryDirectory() as d:
            for name, size, fmt, ok in (("a", (9, 9), "JPEG", True), ("b", (9, 9), "TIFF", False), ("c", (9000, 5000), "PNG", False), ("d", (20000, 20000), "PNG", False)):
                Image.new("1" if fmt == "PNG" else "RGB", size).save(Path(d) / name, fmt)
                if ok:
                    page._open(Path(d) / name).close()
                else:
                    with self.assertRaises(OSError, msg=name):
                        page._open(Path(d) / name)

    def test_parser_cannot_reach_or_alter_the_fetcher(self):
        import sandbox

        class Real:
            key = "good.com"
            def get(self, url): return "ok"
            def resolve(self, url): return "ok", url

        f = sandbox.SiteFetch(Real())
        self.assertEqual(f.get("https://good.com"), "ok")
        with self.assertRaises(AttributeError):
            f.key = "evil.com"
        with self.assertRaises(TypeError):
            f.get(type("U", (str,), {})("https://good.com"))


READING = PARSER.replace("self.fetch.get(url)", "page = self.fetch.get(url)").replace('"100% Lana"', "page")


class SiteSkillTest(StoreCase):
    """A saved site: reuse it, notice when it breaks, and accept a repair only when every check passes."""

    def setUp(self):
        super().setUp()
        self.parser.write_text(READING)
        self.assertEqual(self.run_cli("test", self.url)[0], 0)
        code, out = self.run_cli("save", self.url)
        self.assertEqual(code, 0, out)
        self.folder = self.dir / "sites/127.0.0.1"

    def check(self):
        code, out = self.run_cli("check", self.url)
        return code, json.loads(out)["problems"] if out else []

    def test_saved_site_crawls_without_a_new_test(self):
        self.assertFalse(self.parser.exists())
        with open(self.folder / "parser.py", "a") as fh:
            fh.write("\n# different file, never tested")
        self.assertEqual(self.run_cli("crawl", self.url)[0], 0)

    def test_price_changes_and_a_discontinued_product_are_not_breakage(self):
        Site.missing = {"/p0"}
        saved = self.folder / "parser.py"
        saved.write_text(saved.read_text().replace("price=10.0,", "price=7.0,"))
        self.assertEqual(self.check(), (0, []))

    def test_redesign_blocks_the_crawl_then_repair_restores_it(self):
        Site.body = b"<p>Fabric: 100% Lana</p>"
        code, problems = self.check()
        self.assertEqual(code, 1)
        self.assertIn("composition reads differently on 10 of 10", problems[0])
        self.assertEqual(self.run_cli("crawl", self.url)[0], 2)
        self.assertTrue((self.dir / "samples/127.0.0.1/broken-1.html").exists())
        # a repair that fills the field with the wrong thing is caught by the test, and by the known records if someone insists
        self.parser.write_text(READING.replace("composition=page", 'composition="100% Seda"'))
        code, out = self.run_cli("test", self.url)
        self.assertEqual(code, 1)
        self.assertIn("FIX composition", out)
        self.assertEqual(self.run_cli("test", self.url, "--sure", "looks fine")[0], 0)
        self.assertEqual(self.run_cli("save", self.url)[0], 1)
        self.parser.write_text(READING.replace("composition=page", 'composition=page.split(": ")[1].split("<")[0]'))
        self.assertEqual(self.run_cli("test", self.url)[0], 0)
        self.assertEqual(self.run_cli("save", self.url)[0], 0)
        self.assertTrue((self.folder / "parser.previous.py").exists())
        self.assertEqual(self.run_cli("crawl", self.url)[0], 0)

    def test_a_refusal_is_never_breakage(self):
        Site.throttle = {f"/p{i}" for i in range(30)}
        self.assertEqual(self.run_cli("check", self.url)[0], 2)

    def test_catalog_collapse(self):
        saved = self.folder / "parser.py"
        saved.write_text(saved.read_text().replace("range(30)", "range(4)"))
        self.assertIn("lists 4 records, was 30", self.check()[1][0])

    def test_correction_becomes_a_lasting_check(self):
        self.run_cli("correct", self.url + "p5", "--field", "category", "--value", "Knitwear", "--why", "was c")
        self.assertIn("Correction broken (was c)", self.check()[1][0])
        self.parser.write_text(READING.replace('category="c"', 'category="d"'))
        self.run_cli("test", self.url)
        self.assertEqual(self.run_cli("save", self.url, "--accept-changes")[0], 1)
        self.parser.write_text(READING.replace('category="c"', 'category="Knitwear"'))
        self.run_cli("test", self.url)
        self.assertEqual(self.run_cli("save", self.url)[0], 1)  # ten known products change: the user decides
        self.assertEqual(self.run_cli("save", self.url, "--accept-changes")[0], 0)
        self.assertEqual(self.check(), (0, []))


if __name__ == "__main__":
    unittest.main()
