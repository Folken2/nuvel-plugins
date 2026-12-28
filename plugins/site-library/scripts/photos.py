"""Downloads the picture of each record, as files named after it.

Pictures often live on an image host of their own, so here, and only here, a request may leave the site. That host's
robots.txt counts, addresses inside a private network are refused, and only real pictures are kept. Parsers never get this.
"""
from __future__ import annotations

import hashlib, ipaddress, os, re, socket
from collections import Counter
from urllib.parse import urljoin, urlsplit

import scout

COLUMNS = ("image", "photo", "picture")
WIDTH = 1200  # asked of Shopify, which resizes; other sites give the size they give
MAX_NEW_BYTES = 2_000_000_000  # in one go
MAX_GONE = 20  # pictures missing in a row


def kind(body):
    """The file extension of a picture, or None. The server's word for it is not enough: a refusal can be a page with status 200."""
    if len(body) < 100:  # a tracking pixel
        return None
    if body[:3] == b"\xff\xd8\xff":
        return "jpg"
    if body[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if body[:4] == b"RIFF" and body[8:12] == b"WEBP":
        return "webp"
    if body[:4] == b"GIF8":
        return "gif"
    return "avif" if body[4:12] in (b"ftypavif", b"ftypavis") else None


def public(host):
    """False for an address inside a private network, which a page could name to reach what only this computer can."""
    try:
        found = [host] if ipaddress.ip_address(host) else []
    except ValueError:
        try:
            found = [x[4][0] for x in socket.getaddrinfo(host, None)]
        except OSError:
            found = []  # behind a proxy names may not resolve here; the request itself will tell
    return all(ipaddress.ip_address(x.split("%")[0]).is_global for x in found)


def address(record):
    """Where a record's picture is, or None."""
    from pages import key
    for name, v in record.items():
        if key(name) in COLUMNS:
            v = v[0] if isinstance(v, list) and v else v
            if isinstance(v, str) and v.strip():
                url = urljoin(record["url"], v.strip())
                return url if urlsplit(url).scheme in ("http", "https") and urlsplit(url).hostname else None
    return None


def addresses(record, gallery):
    """The main picture, and with `gallery` the others, which every record of a store or with an image column carries."""
    from gallery import same_picture
    main, others = address(record), next((record[k] for k in ("images", "photos", "pictures", "gallery") if isinstance(record.get(k), list)), [])
    found = {same_picture(main): main} if main else {}
    for v in others if gallery or not main else []:
        url = urljoin(record["url"], v) if isinstance(v, str) and v else ""
        if urlsplit(url).scheme in ("http", "https") and urlsplit(url).hostname:
            found.setdefault(same_picture(url), url)
    return list(found.values())[:None if gallery else 1]


def shared(records):
    """Pictures beside the main one that many records have: a size guide, a delivery banner."""
    seen = Counter(u for r in records for u in addresses(r, True)[1:])
    return {u for u, n in seen.items() if n >= 5 and n > .2 * len(records)}


class Photos(scout.Fetcher):
    def __init__(self, start_url, workdir, key=None):
        self.start_url, self.folder = start_url, workdir / "images" / (key or scout.site_key(start_url))
        self.workdir, self.closed, self.mirror, self.new_bytes, self._ready = workdir, {}, True, 0, False
        self.files = {f.stem.rsplit("-", 1)[-1]: f for f in self.folder.glob("*-*.*") if f.suffix != ".part"}

    def _sized(self, url, page_url):
        """Shopify's image host mirrors the store's own /cdn/shop/ path, so photos stay on the store's domain."""
        p = urlsplit(url)
        if self.mirror and p.netloc == "cdn.shopify.com" and "/files/" in p.path:
            url = f"https://{urlsplit(page_url).netloc}/cdn/shop/files/{p.path.rsplit('/files/', 1)[1]}" + (f"?{p.query}" if p.query else "")
        if "/cdn/shop/" in url or p.netloc == "cdn.shopify.com":  # resize only: drop the theme's own crop settings
            version = re.search(r"[?&](v=\d+)", url)
            url = url.split("?")[0] + "?" + (version.group(1) + "&" if version else "") + f"width={WIDTH}"
        return url

    def kept(self, url):
        """The file of a picture downloaded before, or None."""
        return self.files.get(hashlib.sha256(url.encode()).hexdigest()[:12])

    def _download(self, url):
        if not self._ready:  # robots.txt is asked for only when there is something to download
            super().__init__(self.start_url)
            self._ready = True
        for _ in range(6):
            host = scout.site_key(url)
            if urlsplit(url).scheme not in ("http", "https") or not host:
                raise scout.ScoutError(f"Not a web address: {url}")
            if host in self.closed:
                raise scout.Blocked(self.closed[host])
            try:
                if not (host == self.host or host.endswith("." + self.host)) and not public(host):
                    raise scout.Blocked(f"{host} is inside a private network")
                if not self._rules(url).allowed(url):
                    raise scout.Blocked(f"robots.txt disallows {url}")
                body, _, location = self._once(url)
            except scout.Blocked as e:
                self.closed[host] = str(e)  # one refusal is enough: that host is not asked again
                raise
            if location is None:
                return body
            url = urljoin(url, location)
        raise scout.ScoutError(f"Too many redirects: {url}")

    def take(self, url, page_url, title=""):
        """The file with this picture, downloaded unless it is here already."""
        if self.kept(url):
            return self.kept(url)
        asked = self._sized(url, page_url)
        try:
            body = self._download(asked)
        except scout.HttpError as e:
            if e.status not in (404, 410) or not self.mirror or urlsplit(url).netloc != "cdn.shopify.com":
                raise
            self.mirror = False  # this store does not mirror them
            body = self._download(self._sized(url, page_url))
        ext = kind(body)
        if not ext:
            raise scout.ScoutError(f"Not a picture: {url}")
        name = re.sub(r"[\W_]+", "-", str(title).lower()).strip("-")[:60].strip("-") or "photo"
        digest = hashlib.sha256(url.encode()).hexdigest()[:12]
        file = self.folder / f"{name}-{digest}.{ext}"
        self.folder.mkdir(parents=True, exist_ok=True)
        part = file.with_suffix(".part")
        part.write_bytes(body)
        os.replace(part, file)
        self.new_bytes += len(body)
        self.files[digest] = file
        return file

    def label(self, records):
        """Writes each record's files, relative to the workdir: the main one in `image_file`, all of them in `image_files`."""
        sites = shared(records)
        for r in records:
            urls = [u for u in addresses(r, True) if u not in sites]
            files = [self.kept(u) for u in urls]
            r["image_file"] = files[0].relative_to(self.workdir).as_posix() if files and files[0] else None
            r["image_files"] = [f.relative_to(self.workdir).as_posix() for f in files if f]

    def collect(self, records, again, gallery=False):
        """Downloads what is missing and says how it went. Never raises for a picture: the records are already read."""
        wanted, sites = {}, shared(records) if gallery else set()
        for r in records:
            name = next((v for k, v in r.items() if k not in ("site", "url") and isinstance(v, str) and v and "/" not in v[:12]), "")
            for i, u in enumerate(addresses(r, gallery)):
                if u not in sites:
                    wanted.setdefault(u, (r["url"], f"{name[:50]} {i + 1}" if i else name))
        todo = [(u, *x) for u, x in wanted.items() if not self.kept(u)]
        if gallery and not any(isinstance(r.get("images"), list) for r in records):
            print("These records were read before galleries were kept: `crawl URL --gallery` reads them again.")
        if not wanted:
            return
        if todo:
            print(f"Downloading {len(todo)} photos, about {max(1, round(len(todo) * (scout.MIN_DELAY + .4) / 60))} min", flush=True)
        failed, stopped, bad, gone = [], None, 0, 0
        for i, (u, page_url, name) in enumerate(todo, 1):
            try:
                self.take(u, page_url, name)
                bad = gone = 0
            except scout.Blocked as e:
                failed.append(str(e))
            except scout.ScoutError as e:
                failed.append(str(e))
                missing = isinstance(e, scout.HttpError) and e.status in (404, 410)
                gone, bad = (gone + 1, bad) if missing else (gone, bad + 1)
                if bad >= scout.MAX_CONSECUTIVE_FAILURES or gone >= MAX_GONE:
                    stopped = f"{max(bad, gone)} in a row failed, last: {e}"
            if not self._ready:  # the site itself did not let us in
                stopped = failed[-1]
            if self.new_bytes >= MAX_NEW_BYTES:
                stopped = f"{self.new_bytes / 1e9:.1f} GB downloaded in one go"
            if stopped:
                break
            if i % 25 == 0:
                print(f"{i}/{len(todo)} photos", flush=True)
        if sites:
            print(f"Left out {len(sites)} pictures that many records share, such as {min(sites)}")
        have = sum(1 for u in wanted if self.kept(u))
        print(f"{have} of {len(wanted)} photos in {self.folder}")
        for host, why in self.closed.items():
            print(f"PHOTOS REFUSED by {host}: {why}. Tell the user; don't fetch them another way.")
        other = [x for x in failed if x not in self.closed.values() and x != stopped]
        if other:
            print(f"{len(other)} photos could not be downloaded, such as: {other[0]}")
        if stopped:
            print(f"PHOTOS STOPPED: {stopped}. `{again}` goes on from here.")
        url, n = Counter(filter(None, map(address, records))).most_common(1)[0]
        if n >= 5 and n > .2 * len(records):
            print(f"CHECK: {n} of {len(records)} records have the same picture, {url}. Is it a logo or a placeholder?")
