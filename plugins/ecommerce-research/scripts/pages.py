"""What a page says about its record, whatever the site: structured data, embedded JSON, label and value pairs, visible text."""
from __future__ import annotations

import json, re
from urllib.parse import urljoin, urlsplit

from dom import SILENT, Node, dom
from scout import Frozen

SYMBOLS = {"€": "EUR", "£": "GBP", "$": "USD", "¥": "JPY", "₹": "INR", "zł": "PLN", "kr": "SEK", "CHF": "CHF", "R$": "BRL", "₺": "TRY", "Kč": "CZK", "US$": "USD", "A$": "AUD", "C$": "CAD"}
_SIGN = r"R\$|US\$|A\$|C\$|[€£$¥₹₺]|zł|kr\b|Kč|CHF|EUR|USD|GBP"
_NUM = r"\d{1,3}(?:[.,'\u00a0\u202f ]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?"
MONEY = re.compile(rf"(?:({_SIGN})\s*({_NUM}))|(?:({_NUM})\s*({_SIGN}))")
OLD_PRICE = re.compile(r"\b(?:old|was|regular|compare|original|before|strike|striked|crossed|barre|tachado|anterior|list-price|rrp|msrp)\b", re.I)
SOLD_OUT = re.compile(r"sold[ -]?out|out of stock|agotado|sin stock|épuisé|rupture|esaurito|non disponibile|ausverkauft|nicht verfügbar|esgotado|uitverkocht|udsolgt|slutsåld|currently unavailable", re.I)
RELATED = re.compile(r"related|similar|recommend|upsell|cross-?sell|also|aussi|recently|carousel|newsletter|cookie|suggest", re.I)
CRUMBS = re.compile(r"breadcrumb|crumb|\bfil\b|fil-ariane|migas|briciole|brotkrumen", re.I)
MATERIALS = re.compile(r"\b(?:cotton|wool|linen|silk|cashmere|viscose|polyester|polyamide|nylon|elastane|spandex|lyocell|modal|acrylic|leather|suede|feather|down|hemp|jute|alpaca|mohair|"
                       r"algod[oó]n|lana|lino|seda|viscosa|poli[eé]ster|poliamida|elast[aá]no?|piel|cuero|c[aá]ñamo|alpaca|pluma|coton|laine|lin|soie|cuir|élasthanne|cotone|seta|pelle|cuoio|"
                       r"poliestere|poliammide|baumwolle|wolle|leinen|seide|leder|viskose|elasthan|polyacryl|algodão|lã|couro|katoen|wol|leer|bomull|ull)\b", re.I)

# What sites call the things people ask for. First the general name, then its synonyms.
WORDS = {
    "title": "name headline product_name job_title heading titulo título titre titolo nombre",
    "category": "categoría categoria catégorie kategorie product_type producttype type department section taxonomy departamento",
    "composition": "material materials fabric fabrics composición composicion composition matière matiere matières materiale materiali tejido tejidos tissu zusammensetzung materiaal materiais",
    "style_ref": "model modelo modèle modell modello model_code modelcode style style_code sku ref reference référence reference_number réf artikelnummer article_number art_nr item_code product_code mpn código codigo codice",
    "colors": "color colour colours coloris couleur couleurs farbe farben colore colori finish finishes kleur cor",
    "sizes": "size talla tallas taille tailles taglia taglie größe grösse maat tamanho",
    "origin": "made_in country_of_origin origen origine herkunft fabricado_en fabriqué_en",
    "company": "employer organisation organization hiringorganization firm empresa entreprise azienda firma unternehmen arbeitgeber recruiter",
    "location": "place city town joblocation address ubicación ubicacion lieu ville luogo ort standort ciudad venue",
    "venue": "location place hall stage lugar lieu sala",
    "salary": "basesalary pay wage compensation salario sueldo salaire stipendio gehalt",
    "contract": "contract_type employment_type employmenttype job_type tipo_de_contrato contrat vertragsart",
    "closing_date": "apply_by deadline closes closing validthrough valid_through application_deadline fecha_límite date_limite bewerbungsfrist scadenza",
    "date": "startdate start_date datepublished date_published published posted date_posted dateposted fecha data datum day when published_at",
    "end_date": "enddate ends hasta until",
    "author": "by byline writer autor auteur autore creator verfasser",
    "teacher": "instructor tutor lecturer trainer profesor professeur docente dozent kursleitung insegnante",
    "level": "difficulty nivel niveau livello stufe schwierigkeit dificultad",
    "language": "idioma langue lingua sprache inlanguage",
    "duration": "length runtime duración durée durata dauer",
    "publisher": "publishing_house editorial éditeur editore verlag herausgeber",
    "licence": "license licencia lizenz licenza",
    "year": "año année anno jahr",
    "text": "articlebody article_body body content quote description",
    "summary": "description abstract excerpt resumen résumé",
    "description": "summary details about descripción beschreibung descrizione",
    "price": "cost lowprice precio prix preis prezzo preço amount rent",
    "status": "availability state estado statut disponibilidad eventstatus",
    "availability": "status stock disponibilidad disponibilité verfügbarkeit",
    "rating": "ratingvalue stars score puntuación note bewertung",
    "reviews": "reviewcount ratingcount review_count number_of_reviews",
    "phone": "telephone tel teléfono téléphone telefon telefono",
    "website": "url site web homepage",
    "area": "surface size m2 superficie fläche floorsize living_area",
    "bedrooms": "rooms numberofrooms habitaciones chambres zimmer camere",
    "cook_time": "cooktime totaltime total_time time tiempo temps",
    "ingredients": "recipeingredient ingredientes ingrédients zutaten",
    "code": "sku ref reference id number código",
    "tags": "keywords labels etiquetas topics",
}


