"""What a page says about its record, whatever the site: structured data, embedded JSON, label and value pairs, visible text."""
from __future__ import annotations

import json, re
from urllib.parse import urljoin, urlsplit

from dom import SILENT, Node, dom
from scout import Frozen

PRODUCT = {"Product", "ProductGroup"}
SYMBOLS = {"€": "EUR", "£": "GBP", "$": "USD", "¥": "JPY", "₹": "INR", "zł": "PLN", "kr": "SEK", "CHF": "CHF", "R$": "BRL", "₺": "TRY", "Kč": "CZK", "US$": "USD", "A$": "AUD", "C$": "CAD", "円": "JPY", "₩": "KRW", "원": "KRW", "₽": "RUB", "₴": "UAH", "₫": "VND", "฿": "THB", "₪": "ILS", "lei": "RON", "TL": "TRY", "Ft": "HUF", "Rs": "INR", "R": "ZAR", "Rs.": "INR",
           "NT$": "TWD", "HK$": "HKD", "S$": "SGD", "NZ$": "NZD", "AU$": "AUD", "CA$": "CAD", "MX$": "MXN", "Rp": "IDR", "RM": "MYR", "S/": "PEN", "din": "RSD", "дин": "RSD", "лв": "BGN", "ден": "MKD", "KSh": "KES", "грн": "UAH", "руб": "RUB",
           "₦": "NGN", "₱": "PHP", "₸": "KZT", "₾": "GEL", "₲": "PYG", "₡": "CRC", "₵": "GHS", "৳": "BDT", "₭": "LAK", "֏": "AMD", "₼": "AZN", "៛": "KHR", "₮": "MNT", "Dhs": "AED", "元": "CNY", "ر.س": "SAR", "د.إ": "AED"}
# Every other currency in use, by its code. ALL, CUP, MOP and TOP are left out: they are words too.
CODES = ("AFN AMD AOA ARS AZN BAM BBD BDT BGN BHD BIF BMD BND BOB BSD BTN BWP BYN BZD CDF CLP CNY COP CRC DJF DOP DZD EGP ETB FJD GEL GHS GMD GNF GTQ GYD HKD HNL HTG IDR ILS IQD IRR ISK JMD JOD KES KGS KHR KWD KZT LAK LBP LKR "
         "LYD MAD MDL MGA MKD MMK MNT MUR MVR MWK MYR MZN NAD NGN NIO NPR OMR PAB PEN PGK PHP PKR PYG QAR RSD RUB RWF SAR SCR SZL THB TND TTD TWD TZS UAH UGX UYU UZS VES VND VUV XAF XOF XPF YER ZMW").split()
_SIGN = r"NT\$|HK\$|NZ\$|AU\$|CA\$|MX\$|\bS\$|\bRp(?=\W?\s?\d)|\bRM(?=\s?\d)|\bS/(?=\s?\d)|(?<=\d )din\b|дин\b|лв\b|ден\b|\bKSh|грн|руб|\bDhs|ر\.س|د\.إ|[₦₱₸₾₲₡₵৳₭֏₼៛₮元]|\b(?:" + "|".join(CODES) + r")\b|R\$|US\$|A\$|C\$|[€£$¥₹₺₩₽₴₫฿₪]|円|원|lei\b|zł|kr\b|Kč|TL\b|\bRs\.?|(?<=\d\d\d\s)Ft\b|(?<=\d\d\d)Ft\b|CHF|EUR|USD|GBP|PLN|RON|SEK|NOK|DKK|CZK|HUF|TRY|INR|AUD|CAD|NZD|JPY|KRW|BRL|MXN|ZAR|SGD|AED|\bR(?=\s?\d)"
_NUM = r"\d{1,2}(?:,\d\d)+,\d{3}(?:\.\d{1,2})?(?!\d)|\d{1,3}(?:[.,'’\u00a0\u202f ]\d{3})+(?:[.,]\d{1,2})?|\d+(?:[.,]\d{1,2})?"
MONEY = re.compile(rf"(?:({_SIGN})\.?\s*({_NUM}))|(?:({_NUM})\s*({_SIGN}))")
OLD_PRICE = re.compile(r"\b(?:old|was|regular|compare|original|before|strike|striked|crossed|barre|tachado|anterior|list-price|rrp|msrp|previous|non sale|line through|antes|původní|vorher|tidigere|førpris|voorheen|then|teika|avant|eski|normaali\w*|stara|vechi|régi|gammel|gammal|ancien|alt(?:er)? preis|παλιά|старая|стара)\b", re.I)
SAVED = re.compile(r"(?:\b(?:you )?sav(?:e|ing)s?|spar(?:e|en|t|en sie)?|ahorr\w+|économi\w+|risparmi\w*|oszczęd\w+|ušteda|uštedite|ušetříte|bespaar|poupe\w*|economiz\w+|economisi\w+|kazan\w+|hemat|tiết kiệm|säästä\w*|megtakarít\w+|экономия)\W*(?:up to)?\W*$", re.I)
OLD_LABEL = re.compile(r"(?:was|before|original(?: price)?|(?:original )?price was|regular price|instead of|rrp|list price|antes|de|statt|vorher|avant|au lieu de|en lugar de|invece di|stara cena|harga normal|giá gốc|prima|van|før|tidigere|ord\.? ?pris|původně|wcześniej|cena regularna|běžná cena|通常価格|定価|メーカー希望小売価格)\s*:?$", re.I)
SOLD_OUT = re.compile(r"sold[ -]?out|out of stock|agotado|sin stock|épuisé|rupture|esaurito|non disponibile|ausverkauft|nicht verfügbar|esgotado|uitverkocht|udsolgt|utsolgt|slutsåld|slut i lager|ej i lager|wyprzedan|niedostępn|brak w magazynie|chwilowo brak|loppuunmyyty|loppu varastosta|rasprodato|nema na stanju|stok habis|loppunut|vyprodáno|tükendi|niet op voorraad|nicht (?:auf lager|lieferbar)|indisponível|売り切れ|品切れ|完売|售罄|품절|elfogyott|nincs (?:készleten|raktáron)|stoc epuizat|indisponibil|esgotat|exhaurit|εξαντλ|нет в наличии|распродано|немає в наявності|rasprodano|razprodano|vypredan|изчерпан|hết hàng|habis|stokta yok|indisponible|currently unavailable", re.I)
SIZE = re.compile(r"\d{1,3}(?:[.,/-]\d+)?|[XSML]{1,4}|\d?XL|one size|free|フリー|\d+ ?[x×] ?\d+ ?(?:cm|mm|in)?|\d+ ?(?:ml|cm|l|g|kg)", re.I)
CHOOSE = re.compile(r"^(?:choose|select|pick|elige|selecciona|escolha|choisi\w*|wählen?|scegli|kies|välj|vælg|velg|wybierz|vyberte|izaberite|izaberi|odaberite|pilih|seçin\w*|επιλέξτε|выберите|оберіть)\s+(?:(?:an?|your|the|el|la|un|una|uma|o|une|votre|ihre|eine|din|je|een|il|lo)\s+)?", re.I)
RELATED = re.compile(r"related|similar|recommend|upsell|cross-?sell|also|aussi|recently|carousel|newsletter|cookie|consent|suggest|featured|nearby", re.I)
# The heading over other records: "You may also like", "Kunden kauften auch"
OTHERS = re.compile(r"^(?:\W*)(?:you (?:may|might)|(?:customers?|people|others?) (?:also|who)|more (?:like|from)|other \w+|related|similar|recommended|recently|goes well|pairs|frequently|complete the|"
                    r"te puede|también|otros|relacionad|vous aimerez|à découvrir|autres|dans la même|passt|passend|ähnlich|kunden|das könnte|weitere|potrebbe|altri|ti potrebbe|correlati|"
                    r"veja também|você também|outros|relacionados|klienci|podobne|zobacz|może ci|andra|liknande|du kanske|kunder|andre|lignende|anderen|vergelijkbare|ook)\b|この商品を|おすすめ|関連商品|こちらも|상품|相关", re.I)
