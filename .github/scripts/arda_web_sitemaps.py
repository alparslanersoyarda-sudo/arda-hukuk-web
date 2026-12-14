#!/usr/bin/env python3
"""Maintain language sitemaps from the canonical sitemap.xml.
Run python3 .github/scripts/arda_web_sitemaps.py --write after editing sitemap.xml.
Without --write, verify exact URL membership and all per-URL XML metadata.
"""
import argparse
import copy
import urllib.parse
import xml.etree.ElementTree as ET
from arda_web_audit import ROOT, BASE

NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
ET.register_namespace("", NS)
LANGS = ("tr", "en", "bg", "ru", "el")

def tag(name):
    return f"{{{NS}}}{name}"

def signature(element):
    return ET.canonicalize(ET.tostring(element, encoding="unicode"), strip_text=True)

def expected_maps():
    source = ET.parse(ROOT / "sitemap.xml").getroot()
    if source.tag != tag("urlset"):
        raise ValueError("Canonical sitemap must remain a urlset")
    groups = {lang: ET.Element(tag("urlset")) for lang in LANGS}
    seen = set()
    for entry in source:
        url = entry.findtext(tag("loc"))
        if entry.tag != tag("url") or not url or not url.startswith(BASE):
            raise ValueError(f"Invalid sitemap entry: {url}")
        if url in seen:
            raise ValueError(f"Duplicate sitemap URL: {url}")
        seen.add(url)
        first = urllib.parse.urlsplit(url).path[len(urllib.parse.urlsplit(BASE).path):].split("/")[0]
        lang = first if first in LANGS[1:] else "tr"
        groups[lang].append(copy.deepcopy(entry))
    if not seen:
        raise ValueError("Empty canonical sitemap")
    maps = {f"sitemap-{lang}.xml": groups[lang] for lang in LANGS}
    index = ET.Element(tag("sitemapindex"))
    for name in maps:
        ET.SubElement(ET.SubElement(index, tag("sitemap")), tag("loc")).text = BASE + name
    maps["sitemap-index.xml"] = index
    return maps, len(seen)

def check_language_sitemaps(write=False):
    errors = []
    try:
        maps, total = expected_maps()
        for name, expected in maps.items():
            path = ROOT / name
            if write:
                ET.indent(expected, space="  ")
                ET.ElementTree(expected).write(path, encoding="utf-8", xml_declaration=True)
            try:
                actual = ET.parse(path).getroot()
                if signature(actual) != signature(expected):
                    errors.append(f"{name}: differs from canonical sitemap; run generator --write")
                else:
                    print(f"{name}: {len(actual)} entries verified")
            except (OSError, ET.ParseError) as exc:
                errors.append(f"{name}: {exc}")
        print(f"Language sitemap coverage: {total} canonical URLs")
    except (OSError, ET.ParseError, ValueError) as exc:
        errors.append(f"Language sitemap validation: {exc}")
    return errors

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Regenerate all language sitemaps")
    args = parser.parse_args()
    errors = check_language_sitemaps(args.write)
    for error in errors:
        print("ERROR:", error)
    raise SystemExit(bool(errors))