def key(text):
    return re.sub(r"[^\w]+", "_", re.sub(r"(?<=[a-z])(?=[A-Z])", "_", str(text))).strip("_").lower()


PRICES = ("price", "cost", "precio", "prix", "preis", "prezzo", "preço")


def names_for(field):
    k = key(field)
    base = k if k in WORDS else k[:-1] if k.endswith("s") and k[:-1] in WORDS else k + "s" if k + "s" in WORDS else k
    return [k, *([base] if base != k else []), *WORDS.get(base, "").split()]


def number(text):
    """1.299,00 / 1,299.00 / 1 299 / 12.50 as a number."""
    if isinstance(text, (int, float)) and not isinstance(text, bool):
        return float(text)
    m = re.search(_NUM, str(text or ""))
    if not m:
        return None
    s = re.sub(r"['\u00a0\u202f ]", "", m.group())
    last = max(s.rfind("."), s.rfind(","))
    if last >= 0 and (len(s) - last - 1 != 3 or (s.count(".") and s.count(","))):
        s = re.sub(r"[.,]", "", s[:last]) + "." + s[last + 1:]
    else:
        s = re.sub(r"[.,]", "", s)
    return float(s)


def unlabel(value, names):
    """"Modelo 1200" is 1200 when looking for a model."""
    first, _, rest = str(value).partition(" ")
    return rest.strip(" :") if rest and key(first) in names else value


def money(text):
    """[(amount, currency)] for every price written in the text."""
    return [(number(b or c), SYMBOLS.get(a or d, a or d)) for a, b, c, d in MONEY.findall(text or "")]


def flat(value):
    """A plain value out of structured data: {"@type": "Place", "name": "X"} is "X"."""
    if isinstance(value, dict):
        for k in ("name", "value", "text", "label", "title", "url", "src", "contentUrl", "addressLocality", "@value", "@id"):
            if value.get(k) not in (None, "", [], {}):
                return flat(value[k])
        return None
    if isinstance(value, list):
        out = [x for x in (flat(v) for v in value) if x not in (None, "")]
        return out if len(out) > 1 else out[0] if out else None
    if isinstance(value, str):
        value = re.sub(r"^https?://schema\.org/", "", " ".join(re.sub(r"<[^>]+>", " ", value).split()))
        return {"InStock": "available", "InStoreOnly": "available", "LimitedAvailability": "available", "OnlineOnly": "available", "PreOrder": "pre-order", "OutOfStock": "sold out",
                "SoldOut": "sold out", "Discontinued": "discontinued"}.get(value, value)
    return value


def walk(value, path=""):
    """Every (path, value) in JSON, dicts and lists included."""
    stack = [(path, value)]
    while stack:
        path, value = stack.pop()
        yield path, value
        if isinstance(value, dict):
            stack.extend(reversed([(f"{path}.{k}" if path else str(k), v) for k, v in value.items()]))
        elif isinstance(value, list):
            stack.extend(reversed([(f"{path}[{i}]", v) for i, v in enumerate(value[:400])]))


def dig(value, path):
    """`offers.price`, `gallery[0].src`, `items[].name` (every item)."""
    for part in re.findall(r"[^.\[\]]+|\[\d*\]", path):
        if part == "[]":
            continue
        if part[0] == "[":
            i = int(part[1:-1])
            value = value[i] if isinstance(value, list) and i < len(value) else None
        elif isinstance(value, list):
            value = [v.get(part) for v in value if isinstance(v, dict) and v.get(part) is not None]
        else:
            value = value.get(part) if isinstance(value, dict) else None
        if value is None:
            return None
    return value


def same(a, b):
    a, b = (" ".join(str(x or "").split()).casefold() for x in (a, b))
    return bool(a) and a == b


def _loads(text):
    try:
        return json.loads(text.strip().removeprefix("<!--").removesuffix("-->").strip().rstrip(";"), strict=False)
    except ValueError:
        return None


