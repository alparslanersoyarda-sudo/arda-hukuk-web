#!/usr/bin/env python3
"""Read-only static site audit. Run from repository root: python3 .github/scripts/arda_web_audit.py."""
import collections
import datetime
import json
import pathlib
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parents[2]
BASE = "https://alparslanersoyarda-sudo.github.io/arda-hukuk-web/"
LOCALES = {"en", "ru", "bg", "el"}
errors, warnings = [], []
pages = {}

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids, self.links, self.alts, self.canon, self.schemas = set(), [], {}, [], []
        self.lang, self.title, self.h1, self.dates = "", 0, 0, []
        self._schema = None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html": self.lang = a.get("lang", "")
        if tag == "title": self.title += 1
        if tag == "h1": self.h1 += 1
        if a.get("id"): self.ids.add(a["id"])
        if tag == "a" and a.get("href"): self.links.append(a["href"])
        if tag == "link" and a.get("href"):
            rel = a.get("rel", "").split()
            if "canonical" in rel: self.canon.append(a["href"])
            if "alternate" in rel and a.get("hreflang"):
                self.alts[a["hreflang"]] = a["href"]
            if "stylesheet" in rel: self.links.append(a["href"])
        if tag in {"script", "img"} and a.get("src"): self.links.append(a["src"])
        if tag == "script" and a.get("type") == "application/ld+json": self._schema = ""
        if tag == "time" and a.get("datetime"): self.dates.append(a["datetime"])
    def handle_data(self, data):
        if self._schema is not None: self._schema += data
    def handle_endtag(self, tag):
        if tag == "script" and self._schema is not None:
            self.schemas.append(self._schema)
            self._schema = None

def relative(url):
    if not url.startswith(BASE): return None
    path = urllib.parse.unquote(urllib.parse.urlsplit(url).path[len(urllib.parse.urlsplit(BASE).path):])
    return path + "index.html" if not path or path.endswith("/") else path

def read_page(path):
    if path not in pages:
        parser = Page()
        parser.feed((ROOT / path).read_text(encoding="utf-8"))
        pages[path] = parser
    return pages[path]

def check_target(source, href, source_url):
    absolute = urllib.parse.urljoin(source_url, href)
    path = relative(absolute)
    if path is None: return
    target = ROOT / path
    if not target.is_file():
        errors.append(f"{source}: broken internal target {href}")
        return
    fragment = urllib.parse.unquote(urllib.parse.urlsplit(absolute).fragment)
    if fragment and target.suffix == ".html" and fragment not in read_page(path).ids:
        warnings.append(f"{source}: fragment not found {href}")

def main():
    urls = [x.text.strip() for x in ET.parse(ROOT / "sitemap.xml").getroot().findall("{*}url/{*}loc") if x.text]
    if len(urls) != len(set(urls)): errors.append("Duplicate sitemap URLs")
    inventory = collections.Counter()
    for url in urls:
        path = relative(url)
        if path is None or not (ROOT / path).is_file():
            errors.append(f"Missing sitemap page: {url}")
            continue
        first = path.split("/")[0]
        locale = first if first in LOCALES else "tr"
        subpath = path.split("/", 1)[1] if locale != "tr" else path
        category = subpath.split("/")[0] if "/" in subpath else "root"
        inventory[(locale, category)] += 1
        p = read_page(path)
        if p.lang != locale: errors.append(f"{path}: HTML language {p.lang!r}, expected {locale}")
        if p.title != 1 or p.h1 != 1: warnings.append(f"{path}: title={p.title}, h1={p.h1}")
        if p.canon != [url]: errors.append(f"{path}: canonical {p.canon!r}, expected {url}")
        for schema in p.schemas:
            try: json.loads(schema)
            except ValueError as exc: errors.append(f"{path}: invalid JSON-LD: {exc}")
        if category in {"makaleler", "dava-rehberleri"} and not p.dates:
            warnings.append(f"{path}: no machine-readable editorial date")
        for alt_lang, alt_url in p.alts.items():
            alt_path = relative(alt_url)
            if alt_path is None or not (ROOT / alt_path).is_file():
                errors.append(f"{path}: missing alternate {alt_lang}: {alt_url}")
            elif read_page(alt_path).alts.get(locale) != url:
                warnings.append(f"{path}: non-reciprocal alternate {alt_lang}")
        for href in p.links: check_target(path, href, url)
    print("ARDA WEB read-only audit")
    print(f"Sitemap: {len(urls)} URLs; {len(set(urls))} unique")
    for (lang, category), n in sorted(inventory.items()): print(f"{lang:3} {category:20} {n}")
    for item in sorted(set(warnings)): print("WARNING:", item)
    for item in sorted(set(errors)): print("ERROR:", item)
    print(f"Result: {len(set(errors))} errors; {len(set(warnings))} warnings")
    return int(bool(errors))

if __name__ == "__main__":
    sys.exit(main())
