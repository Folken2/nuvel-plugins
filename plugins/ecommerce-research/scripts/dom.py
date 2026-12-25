"""A small HTML tree with CSS selectors, so parsers need neither regular expressions nor extra packages."""
from __future__ import annotations

import re
from html.parser import HTMLParser

VOID = set("area base br col embed hr img input link meta source track wbr".split())
SILENT = {"script", "style", "template", "noscript", "svg"}
# An opening tag that ends an unclosed one: <li>a<li>b
ENDS = {"li": {"li"}, "dt": {"dt", "dd"}, "dd": {"dt", "dd"}, "tr": {"tr", "td", "th"}, "td": {"td", "th"}, "th": {"td", "th"}, "option": {"option"},
        "tbody": {"tr", "td", "th", "thead"}}
HOLDS = {"li": {"ul", "ol"}, "dt": {"dl"}, "dd": {"dl"}, "tr": {"table"}, "td": {"table", "tr"}, "th": {"table", "tr"}, "option": {"select"}, "tbody": {"table"}}


class Node:
    """An element. `node.text`, `node.get("href")`, `node.select("ul.sizes > li")`, `node.one("h1")`."""

    __slots__ = ("tag", "attrs", "children", "parent")

    def __init__(self, tag, attrs=(), parent=None):
        self.tag, self.attrs, self.children, self.parent = tag, dict(attrs), [], parent

    def get(self, name, default=None):
        value = self.attrs.get(name, default)
        return "" if value is None and name in self.attrs else value

    def walk(self):
        stack = [self]
        while stack:
            node = stack.pop()
            yield node
            stack.extend(c for c in reversed(node.children) if isinstance(c, Node))

    def parts(self, skip=None):
        """Its pieces of text in order. `skip(node)` leaves elements out."""
        for c in self.children:
            if not isinstance(c, Node):
                yield c
            elif c.tag not in SILENT and not (skip and skip(c)):
                yield from c.parts(skip)

    @property
    def text(self):
        return " ".join(" ".join(self.parts()).split())

    @property
    def raw(self):
        """What is inside, scripts included."""
        return "".join(c if isinstance(c, str) else c.raw for c in self.children)

    @property
    def ancestors(self):
        node = self.parent
        while node:
            yield node
            node = node.parent

    def select(self, css):
        chains = [_chain(x) for x in css.split(",")]
        return [n for n in self.walk() if n is not self and any(_matches(n, c, self) for c in chains)]

    def one(self, css):
        found = self.select(css)
        return found[0] if found else None


class _Builder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = self.at = Node("#root")

    def handle_starttag(self, tag, attrs):
        if tag in ENDS:
            node = self.at
            while node.parent and node.tag not in HOLDS[tag]:
                if node.tag in ENDS[tag]:
                    self.at = node.parent
                node = node.parent
        node = Node(tag, attrs, self.at)
        self.at.children.append(node)
        if tag not in VOID:
            self.at = node

    def handle_startendtag(self, tag, attrs):
        self.at.children.append(Node(tag, attrs, self.at))

    def handle_endtag(self, tag):
        node = self.at
        while node.parent and node.tag != tag:
            node = node.parent
        if node.parent:
            self.at = node.parent

    def handle_data(self, data):
        self.at.children.append(data)


def dom(markup):
    b = _Builder()
    b.feed(markup)
    b.close()
    for n in [n for n in b.root.walk() if n.tag in ("span", "p", "div", "b", "strong", "ins", "del", "s", "bdi", "a") and 2 <= sum(isinstance(c, Node) for c in n.children) <= 4]:
        _whole_amount(n)
    return b.root


def _whole_amount(n):
    """<i>£</i><i>936</i><i>.76</i> is one text: £936.76."""
    if any(isinstance(c, str) and c.strip() for c in n.children):
        return
    leaves = [c for c in n.children if isinstance(c, Node)]
    if any(any(isinstance(x, Node) for x in c.children) or c.tag in ("a", "option", "li", "td", "button", "input", "img", "del", "s", "ins") for c in leaves):
        return
    texts = [c.text for c in leaves]
    digits = [i for i, t in enumerate(texts) if re.search(r"\d", t)]
    if len(digits) < 1 or any(len(t) > 10 for t in texts) or not all(re.fullmatch(r"[\d.,\s'’]+|[^\w\s]{1,2}|[A-Z]{2,3}|kr\.?|zł|Kč|Ft|lei|TL|[.,]", t) for t in texts) or not any(re.fullmatch(r"[^\d.,]+", t) for t in texts):
        return
    if len(digits) == 2 and digits[1] == digits[0] + 1 and re.fullmatch(r"\d{2}", texts[digits[1]]) and re.search(r"cent|dec|frac|sup", f"{leaves[digits[1]].get('class') or ''} {leaves[digits[1]].tag}", re.I) and not re.search(r"[.,]$", texts[digits[0]]):
        texts[digits[1]] = "." + texts[digits[1]]
    elif len(digits) == 2 and not re.match(r"[.,]", texts[digits[1]]) and not re.search(r"[.,]$", texts[digits[0]]) and "." not in texts and "," not in texts or len(digits) > 2:
        return
    n.children = ["".join(texts)]


PART = re.compile(r"""([\w-]+|\*)|\.([\w-]+)|\#([\w-]+)|\[([\w:-]+)(?:([*^$~]?=)["']?([^"'\]]*)["']?)?\]""")


def _chain(css):
    out, direct = [], False
    for token in re.findall(r"""(?:\[[^\]]*\]|[^\s>\[])+|>""", css.strip()):
        if token == ">":
            direct = True
            continue
        tests, end = [], 0
        for m in PART.finditer(token):
            if m.start() != end:
                break
            end = m.end()
            tests.append(m.groups())
        if end != len(token):
            raise ValueError(f"Selector not supported: {css!r}. Use tags, .class, #id, [attribute=value], spaces, > and commas.")
        out.append((tests, direct))
        direct = False
    return out


def _is(node, tests):
    for tag, cls, id_, attr, op, want in tests:
        if tag and tag != "*" and node.tag != tag.lower():
            return False
        if cls and cls not in (node.get("class") or "").split():
            return False
        if id_ and node.get("id") != id_:
            return False
        if attr:
            have = node.get(attr)
            if have is None or (op == "=" and have != want) or (op == "*=" and want not in have) or (op == "^=" and not have.startswith(want)) \
                    or (op == "$=" and not have.endswith(want)) or (op == "~=" and want not in have.split()):
                return False
    return True


def _matches(node, chain, root):
    tests, direct = chain[-1]
    if not _is(node, tests):
        return False
    if len(chain) == 1:
        return True
    for up in node.ancestors:
        if _matches(up, chain[:-1], root):
            return True
        if direct or up is root:
            return False
    return False