class Page(metaclass=Frozen):
    """One page, or one row of a list page when `scope` is given."""

    def __init__(self, text, url, scope=None, data=None, cents=None):
        self.url, self.source, self.cents = url, text, cents
        self.dom = scope or dom(text)
        self.is_row = scope is not None
        self._memo = {} if data is None else {"data": data}

    def _once(self, name, make):
        if name not in self._memo:
            self._memo[name] = make()
        return self._memo[name]

    # --- parts of the page
    @property
    def main(self):
        """The part about the record: without menus, footer or related records."""
        def make():
            if self.is_row:
                return self.dom
            h1 = self.dom.one("h1")
            for css in ("main", "[role=main]", "article", "body"):
                for n in self.dom.select(css):
                    if not h1 or h1 in n.walk():
                        return n
            return self.dom
        return self._once("main", make)

    def _aside(self, node):
        def make():
            out = set()
            for n in self.main.walk():
                if n is self.main:
                    continue
                name = f"{n.get('class') or ''} {n.get('id') or ''}"
                if n.tag in ("nav", "header", "footer", "aside", "form") and not n.one("h1") and not (n.tag == "form" and n.one("select, button")) or RELATED.search(name) and not n.one("h1"):
                    out.add(id(n))
            return out
        return False if self.is_row else id(node) in self._once("aside", make)

    def nodes(self, css=None):
        """Elements of the main part, related records left out."""
        def make():
            out, stack = [], [self.main]
            while stack:
                n = stack.pop()
                if self._aside(n) or n.tag in SILENT:
                    continue
                out.append(n)
                stack.extend(c for c in reversed(n.children) if isinstance(c, Node))
            return out
        found = self._once("nodes", make)
        if not css:
            return found
        ok = set(map(id, found))
        return [n for n in self.dom.select(css) if id(n) in ok]

    @property
    def lines(self):
        def make():
            text = "\n".join(self.main.parts(self._aside))
            return [x for x in (" ".join(l.split()) for l in text.split("\n")) if x]
        return self._once("lines", make)

    @property
    def title(self):
        def make():
            for css in ("h1", "h2", "h3", "h4", "a") if self.is_row else ("h1",):
                for n in self.nodes(css):
                    if n.text:
                        return n.text
            named = flat(self.schema.get("name") or self.schema.get("headline")) if self.schema else None
            return named or (None if self.is_row else self.meta("og:title"))
        return self._once("title", make)

    def meta(self, name):
        for n in self.dom.select("meta"):
            if name in (n.get("property"), n.get("name"), n.get("itemprop")) and n.get("content"):
                return n.get("content")
        return None

    # --- structured data
    @property
    def schemas(self):
        """Every JSON-LD and microdata entity on the page."""
        def make():
            found = []
            for n in self.dom.select("script[type*=json]"):
                data = _loads(n.raw)
                if "ld+json" not in n.get("type") and not (isinstance(data, dict) and "schema.org" in str(data.get("@context"))):
                    continue  # some sites put it in a plain JSON script
                stack = data if isinstance(data, list) else [data]
                for x in list(stack):
                    if isinstance(x, dict):
                        found += [x, *[g for g in x.get("@graph", []) if isinstance(g, dict)]] if isinstance(x.get("@graph"), list) else [x]
                        if isinstance(x.get("mainEntity"), dict):
                            found.append(x["mainEntity"])

            def micro(node):
                out = {"@type": (node.get("itemtype") or "").rsplit("/", 1)[-1]}
                stack = [c for c in reversed(node.children) if isinstance(c, Node)]
                while stack:
                    n = stack.pop()
                    prop = n.get("itemprop")
                    if n.get("itemscope") is not None:
                        if prop:
                            put(out, prop, micro(n))
                        continue
                    if prop:
                        put(out, prop, n.get("content") or (n.get("href") if n.tag == "link" or n.tag == "a" and prop in ("url", "sameAs", "item", "image") else n.get("src") if n.tag == "img" else n.get("datetime")) or n.text)
                    stack.extend(c for c in reversed(n.children) if isinstance(c, Node))
                return out

            def put(out, k, v):
                for name in k.split():
                    out[name] = v if name not in out else [*(out[name] if isinstance(out[name], list) else [out[name]]), v]
            if self.is_row and self.dom.get("itemscope") is not None:
                found.append(micro(self.dom))
            for n in self.dom.select("[itemscope]"):
                if n.get("itemprop") is None:
                    found.append(micro(n))
            return [x for x in found if x.get("@type")]
        return self._once("schemas", make)

    @property
    def schema(self):
        """The structured data of the record itself, or {}."""
        def make():
            if self.is_row:
                found = [x for x in self.schemas]
                return found[0] if found else {}
            skip = {"BreadcrumbList", "Organization", "WebSite", "WebPage", "ItemPage", "CollectionPage", "SearchAction", "ImageObject", "ItemList", "Person", "FAQPage", "SiteNavigationElement", "Corporation"}
            own = [x for x in self.schemas if not _types(x) & skip]
            h1 = self.dom.one("h1")
            named = [x for x in own if h1 and same(flat(x.get("name") or x.get("headline") or x.get("title")), h1.text)]
            return max(named or own[:1] or [{}], key=len)
        return self._once("schema", make)

    @property
    def crumbs(self):
        def make():
            for x in self.schemas:
                if "BreadcrumbList" in _types(x):
                    items = x.get("itemListElement") or []
                    items = sorted((i for i in (items if isinstance(items, list) else [items]) if isinstance(i, dict)), key=lambda i: number(i.get("position")) or 0)
                    names = [flat(i.get("name") or i.get("item")) for i in items]
                    if names:
                        return [n for n in names if isinstance(n, str)]
            for n in self.dom.walk():
                if CRUMBS.search(f"{n.get('class') or ''} {n.get('id') or ''} {n.get('aria-label') or ''}") and n.one("a"):
                    leaves = [x.text for x in n.walk() if x.tag in ("a", "span", "li") and x.text and not any(c.tag in ("a", "span", "li") for c in x.walk() if c is not x)]
                    return [x for x in dict.fromkeys(leaves) if re.search(r"\w", x)]
            return []
        return self._once("crumbs", make)

    # --- embedded JSON
    @property
    def blobs(self):
        """JSON the page carries for its own scripts."""
        def make():
            out, decode = [], json.JSONDecoder(strict=False).raw_decode
            for n in self.dom.walk():
                if n.tag == "script" and "ld+json" not in (n.get("type") or ""):
                    raw = n.raw
                    if "json" in (n.get("type") or ""):
                        out.append(_loads(raw))
                        continue
                    for m in re.finditer(r"(?:=|\bpush\(|JSON\.parse\()\s*(?=[\[{])", raw[:3_000_000]):
                        try:
                            data, end = decode(raw, m.end())
                        except ValueError:
                            continue
                        if end - m.end() > 60:
                            out.append(data)
                else:
                    for k, v in n.attrs.items():
                        if k.startswith((("data-", ":", "x-data"))) and v and v[:1] in "[{" and len(v) > 40:
                            out.append(_loads(v))
            return [x for x in out if isinstance(x, (dict, list))]
        return self._once("blobs", make)

    @property
    def data(self):
        """The record inside the embedded JSON, or {}."""
        def make():
            if self.is_row:
                return next((x for x in self.blobs if isinstance(x, dict)), {})
            names = [x for x in ((self.dom.one("h1") or Node("x")).text, self.meta("og:title"), (self.dom.one("title") or Node("x")).text) if x]
            best, score = {}, 0
            for blob in self.blobs:
                for path, v in walk(blob):
                    if not isinstance(v, dict) or len(v) < 3:
                        continue
                    name = next((v[k] for k in v if key(k) in ("name", "title", "product_name", "headline") and isinstance(v[k], str)), None)
                    if not name:
                        continue
                    points = len(v) + 100 * any(same(name, n) for n in names) + 20 * any(re.search(r"pric|amount", str(k), re.I) for k in v)
                    if points > score and (points > 100 or "[" not in path):
                        best, score = v, points
            return best
        return self._once("data", make)

    def unread(self, record):
        """{name: value} of what the page's JSON says about the record and `record` lacks: fields under names nobody foresaw."""
        have = {str(x).lower() for v in record.values() for x in (v if isinstance(v, list) else [v]) if v not in (None, "", [])}
        out = {}
        for k, v in self.data.items():
            plain = flat(v)
            items = [x for x in (plain if isinstance(plain, list) else [plain]) if x not in (None, "")]
            if not items or any(isinstance(x, (dict, list)) for x in items) or str(k).startswith("@") or key(k) in ("id", "slug", "handle", "url", "description"):
                continue
            if isinstance(plain, bool):  # may say whether it can be bought, under any name
                if key(k) not in ("available", "in_stock", "instock", "availability"):
                    out[k] = plain
                continue
            if all(str(x).lower() in have or isinstance(x, (int, float)) and not isinstance(x, bool) and {str(float(x)), str(x / 100)} & have or any(len(str(x)) > 5 and str(x).lower() in h for h in have) for x in items):
                continue
            out[k] = items if isinstance(plain, list) else plain
        return out

    # --- label and value pairs
    @property
    def facts(self):
        """{label: value} from definition lists, two-column tables, "Label: value" lines and headings followed by text."""
        def make():
            out = {}

            def add(label, value):
                label = " ".join(label.split()).strip(" :.·-–")
                if label and value and len(label) < 50 and key(label) and label not in out:
                    out[label] = value
            for n in self.nodes("dt"):
                after = n.parent.children[n.parent.children.index(n) + 1:]
                add(n.text, ", ".join(x.text for x in _until(after, "dd", "dt")))
            for tr in self.nodes("tr"):
                cells = [c for c in tr.children if isinstance(c, Node) and c.tag in ("td", "th")]
                if len(cells) == 2 and not (cells[0].tag == cells[1].tag == "th"):
                    add(cells[0].text, cells[1].text)
            for n in self.nodes():
                if n.tag in ("p", "li", "div", "span", "td", "h3", "h4", "dd") and not any(isinstance(c, Node) and c.tag in ("p", "li", "div", "ul", "table", "dl", "section") for c in n.children):
                    if len(re.findall(r"[^\W\d][\w )]*\s*:\s", n.text)) > 1:  # several pairs in one element: its parts are read below, or line by line
                        for l in "\n".join(n.parts()).split("\n"):
                            m = re.match(r"\s*([^\d:|]{2,40}?)\s*:\s*(\S.*)$", l)
                            if m and "//" not in m.group(2)[:2]:
                                add(m.group(1), " ".join(m.group(2).split()))
                        continue
                    m = re.match(r"([^\d:|]{2,40}?)\s*:\s*(\S.*)$", n.text)
                    if m and not re.match(r"(?:https?|//)", m.group(2)) and m.group(1).lower() not in ("http", "https"):
                        add(m.group(1), m.group(2))
            ordered = [n for n in self.nodes() if n.tag in ("h2", "h3", "h4", "h5", "summary", "strong", "b", "label")]
            for n in ordered:
                if not n.text or len(n.text) > 40 or not n.parent:
                    continue
                after = n.parent.children[n.parent.children.index(n) + 1:]
                value = []
                for c in after:
                    if isinstance(c, Node) and c.tag in ("h1", "h2", "h3", "h4", "h5", "summary", "strong", "b", "label"):
                        break
                    t = (c.text if c.tag not in SILENT and c.tag != "select" and not self._aside(c) else "") if isinstance(c, Node) else " ".join(c.split())
                    if t:
                        value.append(t)
                        if n.tag in ("strong", "b"):
                            break
                add(n.text, "\n".join(value)[:2000].lstrip(": \n"))
            for n in self.nodes():  # <div><span>Label</span><span>Value</span></div>, several in a row
                pair = self._pair(n)
                if pair and sum(self._pair(c) is not None for c in n.parent.children if isinstance(c, Node)) > 1:
                    add(pair[0].text, pair[1].text)
            for blob in (self.data, self.schema):
                for _, v in walk(blob or {}):
                    if not isinstance(v, dict) or "Offer" in str(v.get("@type")):
                        continue
                    label = next((v[k] for k in ("label", "name", "key", "title", "propertyID") if isinstance(v.get(k), str)), None)
                    value = next((v[k] for k in ("value", "text", "content", "values") if v.get(k) not in (None, "", [], {})), None)
                    if label and value is not None and not isinstance(value, dict):
                        value = flat(value)
                        add(label, ", ".join(map(str, value)) if isinstance(value, list) else str(value))
            return out
        return self._once("facts", make)

    @staticmethod
    def _pair(n):
        parts = [c for c in n.children if isinstance(c, Node) or c.strip()]
        if len(parts) == 2 and all(isinstance(c, Node) and c.tag in ("span", "div", "p", "b", "strong", "em") for c in parts) and n.parent:
            a, b = parts
            if a.text and b.text and len(a.text) < 40 and not re.search(r"\d", a.text) and not a.one("a[href]"):
                return a, b
        return None

    def fact(self, field):
        """The value under a label that means `field`."""
        names, facts = names_for(field), [(key(k), v) for k, v in self.facts.items()]
        for want in names:
            for k, v in facts:
                if k == want:
                    return v
        for want in names:
            for k, v in facts:
                if len(want) > 2 and (k.startswith(want + "_") or k.endswith("_" + want)):
                    return v
        return None

    # --- finding a field by name
    def pick(self, spec):
        """One explicit place: "h1", "img.photo@src", "label: Salary", "json: pricing.sale", "schema: offers.price"."""
        kind, _, rest = spec.partition(":")
        if kind in ("json", "schema") and rest:
            return flat(dig(self.data if kind == "json" else self.schema, rest.strip()))
        if kind == "crumb" and re.fullmatch(r"\s*-?\d+\s*", rest):
            return next(iter(self.crumbs[int(rest):][:1]), None)
        if kind == "label" and rest:
            return next((v for k, v in self.facts.items() if key(k) == key(rest)), None)
        css, _, attr = spec.partition("@")
        for n in (self.dom.select(css.strip()) if css.strip() else [self.dom]):
            value = n.get(attr.strip()) if attr else n.text
            if value:
                return urljoin(self.url, value) if attr.strip() in ("href", "src") else value
        return None

    def find(self, field):
        """(value, where) for any field name, or (None, None). Structured data first, then labels, element names and embedded JSON."""
        names = names_for(field)
        if key(field) in PRICES:  # a number whenever the page shows one amount; words such as "Free" stay
            now = self.prices()[0]
            if now is not None:
                return now, "price"
        if key(field) in ("author", "writer", "by") and not self.schema:
            hit = next((n for css in ("[itemprop=author]", "[rel~=author]") for n in self.nodes(css) if 0 < len(n.text) < 80), None)
            if hit:
                return re.sub(r"^(?:by|por|par|von|di|de)\s+", "", hit.text, flags=re.I), "author"
        for source, blob in (("schema", self.schema), ("json", self.data)):
            if source == "json":  # what the page shows comes before what its scripts carry
                value = self.fact(field)
                if value:
                    return value, "label"
                hit = self._named(names)
                if hit:
                    return hit
            for want in names:
                hits = []
                for path, v in walk(blob):
                    if path and "[" not in path.split(".")[-1] and key(re.split(r"[.\]]", path)[-1]) == want:
                        plain = flat(v)
                        if plain not in (None, "", []) and not isinstance(plain, bool):
                            hits.append((path.count("."), path, plain))
                if hits:
                    _, path, plain = min(hits, key=lambda h: h[0])
                    return plain, f"{source}: {path}"
        k = key(field)
        if k in ("title", "name", "headline") and self.title:
            return self.title, "title"
        if k in ("url", "link"):
            a = self.dom.one("a[href]") if self.is_row else None
            return (urljoin(self.url, a.get("href")) if a else self.url), "address"
        if k in ("image", "photo", "picture"):
            return self.image, "image"
        if k == "currency":
            currency = self.prices()[2]
            return (currency, "price") if currency else (None, None)
        if k == "category" and self.category:
            return self.category, "breadcrumb"
        if k in ("date", "published", "date_published", "posted"):
            n = next(iter(self.nodes("time")), None)
            if n:
                return n.get("datetime") or n.text, "time"
        return None, None

    def _data_field(self, field):
        """A field of the embedded JSON by its name, the least nested first."""
        for want in names_for(field):
            hits = [(path.count("."), flat(v)) for path, v in walk(self.data) if path and key(re.split(r"[.\]]", path)[-1]) == want and v not in (None, "", [], {})]
            hits = [h for h in hits if h[1] not in (None, "", [])]
            if hits:
                return min(hits, key=lambda h: h[0])[1]
        return None

    def _named(self, names):
        """An element whose class, id or itemprop says what it holds."""
        for want in names:
            for n in self.nodes():
                if n is self.main:
                    continue
                for attr in ("itemprop", "data-field", "data-testid", "class", "id"):
                    for token in (n.get(attr) or "").split():
                        k = key(token)
                        if (k == want or k.endswith("_" + want) or (k.startswith(want + "_") and len(want) > 4)) and 0 < len(n.text) < 3000:
                            m = re.match(r"([^\d:]{2,30}):\s*(.+)$", n.text)
                            return (m.group(2) if m and key(m.group(1)) in names else unlabel(n.text, names)), f"{attr}: {token}"
        return None

    # --- things products have
    @property
    def image(self):
        def make():
            for v in (self.schema.get("image"), self.schema.get("photo")):
                v = flat(v[0] if isinstance(v, list) and v else v)
                if isinstance(v, str) and v:
                    return urljoin(self.url, v)
            if not self.is_row and self.meta("og:image"):
                return urljoin(self.url, self.meta("og:image"))
            for path, v in walk(self.data):
                if isinstance(v, str) and re.search(r"image|img|photo|picture|gallery|media|thumb", path, re.I) and re.search(r"\.(?:jpe?g|png|webp|avif)|^https?://|^/", v):
                    return urljoin(self.url, v)
            shown = [n for n in self.nodes("img") if not re.search(r"logo|icon|flag|badge|sprite|payment", f"{n.get('class') or ''} {n.get('src') or ''} {n.get('alt') or ''}", re.I)]
            for n in shown:
                src = n.get("data-src") or n.get("data-original") or n.get("src") or (n.get("srcset") or "").split(" ")[0]
                if src and not src.startswith("data:"):
                    return urljoin(self.url, src)
            return None
        return self._once("image", make)

    @property
    def category(self):
        names = [c for c in self.crumbs if not same(c, self.title) and not (len(c) > 8 and c.lower() in (self.title or "").lower()) and not re.fullmatch(r"(?:home|inicio|accueil|start|startseite|início|hem|hjem|\W+|all.*|todos?|tout.*|shop|tienda|boutique|products?|productos?)", c.strip(), re.I)]
        return names[-1] if names else None

    def shown_prices(self):
        """[(amount, currency, struck out)] in reading order."""
        def make():
            seen, out, where = set(), [], []
            self._memo["price_nodes"] = where
            for n in self.nodes():
                own = " ".join(" ".join(c for c in n.children if isinstance(c, str)).split())
                whole = n.text if len(n.text) < 40 else own
                if not own or not re.search(r"\d", whole) or len(whole) > 60 or any(id(a) in seen for a in n.ancestors):
                    continue
                found = money(own) or (money(whole) if not any(money(c.text) for c in n.children if isinstance(c, Node)) else [])
                if found:
                    seen.add(id(n))
                    where.append(n)
                    up = [n, *[a for a in n.ancestors][:3]]
                    struck = any(a.tag in ("del", "s", "strike") or OLD_PRICE.search(re.sub(r"[_-]", " ", a.get("class") or "")) or "line-through" in (a.get("style") or "") for a in up[:2]) or up[-1].tag in ("del", "s")
                    named = any(re.search(r"pri[cx]|prec|prei|prez|preço|amount", f"{a.get('class') or ''} {a.get('itemprop') or ''} {a.get('id') or ''}", re.I) for a in up)
                    out += [(v, c, struck, named) for v, c in found]
            return out
        return self._once("shown", make)

    @property
    def is_list(self):
        """Whether the first price belongs to one of several alike blocks, as in a list of products."""
        def make():
            self.shown_prices()
            node = next(iter(self._memo["price_nodes"]), None)
            while node and node.parent and node is not self.main:
                alike = [c for c in node.parent.children if isinstance(c, Node) and c.tag == node.tag and c.get("class") == node.get("class") and money(c.text) and c.one("a[href]")]
                if len(alike) >= 3 and (node.one("a[href]") is not None):
                    return True
                node = node.parent
            return False
        return self._once("is_list", make)

    def prices(self):
        """(price now, price before or None, currency)."""
        def make():
            shown = self.shown_prices()
            live = [x for x in shown if not x[2] and x[3]] or [x for x in shown if not x[2]]
            now = before = currency = None
            offers = self.schema.get("offers") if self.schema else None
            for o in offers if isinstance(offers, list) else [offers]:
                if isinstance(o, dict):
                    spec = o.get("priceSpecification")
                    spec = spec if isinstance(spec, list) else [spec] if isinstance(spec, dict) else []
                    v = number(o.get("lowPrice") or o.get("price") or (spec[0].get("price") if spec and isinstance(spec[0], dict) else None))
                    if v is not None and (now is None or v < now):
                        now, currency = v, o.get("priceCurrency") or (spec[0].get("priceCurrency") if spec else None) or currency
                    for s in spec:
                        if isinstance(s, dict) and re.search(r"List|Strikethrough|MSRP|SRP", str(s.get("priceType"))):
                            before = number(s.get("price"))
            if now is None and self.meta("product:price:amount"):
                now, currency = number(self.meta("product:price:amount")), self.meta("product:price:currency")
            if now is None and self.data:
                now, before, currency = _json_prices(self.data, [x[0] for x in shown], self.cents)
            if now is None and live:
                now, currency = live[0][0], live[0][1]
            if now is not None and not before:
                before = next((x[0] for x in shown if x[2] and x[0] > now and x[0] < now * 20), None)
            currency = currency or next((x[1] for x in shown), None) or self.meta("og:price:currency")
            return now, before if before and now is not None and before > now else None, currency
        return self._once("prices", make)

    def options(self, field):
        """Choices for `sizes` or `colors`: structured data, embedded variants, select boxes, swatches, labels."""
        names = names_for(field)
        plain = lambda v: [x for x in dict.fromkeys(str(y).strip() for y in (v if isinstance(v, list) else re.split(r"\s*[,/|;]\s*", str(v)))) if x]
        value = self.schema.get(names[1] if names[0].endswith("s") else names[0]) if self.schema else None
        variants = self.schema.get("hasVariant") if self.schema else None
        if not value and isinstance(variants, list):
            value = [flat(v.get(w)) for v in variants if isinstance(v, dict) for w in names if v.get(w)]
        if value:
            return plain(flat(value))
        found = []
        for path, v in walk(self.data):
            last = key(re.split(r"[.\]]", path)[-1]) if path else ""
            if last in names and v not in (None, "", [], {}):
                v = flat(v)
                found += v if isinstance(v, list) else [v] if "[" in path else plain(v) if v else []
        if found:
            return plain(found)
        for n in self.nodes("select"):
            label = " ".join([n.get("name") or "", n.get("id") or "", n.get("aria-label") or "", n.get("class") or "", _label_before(n)])
            tokens = {key(t) for t in re.split(r"[^\w]+|_", label)}
            choices = [self._choice(o) for o in n.select("option")]
            choices = [c for c in choices if c]
            letters = choices and all(re.fullmatch(r"(?:\d{1,3}(?:[.,/-]\d+)?|[XSML]{1,4}|\d?XL|one size|\d+ ?(?:ml|cm|l|g|kg))", c, re.I) for c in choices)
            if tokens & set(names) or (field == "sizes" and letters and not re.search(r"qty|quant|cantidad|menge", label, re.I)):
                return choices
        for n in self.nodes():
            name = {key(t) for t in re.split(r"[^\w]+|_", f"{n.get('class') or ''} {n.get('id') or ''} {n.get('aria-label') or ''} {n.get('data-option-name') or ''}")}
            if name & set(names) and n.tag in ("ul", "ol", "div", "fieldset"):
                items = [c for c in n.walk() if c is not n and c.tag in ("li", "label", "button", "a", "input") and not any(d.tag in ("li", "label", "button", "a") for d in c.walk() if d is not c)]
                got = [c.text or c.get("title") or c.get("aria-label") or c.get("value") for c in items]
                got = [x for x in dict.fromkeys(got) if x and len(x) < 40]
                if got:
                    return got
        value = self.fact(field)
        return plain(value) if value and len(value) < 200 else []

    @staticmethod
    def _choice(option):
        text = option.text
        if not text or option.get("value") == "" or re.match(r"(?:choose|select|elige|elegir|selecciona|choisi|scegli|wähle|bitte|--)", text, re.I):
            return None
        return re.sub(r"\s*[-–(,]\s*[^-–(,]*(?:" + SOLD_OUT.pattern + r").*$", "", text, flags=re.I).strip()

    @property
    def available(self):
        def make():
            said = []
            offers = self.schema.get("offers") if self.schema else None
            for o in offers if isinstance(offers, list) else [offers]:
                if isinstance(o, dict) and o.get("availability"):
                    said.append(flat(o["availability"]) in ("available", "pre-order", "BackOrder"))
            if said:
                return any(said)
            for path, v in walk(self.data):
                k = key(re.split(r"[.\]]", path)[-1]) if path else ""
                if re.fullmatch(r"(?:is_)?(?:available|in_stock|instock|stock|availability|inventory|stock_quantity|purchasable|salable)", k) and isinstance(v, (bool, int, str)):
                    said.append(v if isinstance(v, bool) else v > 0 if isinstance(v, int) else not SOLD_OUT.search(v.replace("_", " ")) and v.lower() not in ("false", "0", "no", "outofstock"))
                elif re.fullmatch(r"(?:is_)?sold_?out|out_of_stock", k):
                    said.append(not v)
            if said:
                return any(said)
            options = {id(x) for n in self.nodes("option") for x in [n]}
            for n in self.nodes():
                own = " ".join(c for c in n.children if isinstance(c, str))
                if id(n) not in options and len(own) < 60 and SOLD_OUT.search(own):
                    return False
            return True
        return self._once("available", make)

    @property
    def composition(self):
        """The text about fabric or materials, outer fabric first."""
        def make():
            value = flat(self.schema.get("material")) if self.schema else None
            if value and "%" in str(value):
                return str(value)
            shares = lambda t: len(re.findall(r"\d\s*%", t)) and MATERIALS.search(t)
            named = self.fact("composition")
            if named and shares(named):  # under a heading there may be more than the fabric, such as how to wash it
                return " ".join(x for x in named.split("\n") if shares(x)) or named
            if named and len(named) < 80:
                return named
            hits = [l for l in self.lines if shares(l) and len(l) < 300]
            return hits[0] if hits else str(value) if value else None
        return self._once("composition", make)


