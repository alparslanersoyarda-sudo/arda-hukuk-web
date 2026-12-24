#!/usr/bin/env python3
"""Read-only static site audit. Run from repository root: python3 .github/scripts/arda_web_audit.py."""
import collections
import datetime
import json
import pathlib
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parents[2]
BASE = "https://alparslanersoyarda-sudo.github.io/arda-hukuk-web/"
LOCALES = {"en", "ru", "bg", "el"}
HOME_INDEX_ALIASES = {BASE + prefix + "index.html" for prefix in ("", "en/", "ru/", "bg/", "el/")}
errors, warnings = [], []
pages = {}

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids, self.links, self.alts, self.canon, self.schemas = set(), [], {}, [], []
        self.lang, self.title, self.h1, self.dates = "", 0, 0, []
        self.card_depth, self.card_links = 0, []
        self.navigation_links = []
        self.review_paragraph = False
        self.publication_cards = 0
        self.publication_counts = []
        self._publication_count = None
        self._schema = None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html": self.lang = a.get("lang", "")
        if tag == "title": self.title += 1
        if tag == "h1": self.h1 += 1
        if a.get("id"): self.ids.add(a["id"])
        if tag == "article" and "data-publication" in a: self.publication_cards += 1
        if tag == "p" and "data-publication-count" in a: self._publication_count = ""
        if tag == "article" and (self.card_depth or "data-publication" in a): self.card_depth += 1
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
            self.navigation_links.append(a["href"])
            if self.card_depth: self.card_links.append(a["href"])
        if tag == "link" and a.get("href"):
            rel = a.get("rel", "").split()
            if "canonical" in rel: self.canon.append(a["href"])
            if "alternate" in rel and a.get("hreflang"):
                self.alts[a["hreflang"]] = a["href"]
            if "stylesheet" in rel: self.links.append(a["href"])
        if tag in {"script", "img"} and a.get("src"): self.links.append(a["src"])
        if tag == "script" and a.get("type") == "application/ld+json": self._schema = ""
        if tag == "p": self.review_paragraph = "review-date" in a.get("class", "").split()
        if tag == "time" and a.get("datetime") and self.review_paragraph: self.dates.append(a["datetime"])
    def handle_data(self, data):
        if self._schema is not None: self._schema += data
        if self._publication_count is not None: self._publication_count += data
    def handle_endtag(self, tag):
        if tag == "p":
            self.review_paragraph = False
            if self._publication_count is not None:
                self.publication_counts.append(self._publication_count.strip())
                self._publication_count = None
        if tag == "article" and self.card_depth: self.card_depth -= 1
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