CRUMBS = re.compile(r"breadcrumb|crumb|\bfil\b|fil-ariane|migas|briciole|brotkrumen|\btrail\b|pankuzu", re.I)
MATERIALS = re.compile(r"\b(?:cotton|wool|linen|silk|cashmere|viscose|polyester|polyamide|nylon|elastane|spandex|lyocell|modal|acrylic|leather|suede|feather|down|hemp|jute|alpaca|mohair|"
                       r"bawełn\w*|wełn\w*|wiskoz\w*|poliester|jedwab|kaszmir|skóra|bavlna|vlna|hedvábí|rindsleder|kalbsleder|kaschmir|linho|poliéster|uld|silke|hør|skinn|läder|siden|zijde|pamuk|yün|keten|"
                       r"algod[oó]n|lana|lino|seda|viscosa|poli[eé]ster|poliamida|elast[aá]no?|piel|cuero|c[aá]ñamo|alpaca|pluma|coton|laine|lin|soie|cuir|élasthanne|cotone|seta|pelle|cuoio|"
                       r"poliestere|poliammide|baumwolle|wolle|leinen|seide|leder|viskose|elasthan|polyacryl|algodão|lã|couro|katoen|wol|leer|bomull|ull)\b", re.I)

# What sites call the things people ask for. First the general name, then its synonyms.
WORDS = {
    "mileage": "kilométrage kilometraje kilometerstand chilometraggio quilometragem przebieg kilometer odometer km miltal",
    "fuel": "fuel_type énergie carburant kraftstoff combustible carburante combustível paliwo brandstof brændstof drivmedel",
    "gearbox": "transmission boîte_de_vitesses boîte getriebe cambio caja_de_cambios skrzynia_biegów versnellingsbak gearkasse växellåda",
    "maker": "manufacturer artist made_by creator ophavsmand fremstillet_af kunstner tilverkare konstnär hersteller künstler fabricante artista fabricant artiste twórca",
    "accession_number": "inventory_number object_number inventarnummer inventarienummer numéro_d_inventaire número_de_inventario numero_di_inventario numer_inwentarzowy",
    "room": "gallery hall placering sala salle raum saal zaal sal",
    "speaker": "presenter speakers with ponente conférencier referent relatore",
    "start_time": "time starts hora heure uhrzeit ora tid",
    "track": "stream theme topic strand",
    "title": "name headline product_name job_title heading titulo título titre titolo nombre",
    "category": "categoría categoria catégorie kategorie product_type producttype type department section taxonomy departamento categories kategoria kategori κατηγορία категория категорія danh_mục kategorija kategória カテゴリ 분류 分类",
    "composition": "material materials fabric fabrics composición composicion composition matière matiere matières materiale materiali tejido tejidos tissu zusammensetzung materiaal materiais skład materiał svršek obermaterial tyg tecido composição samenstelling stof kvalitet materiał_główny složení materiál kumaş malzeme koostumus sammensætning 素材 材質 소재 anyag kumaş υλικό σύνθεση ύφασμα материал состав ткань матеріал склад материя material_principal chất_liệu bahan gewebe materijal sastav materiales matériaux materialien materiaali materjal bahan gornji_deo extérieur efni efnisinnihald áklæði",
    "style_ref": "model modelo modèle modell modello model_code modelcode style style_code sku ref reference référence reference_number réf artikelnummer article_number art_nr item_code product_code mpn código codigo codice indeks artikelnr artnr art_nr varenummer produktkode tuotenumero referência referencia codice_articolo varenummer varenr ürün_kodu referentienummer kod_produktu symbol 品番 型番 商品番号 商品コード 상품코드 모델명 품번 kód_zboží kód_produktu kód stok_kodu cikkszám cod_produs cod κωδικός κωδικός_προϊόντος μοντέλο артикул код код_товара модель код_товару mã_sản_phẩm kode_produk šifra kataložka",
    "colors": "color colour colours coloris couleur couleurs farbe farben farge farger farver colore colori finish finishes kleur cor kolor kolory färg färger cor cores farve kleuren barva renk väri カラー 色 颜色 색상 szín színek culoare culori χρώμα χρώματα цвет цвета колір кольори цвят màu màu_sắc warna boja boje barva farba värit culori warna boja",
    "sizes": "size volume volumes capacity capacities talla tallas taille tailles taglia taglie größe grösse maat tamanho rozmiar rozmiary storlek storlekar tamanhos größen groesse groessen größe_eu størrelse maten velikost beden koko サイズ 尺码 사이즈 용량 méret méretek mărime marime mărimi mida talla μέγεθος μεγέθη размер размеры розмір розміри kích_thước kích_cỡ ukuran veličina veľkosť velikost tamaño tamaños medida medidas koot misura misure ebat ebatlar mitat mõõdud ukuran veličina veličinu",
    "origin": "made_in country_of_origin origen origine herkunft fabricado_en fabriqué_en",
    "company": "employer organisation organization hiringorganization firm empresa entreprise azienda firma unternehmen arbeitgeber recruiter",
    "street": "streetaddress street_address address_line1 calle rue strasse straße via ulica",
    "town": "city locality addresslocality municipality village ciudad ville ort stadt città miasto",
    "county": "region state province addressregion provincia département bundesland",
    "postcode": "postalcode postal_code zip zipcode zip_code código_postal code_postal plz cap",
    "country": "addresscountry país pays land paese",
    "rent": "price monthly_rent alquiler loyer miete affitto",
    "location": "place city town joblocation address ubicación ubicacion lieu ville luogo ort standort ciudad venue miejscowość lokalizacja plats sted plaats localização",
    "venue": "location place hall stage lugar lieu sala",
    "salary": "basesalary pay wage compensation salario sueldo salaire stipendio gehalt",
    "contract": "contract_type employment_type employmenttype job_type tipo_de_contrato contrat vertragsart",
    "closing_date": "apply_by deadline closes closing validthrough valid_through application_deadline fecha_límite date_limite bewerbungsfrist scadenza",
    "date": "startdate start_date datepublished date_published published posted date_posted dateposted fecha data datum day when published_at kiedy dato datum_van dia datering datierung datation datación",
    "end_date": "enddate ends hasta until",
    "author": "by byline writer autor auteur autore creator verfasser szerző författare auteurs schrijver",
    "teacher": "instructor tutor lecturer trainer profesor professeur docente dozent kursleitung insegnante",
    "level": "difficulty moeilijkheid moeilijkheidsgraad schwierigkeitsgrad difficulté difficoltà svårighetsgrad trudność nivel niveau livello stufe schwierigkeit dificultad",
    "language": "idioma langue lingua sprache inlanguage",
    "distance": "distancia distanza distância afstand entfernung strecke länge avstånd odległość dystans délka",
    "start": "startpunt starting_point start_point punto_de_partida inicio départ point_de_départ partenza startort trailhead",
    "height": "altura hauteur höhe altezza hoogte höjd højde wysokość výška",
    "weight": "peso poids gewicht vikt vægt waga hmotnost",
    "duration": "time wandeltijd gehzeit tijd duur czas length runtime duración durée durata dauer",
    "publisher": "publishing_house editorial éditeur editore verlag herausgeber wydawnictwo förlag uitgever editora",
    "licence": "license licencia lizenz licenza",
    "year": "año année anno jahr anio ano rok år jaar yearpublished",
    "text": "articlebody article_body body content quote description",
    "summary": "description abstract excerpt resumen résumé",
    "description": "summary details about descripción beschreibung descrizione",
    "price": "cost lowprice precio prix preis prezzo preço amount rent cena pris prijs",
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


def _known():
    return {w for k, v in WORDS.items() for w in (k, *v.split())}


def key(text):
    return re.sub(r"[^\w]+", "_", re.sub(r"(?<=[a-z])(?=[A-Z])", "_", str(text))).strip("_").lower()


KNOWN = _known()
PRICES = ("price", "cost", "rent", "precio", "prix", "preis", "prezzo", "preço")


def names_for(field):
    k = key(field)
    base = k if k in WORDS else k[:-1] if k.endswith("s") and k[:-1] in WORDS else k + "s" if k + "s" in WORDS else next((b for b, v in WORDS.items() if k in v.split()[:4]), k)
    return [k, *([base] if base != k else []), *WORDS.get(base, "").split()]


def number(text):
    """1.299,00 / 1,299.00 / 1 299 / 12.50 as a number."""
    if isinstance(text, (int, float)) and not isinstance(text, bool):
        return float(text)
    m = re.search(_NUM, str(text or ""))
    if not m:
        return None
    s = re.sub(r"['’\u00a0\u202f ]", "", m.group())
    last = max(s.rfind("."), s.rfind(","))
    if last >= 0 and (len(s) - last - 1 != 3 or (s.count(".") and s.count(","))):
        s = re.sub(r"[.,]", "", s[:last]) + "." + s[last + 1:]
    else:
        s = re.sub(r"[.,]", "", s)
    return float(s)


def unlabel(value, names):
    """"Modelo 1200" is 1200 when looking for a model."""
    first, _, rest = " ".join(str(value).split()).partition(" ")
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
                if css == "article" and not h1:  # a list page: each of its records may be one
                    continue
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
                if n.tag in ("h2", "h3", "h4", "h5", "b", "strong", "p") and len(n.text) < 60 and OTHERS.match(n.text) and n.parent:
                    after = n.parent.children[n.parent.children.index(n) + 1:]
                    level = n.tag if n.tag[0] == "h" else None
                    for c in after:  # what follows the heading, up to the next one like it
                        if isinstance(c, Node):
                            if level and c.tag == level:
                                break
                            if c.one("a[href]") or c.tag == "a":
                                out.add(id(c))
                    if any(isinstance(c, Node) and id(c) in out for c in after):
                        out.add(id(n))
                if n.tag in ("nav", "header", "footer", "aside", "form") and not n.one("h1") and not (n.tag == "form" and n.one("select, button, input[type=radio]")) or RELATED.search(name) and not n.one("h1") and not (re.search(r"carousel|featured", name, re.I) and n.one("img") and not n.one("a[href]")):  # the record's own pictures may slide too
                    out.add(id(n))
            own = urlsplit(self.url).path.rstrip("/")
            window, title = self.dom.one("title"), None
            if not self.is_row:  # the main heading, or the one the window is named after where that is the shop's logo
                title = next((n for n in self.main.select("h1, h2, h3") if window and len(n.text) > 1 and window.text.startswith(n.text)), None) or self.main.one("h1")
            above = {id(a) for a in title.ancestors} if title else set()
            others = set()
            to = lambda n: urlsplit(urljoin(self.url, n.get("href"))).path.rstrip("/")
            beside = [n for n in self.main.select("a[href]") if to(n) != own and to(n).rsplit("/", 1)[0] == own.rsplit("/", 1)[0]] if title and own else []
            for n in beside if len(beside) <= 40 else []:  # priced links to records like this one are other records, whatever the heading says
                block = n
                while block.parent and id(block.parent) not in above and block.parent is not self.main and len(block.parent.text) <= 160 * max(1, len(block.parent.select("a[href]"))):
                    block = block.parent
                if money(block.text) and not block.one("select, h1"):
                    others.add(id(block))
            if 0 < len(others) <= 12:  # a record's page says its own price before theirs; a list has none there
                stack = [title.parent]
                while stack and stack[-1] is not self.main and stack[-1].parent:
                    stack.append(stack[-1].parent)
                for n in stack[-1].walk():
                    if id(n) in others:
                        break
                    if len(n.text) < 40 and money(n.text) and not any(a.tag in ("header", "nav") for a in n.ancestors):
                        out |= others
                        break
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

    @staticmethod
    def _logo(n):
        """Whether a main heading is only the shop's name, linking home."""
        link = n.one("a[href]")
        return link is not None and link.text == n.text and urlsplit(link.get("href")).path in ("", "/")

    @property
    def title(self):
        def make():
            for css in ("h1", "h2", "h3", "h4", "summary", "a") if self.is_row else ("h1",):
                for n in self.nodes(css):
                    if n.tag == "summary" and n.text:  # <summary>Long Lake <mark>Good</mark></summary>
                        return " ".join(" ".join(c for c in n.children if isinstance(c, str)).split()) or n.text
                    if n.text and (self.is_row or not self._logo(n)):
                        return n.text
            named = flat(self.schema.get("name") or self.schema.get("headline")) if self.schema else None
            if named or self.is_row or self.meta("og:title"):
                return named or (None if self.is_row else self.meta("og:title"))
            whole = self.dom.one("title")  # no main heading: the one that is in the window's title
            return next((n.text for n in self.nodes("h2, h3, h4, strong") if whole and len(n.text) > 1 and n.text in whole.text), None)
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
            best = max(named or own[:1] or [{}], key=len)
            if _types(best) & {"Product", "ProductGroup"} and not best.get("offers") and not best.get("hasVariant"):  # described twice, the price only in one of them
                twin = next((x for x in own if x.get("offers") and _types(x) & {"Product", "ProductGroup"} and best.get("name") and same(flat(x.get("name")), flat(best["name"]))
                             and (not x.get("sku") or not best.get("sku") or x["sku"] == best["sku"])), None)
                best = {**twin, **{k: v for k, v in best.items() if v not in (None, "", [])}} if twin else best
            return best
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
            title = next((n.text for n in self.dom.select("h1") if n.text and not self._logo(n)), None) or self.title
            short = [n.text for n in self.dom.walk() if n.tag in ("p", "div", "td", "nav", "small", "font", "span") and n.one("a") and len(n.children) < 12 and len(n.text) < 160]
            for line in [*self.lines[:12], *short]:  # Shop » Lamps » Lamp Gala
                names = [x for x in (x.strip() for x in re.split(r"(?:^|\s)[»›>/→＞]\s", line)) if x]
                if len(names) > 1 and title and names[-1] == title:
                    return names
            for n in self.dom.select("p, div, nav, small"):  # Home / Lamps, above the title and without it
                first = next((c for c in n.children if isinstance(c, Node) or c.strip()), None)
                if isinstance(first, Node) and first.tag == "a" and first.get("href") and (up := urlsplit(urljoin(self.url, first.get("href"))).path) and urlsplit(self.url).path.startswith(up) and up.rstrip("/") != urlsplit(self.url).path.rstrip("/") and len(n.text) < 100:
                    names = [x.strip() for x in re.split(r"\s[»›>/→＞]\s", " ".join(n.text.split())) if x.strip()]
                    if 2 <= len(names) <= 5 and names[0] == first.text:
                        return names
            for n in self.dom.walk():  # a short row of links from the home page, above the title, that is no menu
                if n.tag in ("h1", "h2") and n.text and n.text == title:
                    break
                links = n.select("a[href]") if n.tag in ("ol", "ul", "p", "div") and len(n.text) < 160 else []
                if n.tag in ("p", "div") and 1 < len(links) < 5 and re.fullmatch(r"(?:\s*[»›>→/]\s*)+", "".join(c for c in n.children if isinstance(c, str)).replace(title or "\0", "")) and not any(a.tag in ("nav", "header", "footer") for a in [n, *n.ancestors]):
                    return [a.text for a in links if a.text]  # Shop » Mugs
                if n.tag in ("p", "div"):
                    continue
                if 2 <= len(links) <= 4 and urlsplit(urljoin(self.url, links[0].get("href"))).path in ("", "/") and links[0].text and not any(a.tag in ("nav", "header", "footer") for a in [n, *n.ancestors]):
                    return [a.text for a in links if a.text]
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
                    if "json" in (n.get("type") or "") or raw.lstrip()[:1] in ("{", "["):
                        out.append(_loads(raw))
                        continue
                    for m in re.finditer(r"(?:=|\bpush\(|JSON\.parse\()\s*(?=[\[{])", raw[:3_000_000]):
                        try:
                            data, end = decode(raw, m.end())
                        except ValueError:
                            continue
                        if end - m.end() > 60:
                            for text in data if isinstance(data, list) else []:  # Next.js sends JSON inside strings: 5:["$","$L9",null,{...}]
                                for part in re.finditer(r"(?m)^\w+:(?=[\[{])", text) if isinstance(text, str) else []:
                                    try:
                                        out.append(decode(text, part.end())[0])
                                    except ValueError:
                                        continue
                            out.append(data)
                else:
                    for k, v in n.attrs.items():
                        if k.startswith((("data-", ":", "x-data"))) and v and v[:1] in "[{" and len(v) > 40:
                            out.append(_loads(v))
            return [_devalue(x) if isinstance(x, list) else x for x in out if isinstance(x, (dict, list))]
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

    def left_over(self, record):
        """What the record's part of the page says and `record` does not hold: lines and choices, in reading order."""
        have = " ".join(str(x) for v in record.values() for x in (v if isinstance(v, list) else [v]) if v not in (None, "")).lower()
        have += " " + " ".join(str(v) for v in record.values() if isinstance(v, float)).replace(".", ",")
        out, words = [], set(re.findall(r"\w+", have))
        used = {str(k).strip(" :").lower() for k, v in self.facts.items() if str(v).lower() in have}  # a label whose value was read
        for line in self.lines:
            text = " ".join(x for x in re.split(r"\s+", line) if x)
            value = re.sub(r"^[^\d:]{2,40}:\s*(?=\S)", "", text).lower()
            if len(value) > 1 and value in have:
                continue
            if len(text) > 1 and text.lower() not in have and sum(w not in words for w in re.findall(r"\w+", text.lower())) > .34 * len(text.split()) and text.strip(" :").lower() not in used and not (money(text) and len(text) < 25) and text not in out:
                out.append(text if len(text) < 90 else text[:88] + "…")
        for n in self.nodes("input"):
            v = n.get("title") or n.get("value")
            if n.get("type") in ("radio", "checkbox") and v and v.lower() not in have and v not in out:
                out.append(v)
        return out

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
                        for l in re.split(r"\n|\s[·•|]\s|(?<=\w)\.\s+(?=[^\W\d][^.:]{1,30}:\s)", re.sub(r":[ \t]*\n\s*(?=\S)", ": ", "\n".join(n.parts()))):
                            m = re.match(r"\s*([^\d:|]{2,40}?)\s*:\s*(\S.*)$", l)
                            if m and "//" not in m.group(2)[:2]:
                                add(m.group(1), re.sub(r"(?<=\w{2})\.$", "", " ".join(m.group(2).split())))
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
                    items = [x.text for x in c.children if isinstance(x, Node) and x.text] if isinstance(c, Node) and c.tag in ("ul", "ol") else []
                    t = ", ".join(items) if len(items) > 1 and all(len(x) < 30 and not re.search(r"[,:]", x) for x in items) else (c.text if c.tag not in SILENT and c.tag != "select" and not self._aside(c) else "") if isinstance(c, Node) else " ".join(c.split())
                    if t:
                        value.append(t)
                        if n.tag in ("strong", "b") or "," in t and len(items) > 1 and t == ", ".join(items):
                            break
                add(n.text, "\n".join(value)[:2000].lstrip(": \n"))
            for n in self.nodes("img[alt]"):  # an icon that names what follows it: <li><img alt="Players"> 2-5</li>
                near = n.parent
                if near and near.tag in ("li", "p", "div", "span", "td") and len(near.select("img")) == 1 and near.text and len(near.text) < 40 and len(n.get("alt")) < 30 and not near.one("a, button") and near.text != n.get("alt") and sum(
                        isinstance(c, Node) and c.tag == near.tag and c.one("img[alt]") is not None for c in (near.parent.children if near.parent else [])) > 1:
                    add(n.get("alt"), near.text)
            for n in self.nodes():  # <div>SKU <span>1234</span></div>
                inner = [c for c in n.children if isinstance(c, Node)]
                own = " ".join(" ".join(c for c in n.children if isinstance(c, str)).split())
                if len(inner) == 1 and own and len(own) < 30 and inner[0].text and len(inner[0].text) < 60 and key(own) in KNOWN and n.children[0] is not inner[0] and not inner[0].one("a, button, input"):
                    add(own, inner[0].text)
            for n in self.nodes():  # <div><span>Label</span><span>Value</span></div>, several in a row
                pair = self._pair(n)
                if pair and (key(pair[0].text) in KNOWN or sum(self._pair(c) is not None for c in n.parent.children if isinstance(c, Node)) > 1):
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
        parts = [c for c in n.children if (c.tag not in ("img", "svg", "i", "br") and not re.search(r"\bicon", f"{c.tag} {c.get('class') or ''}") if isinstance(c, Node) else c.strip())]
        if len(parts) == 2 and all(isinstance(c, Node) and c.tag in ("span", "div", "p", "b", "strong", "em", "label", "h6") for c in parts) and n.parent:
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
        for n in self.nodes():  # <div>Season 4</div>
            words = n.text.split() if len(n.text) < 30 else []
            if len(words) == 2 and key(words[0]) in names and re.fullmatch(r"\d{1,6}", words[1]) and not self._aside(n) and not n.one("a"):
                return words[1]
        return None

    # --- finding a field by name
    def pick(self, spec, own=False):
        """`own` leaves out what belongs to related records. One explicit place: "h1", "img.photo@src", "label: Salary", "json: pricing.sale", "schema: offers.price"."""
        kind, _, rest = spec.partition(":")
        if kind in ("json", "schema") and rest:
            return flat(dig(self.data if kind == "json" else self.schema, rest.strip()))
        if kind == "before" and rest and self.is_row:  # a heading above a group of rows
            top, found, wanted = [*self.dom.ancestors][-1], None, set()
            wanted = {id(n) for n in top.select(rest.strip())}
            for n in top.walk():
                if n is self.dom or n is (self.dom.children or [None])[0]:
                    return found.text if found else None
                if id(n) in wanted:
                    found = n
        if kind == "crumb" and re.fullmatch(r"\s*-?\d+\s*", rest):
            return next(iter(self.crumbs[int(rest):][:1]), None)
        if kind == "label" and rest:
            return next((v for k, v in self.facts.items() if key(k) == key(rest)), None)
        css, _, attr = spec.partition("@")
        for n in (self.dom.select(css.strip()) if css.strip() else [self.dom]):
            value = n.get(attr.strip()) if attr else n.text
            if value and own and not self.is_row and any(self._aside(a) and a.tag not in ("header", "form") for a in [n, *n.ancestors]):
                continue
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
        if k in ("images", "photos", "pictures", "gallery"):
            return self.images, "gallery"
        if k == "currency":
            currency = self.prices()[2]
            return (currency, "price") if currency else (None, None)
        if k == "category" and self.category:
            return self.category, "breadcrumb"
        if k in ("date", "published", "date_published", "posted"):
            n = next(iter(self.nodes("time")), None)
            if n:
                return n.get("datetime") or n.text, "time"
        if "_" in k:  # a phrase in the text: "First lit in 1873."
            m = re.search(rf"\b{k.replace('_', ' ')}(?:\s(?:in|on|at|by|is|was))?\s+([^.,;:]{{1,60}})", " ".join(self.lines), re.I)
            if m:
                return m.group(1).strip(), "text"
        return None, None

    def _data_field(self, field):
        """A field of the embedded JSON by its name, the least nested first."""
        for want in names_for(field):
            hits = [(path.count("."), flat(v)) for path, v in walk(self.data) if path and not re.search(r"pric|variant|image|related|recommend", path, re.I) and key(re.split(r"[.\]]", path)[-1]) == want and v not in (None, "", [], {})]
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
                            pair = self._pair(n)
                            if pair and (key(pair[0].text) in names or len(pair[0].text) < 25 and pair[0].tag in ("b", "strong", "label") and len(pair[1].text) < 60):
                                return pair[1].text, f"{attr}: {token}"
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
            for blob in self.blobs if not self.is_row else []:  # a gallery's own settings
                for path, v in walk(blob):
                    if isinstance(v, str) and re.search(r"gallery", path, re.I) and re.search(r"^(?:https?:/)?/\S+\.(?:jpe?g|png|webp|avif)\b", v):
                        return urljoin(self.url, v)
            shown = [n for n in self.nodes("img") if not re.search(r"logo|icon|flag|badge|sprite|payment", f"{n.get('class') or ''} {n.get('src') or ''} {n.get('alt') or ''}", re.I)]
            home = lambda n: any(a.tag == "a" and re.fullmatch(r"/?(?:index\.\w+)?", urlsplit(urljoin(self.url, a.get("href") or "x")).path) for a in n.ancestors)
            for n in sorted(shown, key=home):  # the site's banner links to its home page
                src = n.get("data-src") or n.get("data-original") or n.get("src") or (n.get("srcset") or "").split(" ")[0]
                if src and not src.startswith("data:"):
                    return urljoin(self.url, src)
            return None
        return self._once("image", make)

    @property
    def images(self):
        """Every picture of the record, the main one first."""
        def make():
            from gallery import gallery
            return gallery(self)
        return self._once("images", make)

    @property
    def category(self):
        names = [c for c in self.crumbs if not same(c, self.title) and not (len(c) > .7 * len(self.title or "") and c.lower() in (self.title or "").lower()) and not re.fullmatch(r"(?:home|inicio|accueil|start|startseite|início|hem|hjem|úvod|domů|etusivu|strona główna|főoldal|ana sayfa|forside|ホーム|トップ|首页|홈|商品一覧|\W+|all.*|todos?|tout.*|shop|tienda|boutique|products?|productos?)", c.strip(), re.I)]
        return names[-1] if names else None

    def shown_prices(self):
        """[(amount, currency, struck out)] in reading order."""
        def make():
            seen, out, where, spots = set(), [], [], []  # `spots`: the element of each amount in `out`
            self._memo["price_nodes"], self._memo["price_spots"] = where, spots
            for n in self.nodes():
                own = " ".join(" ".join(c for c in n.children if isinstance(c, str)).split())
                whole = n.text if len(n.text) < 40 else own
                if not own or not re.search(r"\d", whole) or len(whole) > 60 or any(id(a) in seen for a in n.ancestors):
                    continue
                found = money(own) or (money(whole) if not any(money(c.text) for c in n.children if isinstance(c, Node)) else [])
                if found:
                    if not money(own):  # read from the whole element: its parts say nothing more
                        seen.add(id(n))
                    where.append(n)
                    up = [n, *[a for a in n.ancestors][:3]]
                    struck = any(a.tag in ("del", "s", "strike") or OLD_PRICE.search(re.sub(r"[_-]|(?<=[a-z])(?=[A-Z])", " ", f"{a.get('class') or ''} {a.get('data-price-type') or ''}")) or "line-through" in (a.get("style") or "") for a in up[:3]) or any(a.tag in ("del", "s", "strike") for a in [*n.ancestors][:6]) or bool(OLD_LABEL.match(_label_before(n)))
                    if re.search(r"\bstandard|\blist\b", own_ := f"{n.get('class') or ''} {n.parent.get('class') if n.parent and n.parent.tag == 'span' else ''}".replace("-", " ")) and re.search(r"pri[cx]", own_):  # price-standard beside price-final
                        box = next((a for a in list(n.ancestors)[:4] if a.one("[class*=final], [class*=sale-price], [class*=special]")), None)
                        struck = struck or any(money(x.text) and x is not n and n not in x.walk() for x in (box.select("[class*=final], [class*=sale-price], [class*=special]") if box else []))
                    named = any(re.search(r"pri[cx]|prec|prei|prez|preço|amount", f"{a.get('class') or ''} {a.get('itemprop') or ''} {a.get('id') or ''}", re.I) for a in up)
                    said, last = own if money(own) else whole, 0
                    for (v, c), m in zip(found, MONEY.finditer(said)):  # "Was £90.00", "De: R$ 90,00"
                        if SAVED.search(said[last:m.start()]):  # "You save £12.00"
                            last = m.end()
                            continue
                        spots.append(n)
                        out.append((v, c, struck or bool(OLD_LABEL.match(said[last:m.start()].strip())), named))
                        last = m.end()
            return out
        return self._once("shown", make)

    @property
    def second_price(self):
        """The text around the price when it holds a higher amount that was read as neither price nor old price."""
        now, before, _ = self.prices()
        self.shown_prices()
        for n in [] if now is None or before else self._memo["price_nodes"]:
            if now not in [v for v, _ in money(n.text)]:
                continue
            for a in [n, *n.ancestors][:3]:
                if len(a.text) > 140 or a is self.main:
                    break
                if any(now * 1.02 < v < now * 3 for v, _ in money(a.text)) and not re.search(r"\d\s*[-–]\s*\D{0,4}\d", a.text):
                    return a.text
        return None

    @property
    def is_list(self):
        """Whether the first price belongs to one of several alike blocks, as in a list of products."""
        def make():
            self.shown_prices()
            h1, order = self.dom.one("h1"), {id(n): i for i, n in enumerate(self.nodes())}
            after = [n for n in self._memo["price_nodes"] if h1 and order.get(id(n), 0) > order.get(id(h1), 10**9)]  # not "free delivery from 5.000" above it
            node = next(iter(after or self._memo["price_nodes"]), None)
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
            live = [x for x in shown if not x[2] and x[3]] or [x for x in shown if not x[2]] or shown[:1]
            if len(live) > 1 and not any(x[3] for x in live):  # "Shipping 25.00" in a menu comes before the title, the price after it
                h1, order = self.dom.one("h1"), {id(n): i for i, n in enumerate(self.nodes())}
                spots = self._memo["price_spots"]
                if h1 and id(h1) in order and len(spots) == len(shown):
                    live = [x for x, n in zip(shown, spots) if not x[2] and order.get(id(n), 0) > order[id(h1)]] or live
            h1_, spots_ = self.dom.one("h1"), self._memo["price_spots"]
            if h1_ and live and len(spots_) == len(shown) and not any(x[2] for x in shown):  # only "Free delivery from 500.000" above the title: no price
                order_ = {id(n): i for i, n in enumerate(self.nodes())}
                in_banner = lambda x, n: not x[3] and order_.get(id(n), 10**9) < order_.get(id(h1_), -1) and len(re.findall(r"[^\W\d_]{2,}", MONEY.sub("", n.text))) >= 3
                if all(in_banner(x, n) for x, n in zip(shown, spots_)):
                    live = []
            now = before = currency = None
            offers = self.schema.get("offers") if self.schema else None
            family = not offers and bool(self.schema.get("hasVariant"))
            if family:
                each = [v["offers"] if isinstance(v["offers"], list) else [v["offers"]] for v in _dicts(self.schema.get("hasVariant")) if isinstance(v, dict) and v.get("offers")]
                costs = [(min(p), i) for i, x in enumerate(each) if (p := [n for o in x if isinstance(o, dict) for n in [_offer_price(o)] if n is not None])]
                offers = each[min(costs)[1]] if costs else None
                family = bool(costs)
            for o in offers if isinstance(offers, list) else [offers]:
                if isinstance(o, dict):
                    spec = o.get("priceSpecification")
                    spec = _dicts(spec)
                    v = _offer_price(o)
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
                now, currency = live[0][0], live[0][1] if live[0][1] not in ("USD", "SEK") else None
            if now is not None and not before and (not family or any(x[0] == now for x in live)):
                before = next((x[0] for x in shown if x[2] and x[0] > now and x[0] < now * 20), None)
            told = self.meta("product:price:currency") or self.meta("og:price:currency") or self.meta("priceCurrency")
            if not currency:  # "$" is the dollar of whoever the shop is
                currency = next((x[1] for x in shown), None)
                if currency == "SEK" and not re.search(r"\bSEK\b", self.dom.text):  # "kr" is the krone of four countries
                    lang = (self.dom.one("html").get("lang") or "").lower()[:2] if self.dom.one("html") else ""
                    site = (urlsplit(self.url).hostname or "").rsplit(".", 1)[-1]
                    currency = told or next((c for c in ("NOK", "DKK", "ISK") if re.search(rf"\b{c}\b", self.dom.text)), None) or KRONER.get(site) or KRONER.get(lang) or currency
                if currency == "USD" or not currency:
                    said = self.dom.text if currency else ""
                    region = (self.dom.one("html").get("lang") or "").lower().replace("_", "-") if self.dom.one("html") else ""  # fr-CA
                    currency = told or next((c for w, c in DOLLARS if re.search(w, said, re.I)), None) or next((c for t, c in DOLLAR_SITES if (urlsplit(self.url).hostname or "").endswith(t)), None) or next((c for t, c in DOLLAR_SITES if region.endswith("-" + t[1:])), currency)
            return now, before if before and now is not None and before > now else None, currency
        return self._once("prices", make)

    @staticmethod
    def several(value):
        """The values that one text lists: "Red, Blue / Green"."""
        apart = r"\s*[/|;]\s*|,\s+" if re.search(r"\d,\d.*[/|;]|[/|;].*\d,\d", value) else r"\s*[,/|;]\s*"
        return [x for x in dict.fromkeys(x.strip() for x in re.split(apart, value)) if x]

    def options(self, field):
        """Choices for `sizes` or `colors`: structured data, embedded variants, select boxes, swatches, labels."""
        names = names_for(field)
        plain = lambda v: [x for x in dict.fromkeys(str(y).strip() for y in (v if isinstance(v, list) else re.split((r"\s*[/|;]\s*|,\s+" if re.search(r"\d,\d.*[/|;]|[/|;].*\d,\d", str(v)) else r"\s*[,/|;]\s*") + r"|\s(?:and|y|e|et|und|och|og|i|en)\s", str(v)))) if x]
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
        slug, elsewhere = re.sub(r"\.\w+$", "", urlsplit(self.url).path.rstrip("/").split("/")[-1]), []
        for blob in self.blobs:  # {"code": "color", "options": [{"label": "Blue"}]}
            for path, v in walk(blob):
                if isinstance(v, dict) and {key(v[k]) for k in ("code", "label", "name", "attribute", "title") if isinstance(v.get(k), str)} & set(names):
                    choices = next((v[k] for k in ("options", "values", "items", "choices") if isinstance(v.get(k), list)), [])
                    got = [x if isinstance(x, str) else next((x[k] for k in ("label", "name", "title", "value") if isinstance(x.get(k), str)), None) for x in choices if isinstance(x, (str, dict))]
                    if any(got):
                        elsewhere.append((path, plain([x for x in got if x])))
        if elsewhere:  # the JSON may hold other records too: those under this one's name, or else what is alone there
            own = [x for path, got in elsewhere if slug and re.search(rf"(?<![\w-]){re.escape(slug)}(?![\w-])", path) for x in got]
            if own or all(got == elsewhere[0][1] for _, got in elsewhere):
                return plain(own or elsewhere[0][1])
        for t in self.nodes("table"):  # stock by size and color
            rows = [[c.text for c in tr.children if isinstance(c, Node) and c.tag in ("td", "th")] for tr in t.select("tr")]
            rows = [r for r in rows if r]
            if len(rows) > 1 and len(rows[0]) > 1 and all(len(r) == len(rows[0]) and all(re.fullmatch(r"[○◯●△▲×✕✓✔x–-]|\d{1,3}", x) for x in r[1:]) for r in rows[1:]):
                across, down = rows[0][1:], [r[0] for r in rows[1:]]
                sized = lambda v: all(SIZE.fullmatch(x) for x in v)
                if sized(across) != sized(down):
                    return across if sized(across) == (field == "sizes") else down
        for n in self.nodes("select"):
            label = " ".join([n.get("name") or "", n.get("id") or "", n.get("aria-label") or "", n.get("class") or "", _label_before(n)])
            told_ = next((x.text for x in self.dom.select(f'label[for="{n.get("id")}"]')), "") if n.get("id") and '"' not in n.get("id") else ""
            tokens = {key(t) for t in re.split(r"[^\w]+|_", label)} | {key(told_), key(CHOOSE.sub("", told_))}
            choices = [self._choice(o) for o in n.select("option")]
            choices = [c for c in choices if c]
            label_ = _label_before(n) or next((x.text for x in self.dom.select(f'label[for="{n.get("id")}"]')), "") if '"' not in (n.get("id") or "") else ""
            heads = [key(x) for x in label_.split("/")]
            if len(heads) > 1 and choices and all(len(c.split(" / ")) == len(heads) for c in choices):  # "Color / Size": "Moss / Small"
                at = next((i for i, h in enumerate(heads) if h in names or h.split("_")[0] in names), None)
                if at is not None:
                    return list(dict.fromkeys(c.split(" / ")[at].strip() for c in choices))
            letters = choices and all(SIZE.fullmatch(c) for c in choices)
            if tokens & set(names) or (field == "sizes" and letters and not re.search(r"qty|quant|cantidad|menge", label, re.I)):
                return choices
        groups = {}
        for n in self.nodes("input[type=radio]"):  # each name is one choice
            groups.setdefault(n.get("name"), []).append(n)
        for name, inputs in groups.items():
            box = next((a for a in inputs[0].ancestors if len([x for x in a.select("input[type=radio]") if x.get("name") == name]) == len(inputs)), None)
            legend = box and (box.one("legend") or next((a.one("legend") for a in [*box.ancestors][:2] if a.tag == "fieldset"), None))
            said = [legend.text if legend else "", name or "", *[_label_before(x) for x in ([box, *[*box.ancestors][:2]] if box else [])]]
            own = next((c.text if isinstance(c, Node) else c.strip() for c in box.children if (c.text if isinstance(c, Node) else c.strip())), "") if box else ""
            first = next((c for c in box.children if isinstance(c, Node)), None) if box else None
            if own and first is not None and first.text == own and not first.one("input") and len(own) < 40:
                said = [own, name or ""]  # the group's own label, not the one of the group before it
            elif own and len(own) < 40:
                said.append(CHOOSE.sub("", own))
            if {key(t) for x in said for t in (x, *re.split(r"[^\w]+|_", x)) if t} & set(names):
                got = []
                for n in inputs:
                    label = next((a for a in n.ancestors if a.tag == "label"), None) or (self.dom.one(f'label[for="{n.get("id")}"]') if n.get("id") and '"' not in n.get("id") else None)
                    got.append(n.get("title") or (label.text or label.get("aria-label") or label.get("title") if label else None) or n.get("aria-label") or n.get("value"))
                return [y for x in got if x for y in [self._extra(x)] if y]
        for n in self.nodes():
            name = {key(t) for t in re.split(r"[^\w]+|_", f"{n.get('class') or ''} {n.get('id') or ''} {n.get('aria-label') or ''} {n.get('data-option-name') or ''}")}
            if name & set(names) and n.tag in ("ul", "ol", "div", "fieldset"):
                items = [c for c in n.walk() if c is not n and c.tag in ("li", "label", "button", "a", "input") and not any(d.tag in ("li", "label", "button", "a") for d in c.walk() if d is not c)]
                got = [c.text or c.get("title") or c.get("aria-label") or c.get("value") for c in items]
                got = [x for x in dict.fromkeys(got) if x and len(x) < 40]
                if got:
                    return got
        for n in self.nodes():  # a label, then buttons that may name their choice only in an attribute
            if len(n.text) < 40 and key(CHOOSE.sub("", re.sub(r"\W+$", "", n.text))) in names and n.parent and n.tag in ("span", "p", "label", "div", "h2", "h3", "h4", "h5", "strong", "b", "legend", "dt") and not n.one("button, a, input"):
                after = n.parent.children[n.parent.children.index(n) + 1:]
                near = next((x for x in after if isinstance(x, Node)), None)  # <h2>Colour</h2><ul><li><img alt="Oat"></li></ul>
                pictures = [i.get("alt") for i in near.select("img[alt]") if i.get("alt")] if near is not None and near.tag in ("ul", "ol", "div") and not near.text else []
                if pictures and all(len(x) < 40 for x in pictures):
                    return list(dict.fromkeys(pictures))
                listed = [x for x in near.children if isinstance(x, Node)] if near is not None and near.tag in ("ul", "ol") else []
                if listed and all(x.tag == "li" and 0 < len(x.text) < 40 and not x.select("a, button, input") for x in listed):
                    return list(dict.fromkeys(x.text for x in listed))
                plain_ = [x for x in after if isinstance(x, Node) and x.text]
                if plain_ and len({(x.tag, (x.get("class") or "x").split()[0]) for x in plain_}) == 1 and plain_[0].tag in ("span", "label") and plain_[0].get("class") and n.tag in ("label", "span", "strong", "b") and all(len(x.text) < 30 and not x.select("a, button, input") for x in plain_):
                    return [x.text for x in plain_]  # <label>Size</label><span class=size>S</span><span class=size>M</span>
                items = [c for x in after if isinstance(x, Node) for c in x.walk() if c.tag in ("button", "a", "input") or c is x and c.tag in ("span", "label", "li") and c.get("title")]
                got = [re.sub(r"^.*\b(?:" + "|".join(map(re.escape, names)) + r")\b\W*", "", c.text or c.get("title") or c.get("aria-label") or c.get("value") or c.get("alt") or "", flags=re.I).strip() for c in items]
                got = [x for x in dict.fromkeys(got) if x and len(x) < 40]
                if got:
                    return got
        said = [re.match(r"([^\d:]{2,20}?)\s*:\s*(\S.{0,38})$", n.get("aria-label") or n.get("title") or "") for n in self.nodes("button, a, input, label, span")]  # aria-label="Colour: Slate"
        got = [m.group(2) for m in said if m and key(m.group(1)) in names]
        if len(got) > 0:
            return list(dict.fromkeys(got))
        value = self.fact(field)
        return plain(value) if value and len(value) < 200 else []

    @staticmethod
    def _choice(option):
        text = option.text
        if not text or option.get("value") in ("", "*", "**") or re.match(r"(?:-|\[|choose|select|elige|elegir|selecciona|choisi|scegli|wähle|bitte|--)", text, re.I):
            return None
        return Page._extra(re.sub(r"\s*[-–(,\[]\s*[^-–(,\[]*(?:" + SOLD_OUT.pattern + r").*$", "", text, flags=re.I).strip())

    @staticmethod
    def _extra(choice):
        """"Large (+€6.00)" is the size Large."""
        cut = re.search(r"\s*[(\[]?\s*[+-]\s*(?:(?:" + _SIGN + r")\s?(?:" + _NUM + r")|(?:" + _NUM + r")\s?(?:" + _SIGN + r"))\s*[)\]]?\s*$", choice)
        return choice[:cut.start()].strip() if cut and cut.start() else choice.strip()

    @staticmethod
    def _one_choice(n):
        """Whether what is sold out is one size or color among others that are not."""
        row = next((a for a in [n, *n.ancestors][:4] if a.tag in ("tr", "li", "label", "button")), None)
        others = [c for c in row.parent.children if isinstance(c, Node) and c.tag == row.tag and c is not row and not c.one("th")] if row is not None and row.parent else []
        return bool(others) and any(not SOLD_OUT.search(c.text) for c in others) and len(row.text) < 80 and any(SIZE.fullmatch(x) for x in re.split(r"[\s(\[]+", row.text))

    @property
    def available(self):
        def make():
            said = []
            offers = self.schema.get("offers") if self.schema else None
            offers = [*offers] if isinstance(offers, list) else [offers]
            for v in self.schema.get("hasVariant") or [] if self.schema else []:
                offers += (v["offers"] if isinstance(v["offers"], list) else [v["offers"]]) if isinstance(v, dict) and v.get("offers") else []
            for o in offers:
                if isinstance(o, dict) and o.get("availability"):
                    said.append(flat(o["availability"]) in ("available", "pre-order", "BackOrder"))
            if said:
                return any(said)
            for path, v in walk(self.data):
                k = key(re.split(r"[.\]]", path)[-1]) if path else ""
                if re.fullmatch(r"(?:is_)?(?:available|in_stock|on_stock|instock|stock|availability|inventory|stock_quantity|purchasable|salable|sellable|buyable|orderable)", k) and isinstance(v, (bool, int, str)):
                    said.append(v if isinstance(v, bool) else v > 0 if isinstance(v, int) else not SOLD_OUT.search(v.replace("_", " ")) and v.lower() not in ("false", "0", "no", "outofstock"))
                elif re.fullmatch(r"(?:is_)?sold_?out|out_of_stock", k):
                    said.append(not v)
            if said:
                return any(said)
            options = {id(x) for n in self.nodes("option") for x in [n]}
            for n in self.nodes():
                own = " ".join(c for c in n.children if isinstance(c, str))
                state = re.sub(r"[_-]", " ", n.get("class") or "").lower()  # <div class="stock unavailable">, whatever the language
                if n.text and re.search(r"\bstock unavailable\b|\bunavailable stock\b|\bout ?of ?stock\b", state) and len(n.text) < 60 and not n.one("select, button, input") and n.tag in ("div", "p", "span", "strong") and not self._one_choice(n):
                    return False
                if id(n) not in options and len(own) < 60 and SOLD_OUT.search(own) and not self._one_choice(n):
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
            told = self._data_field("composition")
            told = ", ".join(map(str, told)) if isinstance(told, list) else str(told or "")
            if shares(told) and len(told) < 300:
                return told
            hits = [l for l in self.lines if shares(l) and len(l) < 300]
            return hits[0] if hits else str(value) if value else None
        return self._once("composition", make)


def _devalue(flat_):
    """Nuxt and SvelteKit send JSON as one list whose objects hold positions in it: [{"name": 1}, "Lamp"] is {"name": "Lamp"}."""
    first = flat_[0] if flat_ else None
    if len(flat_) < 4 or not isinstance(first, (dict, list)) or not first or not all(type(i) is int and -9 < i < len(flat_) for i in (first.values() if isinstance(first, dict) else first if not isinstance(first[0], str) else first[1:])):
        return flat_
    left = [200_000]

    def at(i, depth=0):
        left[0] -= 1
        if type(i) is not int or not 0 <= i < len(flat_) or depth > 30 or left[0] < 0:
            return None
        v = flat_[i]
        if isinstance(v, dict):
            return {k: at(x, depth + 1) for k, x in v.items()}
        if isinstance(v, list):
            if v and isinstance(v[0], str):  # ["Reactive", 4]
                return at(v[1], depth + 1) if len(v) == 2 else None
            return [at(x, depth + 1) for x in v]
        return v
    return at(0)


def _dicts(v):
    return v if isinstance(v, list) else [v] if isinstance(v, dict) else []


def _offer_price(o):
    spec = _dicts(o.get("priceSpecification"))
    return number(o.get("lowPrice") or o.get("price") or (spec[0].get("price") if spec and isinstance(spec[0], dict) else None))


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


def group(node):
    """A heading with what follows it, up to the next one like it: a record with no element of its own."""
    if not re.fullmatch(r"h[2-6]", node.tag) or not node.parent:
        return node
    out = Node("section", (), node.parent)
    after = node.parent.children[node.parent.children.index(node) + 1:]
    out.children = [node]
    for c in after:
        if isinstance(c, Node) and re.fullmatch(r"h[1-6]", c.tag) and c.tag <= node.tag:
            break
        out.children.append(c)
    return out


def _label_before(node):
    if not node.parent:
        return ""
    before = node.parent.children[:node.parent.children.index(node)]
    text = next((t for t in ((c.text if isinstance(c, Node) else c).strip() for c in reversed(before)) if t), "")
    if not text and (node.parent.tag in ("td", "dd") or node.parent.tag == "span" and len(node.parent.children) == 1):  # <th>Size</th><td><select>
        return _label_before(node.parent)
    return text if len(text) < 40 and not re.search(r":\s*\S", text) else ""


KRONER = {"no": "NOK", "nb": "NOK", "nn": "NOK", "dk": "DKK", "da": "DKK", "is": "ISK"}
DOLLARS = ((r"australian dollar|\bAUD\b", "AUD"), (r"canadian dollar|\bCAD\b", "CAD"), (r"new zealand dollar|\bNZD\b", "NZD"), (r"singapore dollar|\bSGD\b", "SGD"), (r"hong kong dollar|\bHKD\b", "HKD"),
           (r"pesos? mexican|\bMXN\b", "MXN"), (r"pesos? argentin|\bARS\b", "ARS"), (r"pesos? chilen|\bCLP\b", "CLP"), (r"pesos? colombian|\bCOP\b", "COP"), (r"pesos? uruguay|\bUYU\b", "UYU"))
DOLLAR_SITES = ((".au", "AUD"), (".ca", "CAD"), (".nz", "NZD"), (".sg", "SGD"), (".hk", "HKD"), (".mx", "MXN"), (".ar", "ARS"), (".cl", "CLP"), (".co", "COP"), (".uy", "UYU"))
ZERO_DECIMAL = {"JPY", "KRW", "CLP", "VND", "ISK", "IDR", "COP", "HUF", "PYG", "UGX", "TZS", "XAF", "XOF", "MMK", "LAK", "KHR"}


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
        if re.search(r"list|orig|regular|compare|was|old|rrp|msrp|before|strike|full|crossed|previous", last):
            before.append(amount)
        elif re.search(r"sale|now|current|final|special|discounted|reduced|promo|min|low", last):
            now.append((amount, v))
        elif re.search(r"(?<!whole)sale|discounted|special|reduced|promo", path, re.I):  # price.discounted.value.amount
            now.append((amount, v))
            before += [x for x, _ in plain[:1] if x > amount]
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