def _types(x):
    t = x.get("@type")
    return set(t if isinstance(t, list) else [t])


def _until(nodes, take, stop):
    out = []
    for n in nodes:
        if isinstance(n, Node):
            if n.tag == stop:
                break
            if n.tag == take:
                out.append(n)
    return out


def _label_before(node):
    if not node.parent:
        return ""
    before = node.parent.children[:node.parent.children.index(node)]
    text = next((t for t in ((c.text if isinstance(c, Node) else c).strip() for c in reversed(before)) if t), "")
    return text if len(text) < 40 and not re.search(r":\s*\S", text) else ""


ZERO_DECIMAL = {"JPY", "KRW", "CLP", "VND", "ISK", "IDR", "COP", "HUF", "PYG"}


def _json_prices(data, shown, cents=None):
    """Prices in a site's own JSON: which is current, which is the old one, and whether they are in cents."""
    now, plain, before, currency = [], [], [], None
    for path, v in walk(data):
        if isinstance(v, str) and re.fullmatch(r"[A-Z]{3}", v) and re.search(r"curr|cur$|iso", path, re.I):
            currency = currency or v
        amount = number(v) if isinstance(v, (int, float)) and not isinstance(v, bool) or isinstance(v, str) and re.fullmatch(rf"\D{{0,4}}(?:{_NUM})\D{{0,4}}", v) else None
        if not amount or not re.search(r"pri[cx]e?|amount|cost|precio|prix|preis|rrp|msrp", path, re.I) or re.search(r"tax|vat|ship|discount_?(?:percent|rate)|percent|saving|unit|installment", path, re.I):
            continue
        last = key(re.split(r"[.\]]", path)[-1])
        if re.search(r"list|orig|regular|compare|was|old|rrp|msrp|before|strike|full|crossed", last):
            before.append(amount)
        elif re.search(r"sale|now|current|final|special|discounted|reduced|promo|min|low", last):
            now.append((amount, v))
        else:
            plain.append((amount, v))
    current = now or plain or [(x, x) for x in before]
    if not current:
        return None, None, currency
    price, before = current[0][0], next((b for b in before if b >= current[0][0]), None)
    if cents or cents is None and price not in shown:
        whole = all(isinstance(v, int) for _, v in now + plain) and currency not in ZERO_DECIMAL
        if cents or price / 100 in shown or (whole and not shown and price >= 1000 and any(int(x) % 100 for x in [price, *([before] if before else [])])):
            price, before = price / 100, before / 100 if before else None
    return price, before, currency