def check_home_navigation(source, hrefs, source_url):
    for href in hrefs:
        absolute = urllib.parse.urlsplit(urllib.parse.urljoin(source_url, href))
        if absolute._replace(query="", fragment="").geturl() in HOME_INDEX_ALIASES:
            errors.append(f"{source}: home navigation targets an index.html alias, use canonical directory URL: {href}")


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
        check_home_navigation(path, p.navigation_links, url)
    # Error pages are deliberately outside the sitemap but their home links still use canonical URLs.
    error_pages = 0
    for prefix in ("", "en/", "ru/", "bg/", "el/"):
        path = prefix + "404.html"
        if (ROOT / path).is_file():
            check_home_navigation(path, read_page(path).navigation_links, BASE + path)
            error_pages += 1
    print(f"Canonical home navigation checked: {len(urls)} sitemap URLs + {error_pages} error pages")
    # All article index entries must correspond to real sitemap article URLs and vice versa.
    sitemap_set = set(urls)
    for locale in ["tr", "en", "ru", "bg", "el"]:
        prefix = "" if locale == "tr" else locale + "/"
        index_path = prefix + "makaleler.html"
        index_url = BASE + index_path
        if not (ROOT / index_path).is_file():
            errors.append(f"Missing article index: {index_path}")
            continue
        listed = [urllib.parse.urljoin(index_url, link) for link in read_page(index_path).card_links]
        listed = [link for link in listed if link.startswith(BASE + prefix + "makaleler/")]
        expected = {link for link in sitemap_set if link.startswith(BASE + prefix + "makaleler/")}
        if len(listed) != len(set(listed)): errors.append(f"{index_path}: duplicate article cards")
        for link in sorted(set(listed) - expected): errors.append(f"{index_path}: not in sitemap {link}")
        for link in sorted(expected - set(listed)): errors.append(f"{index_path}: missing card {link}")
        print(f"Article index {locale}: {len(listed)} cards / {len(expected)} sitemap URLs")
    # Keep the combined library in sync with both existing publication archives.
    for locale in ["tr", "en", "ru", "bg", "el"]:
        prefix = "" if locale == "tr" else locale + "/"
        library = prefix + "bilgi-bankasi.html"
        expected = set()
        for index in ["makaleler.html", "dava-rehberleri.html"]:
            index_path = prefix + index
            expected.update(urllib.parse.urljoin(BASE + index_path, href)
                            for href in read_page(index_path).card_links)
        library_page = read_page(library)
        listed = [urllib.parse.urljoin(BASE + library, href)
                  for href in library_page.card_links]
        # The static label must match cards, including without JavaScript.
        for label in library_page.publication_counts:
            match = re.match(r"\s*(\d+)\b", label)
            if not match or int(match.group(1)) != library_page.publication_cards:
                errors.append(f"{library}: publication count {label!r} does not match {library_page.publication_cards} cards")
        if len(library_page.publication_counts) != 1:
            errors.append(f"{library}: expected exactly one static publication count")
        if len(listed) != len(set(listed)):
            errors.append(f"{library}: duplicate publication cards")
        for link in sorted(expected - set(listed)):
            errors.append(f"{library}: missing publication {link}")
        for link in sorted(set(listed) - expected):
            errors.append(f"{library}: unexpected publication {link}")
        print(f"Library {locale}: {len(listed)} cards / {len(expected)} archive links")
    # Translation screening: numeric statute references and public source URLs.
    # A discrepancy is an editorial review flag, not proof of a translation error.
    def references(path):
        source = (ROOT / path).read_text(encoding="utf-8")
        main = re.search(r"<main\b[\s\S]*?</main>", source, re.I)
        if not main:
            return set(), set()
        plain = re.sub(r"<[^>]+>", " ", main.group())
        laws = set(re.findall(r"\b(?:1136|1475|2004|2577|2918|2942|3095|3561|4721|4722|4857|5237|5271|5275|5395|5510|6098|6100|6102|6325|6331|6698|7036|7550|7588|7589|7593)\b", plain))
        official = set(re.findall(r'https://(?:www\.)?(?:mevzuat\.adalet\.gov\.tr|mevzuat\.gov\.tr|kararlarbilgibankasi\.anayasa\.gov\.tr|normkararlarbilgibankasi\.anayasa\.gov\.tr|cdn\.tbmm\.gov\.tr|resmigazete\.gov\.tr)/[^"<>\s]+', main.group()))
        return laws, official
    translation_pairs = 0
    for path in sorted(pages):
        if not path.startswith(("makaleler/", "dava-rehberleri/")):
            continue
        original_laws, original_sources = references(path)
        for locale in sorted(LOCALES):
            translated = locale + "/" + path
            if translated not in pages:
                continue
            translation_pairs += 1
            laws, sources = references(translated)
            if original_laws != laws:
                warnings.append(f"Translation law references {translated}: absent={sorted(original_laws-laws)} extra={sorted(laws-original_laws)}")
            if original_sources and not sources:
                warnings.append(f"Translation official source links absent: {translated}")
    print(f"Translation screening: {translation_pairs} source/translation pairs; manual semantic review still required")
    # Editorial dates are recorded without claiming legal review was performed.
    now = datetime.date.today()
    for path, page in pages.items():
        if not any(part in {"makaleler", "dava-rehberleri"} for part in path.split("/")[:-1]): continue
        dates = []
        for value in page.dates:
            try: dates.append(datetime.date.fromisoformat(value))
            except ValueError: continue
        if dates and max(dates) > now: warnings.append(f"{path}: editorial date in the future")
        if dates and (now - max(dates)).days > 180:
            warnings.append(f"{path}: editorial date older than 180 days; review needed")
    print("ARDA WEB read-only audit")
    print(f"Sitemap: {len(urls)} URLs; {len(set(urls))} unique")
    for (lang, category), n in sorted(inventory.items()): print(f"{lang:3} {category:20} {n}")
    for item in sorted(set(warnings)): print("WARNING:", item)
    for item in sorted(set(errors)): print("ERROR:", item)
    print(f"Result: {len(set(errors))} errors; {len(set(warnings))} warnings")
    return int(bool(errors))

if __name__ == "__main__":
    sys.exit(main())
