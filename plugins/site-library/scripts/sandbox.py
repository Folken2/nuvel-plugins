"""Loads a site parser with no way to reach the network, files, environment or engine internals.

Parsers are written, and later repaired, by an agent that has just read untrusted pages. A parser may compute on
text and call `fetch`; anything else is refused before it runs. This does not stop an endless loop.
"""
from __future__ import annotations

import ast, builtins, importlib
from types import SimpleNamespace

# Names, never whole modules: `re` alone would expose `re.enum.sys.modules`.
ALLOWED = {
    "__future__": "annotations",
    "re": "compile escape findall finditer fullmatch match search split sub subn A ASCII DOTALL I IGNORECASE M MULTILINE S U UNICODE VERBOSE X",
    "json": "dumps loads JSONDecodeError",
    "html": "escape unescape",
    "math": "ceil floor inf isnan",
    "urllib.parse": "parse_qs parse_qsl quote unquote urlencode urljoin urlsplit urlunsplit",
    "collections": "Counter OrderedDict defaultdict deque",
    "datetime": "date datetime timedelta timezone",
    "itertools": "chain count groupby islice takewhile",
    "scout": "HttpError ScoutError fibres visible_lines",
    "shopify": "ShopifyParser",
    "general": "PageParser",
    "pages": "Page flat money number",
}
ALLOWED = {k: set(v.split()) for k, v in ALLOWED.items()}
BUILTINS = {n: getattr(builtins, n) for n in (
    "__build_class__ abs all any bool classmethod dict divmod enumerate filter float frozenset int isinstance iter len list map max min "
    "next object ord chr property range repr reversed round set slice sorted staticmethod str sum super tuple zip True False None "
    "AttributeError Exception IndexError KeyError LookupError RuntimeError StopIteration TypeError ValueError").split()}
FRAME_ATTRS = ("gi_", "cr_", "ag_", "tb_", "f_back", "f_globals", "f_builtins", "f_locals", "f_code", "co_")


class UnsafeParser(Exception):
    pass


def check(source, name):
    tree = ast.parse(source, name)
    modules, problems = {}, []

    def bad(node, why):
        problems.append(f"line {getattr(node, 'lineno', '?')}: {why}")

    for node in tree.body:
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name not in ALLOWED or "." in a.name:
                    bad(node, f"import {a.name} is not allowed" + (f"; use `from {a.name} import ...`" if a.name in ALLOWED else ""))
                modules[a.asname or a.name] = a.name
        elif isinstance(node, ast.ImportFrom):
            for a in node.names:
                if node.level or a.name not in ALLOWED.get(node.module, ()):
                    bad(node, f"from {node.module} import {a.name} is not allowed")
    top, bases = set(map(id, tree.body)), set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)) and id(node) not in top:
            bad(node, "imports must be at the top of the file")
        elif type(node).__name__.startswith("Match"):  # match/case reads attributes by name
            bad(node, "match statements are not allowed")
        elif isinstance(node, ast.Attribute):
            a = node.attr
            if (a.startswith("__") and a != "__init__") or a.startswith(FRAME_ATTRS) or a in ("format", "format_map", "mro"):
                bad(node, f".{a} is not allowed" + ("; use an f-string" if a.startswith("format") else ""))
            if not isinstance(node.ctx, ast.Load) and (a.startswith("__") or not (isinstance(node.value, ast.Name) and node.value.id == "self")):
                bad(node, f"setting .{a} is not allowed; only attributes of self can be set")
            if isinstance(node.value, ast.Name) and node.value.id in modules:
                bases.add(id(node.value))
                if a not in ALLOWED.get(modules[node.value.id], ()):
                    bad(node, f"{modules[node.value.id]}.{a} is not allowed")
    for node in ast.walk(tree):
        # Every way to bind a name besides ast.Name: def, class, argument, import, except, global.
        names = [getattr(node, f, None) for f in ("name", "asname", "arg")] if not isinstance(node, ast.ImportFrom) else []
        names += node.names if isinstance(node, (ast.Global, ast.Nonlocal)) else []
        for n in names:
            if isinstance(n, str) and n.startswith("__") and n != "__init__":
                bad(node, f"the name {n} is not allowed")
        if isinstance(node, ast.Name):
            if node.id.startswith("__"):
                bad(node, f"{node.id} is not allowed")
            elif node.id in modules and id(node) not in bases:
                bad(node, f"the module {node.id} can only be used as {node.id}.something")
    if problems:
        raise UnsafeParser(f"{name}: " + "; ".join(problems[:8]))
    return tree


def _import(name, globals=None, locals=None, fromlist=(), level=0):
    if level or name not in ALLOWED:
        raise ImportError(f"import {name} is not allowed")
    mod = importlib.import_module(name)
    if fromlist and not set(fromlist) <= ALLOWED[name]:
        raise ImportError(f"from {name} import {fromlist} is not allowed")
    # A copy: what a parser receives is never the module the engine itself uses.
    return SimpleNamespace(**{n: getattr(mod, n) for n in ALLOWED[name]})


class _GuardStores(ast.NodeTransformer):
    """Turns `self.x = 1` into `__own__(self).x = 1`: the name self can be bound to anything, so ask the object."""

    def visit_Attribute(self, node):
        self.generic_visit(node)
        if not isinstance(node.ctx, ast.Load):
            node.value = ast.copy_location(ast.Call(ast.Name("__own__", ast.Load()), [node.value], []), node.value)
        return node


def _own(obj):
    if type(obj).__module__ != "site_parser":
        raise TypeError("a parser can set attributes only on its own objects")
    return obj


def load(path):
    tree = ast.fix_missing_locations(_GuardStores().visit(check(path.read_text(encoding="utf-8"), path.name)))
    env = {"__builtins__": {**BUILTINS, "__import__": _import, "__own__": _own}, "__name__": "site_parser"}
    exec(compile(tree, str(path), "exec"), env)
    return env["Parser"]


class SiteFetch:
    """What a parser receives. It holds no reference through which the engine's Fetcher can be changed."""

    __slots__ = ("get", "resolve", "render", "closed")

    def __init__(self, fetcher):
        def plain(url):
            if type(url) is not str:  # a str subclass could answer the host check and the request differently
                raise TypeError("fetch needs a plain string address")
            return url
        self.get = lambda url: fetcher.get(plain(url))
        self.resolve = lambda url: fetcher.resolve(plain(url))
        self.render = lambda url: fetcher.render(plain(url))
        self.closed = lambda url: fetcher.closed(plain(url))
