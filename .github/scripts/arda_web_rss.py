#!/usr/bin/env python3
"""Generate the RSS archive from published Turkish knowledge-bank cards.

Run python3 .github/scripts/arda_web_rss.py --write after updating the
publication index or sitemap. The default mode checks for stale RSS data.
Publication dates are not inferred from editorial reviews or file dates.
"""
import argparse
import html
import re
import xml.etree.ElementTree as ET
from arda_web_audit import ROOT, BASE

ATOM = "http://www.w3.org/2005/Atom"
DC = "http://purl.org/dc/terms/"
ET.register_namespace("atom", ATOM)
ET.register_namespace("dcterms", DC)

def plain(s):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", s)).split())

def field(pattern, source):
    found = re.search(pattern, source, re.S | re.I)
    if not found:
        raise ValueError("Incomplete publication card")
    return found

def expected_feed():
    sitemap = ET.parse(ROOT / "sitemap-tr.xml")
    dates = {x.findtext("{*}loc"): x.findtext("{*}lastmod") or ""
             for x in sitemap.findall("{*}url")}
    source = (ROOT / "bilgi-bankasi.html").read_text(encoding="utf-8")
    cards = re.findall(r"<article\b[^>]*\bdata-publication(?:\s|=|>)[\s\S]*?</article>", source, re.I)
    rows, seen = [], set()
    for card in cards:
        heading = field(r'<h3>\s*<a href="([^"]+)">([\s\S]*?)</a>\s*</h3>', card)
        path = html.unescape(heading[1])
        url = BASE + path
        if not re.fullmatch(r"(makaleler|dava-rehberleri)/[^/]+\.html", path) or url not in dates or url in seen:
            raise ValueError(f"Invalid or duplicate RSS URL: {url}")
        seen.add(url)
        kind = field(r'data-kind="([^"]+)"', card)[1]
        if kind not in {"makale", "rehber"}:
            raise ValueError(f"Unknown publication type: {kind}")
        title = plain(heading[2])
        description = plain(field(r'<p class="publication-summary">([\s\S]*?)</p>', card)[1])
        topic = plain(field(r'<p class="publication-topic">([\s\S]*?)</p>', card)[1])
        if not all((title, description, topic)):
            raise ValueError(f"Empty RSS metadata: {url}")
        rows.append((url, title, description, topic, kind, dates[url]))
    if not rows:
        raise ValueError("No RSS publications")
    rows.sort(key=lambda row: row[0])
    rows.sort(key=lambda row: row[5], reverse=True)
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    for key, val in (("title", "Arda Avukatlık Bürosu – Bilgi Bankası"),
                     ("link", BASE + "bilgi-bankasi.html"),
                     ("description", "Türkçe hukuki makaleler ve dava rehberleri."),
                     ("language", "tr")):
        ET.SubElement(channel, key).text = val
    ET.SubElement(channel, f"{{{ATOM}}}link", href=BASE+"rss.xml", rel="self", type="application/rss+xml")
    ET.SubElement(channel, f"{{{ATOM}}}link", href="https://pubsubhubbub.appspot.com/", rel="hub")
    for url, title, description, topic, kind, modified in rows:
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = title
        ET.SubElement(item, "link").text = url
        ET.SubElement(item, "guid", isPermaLink="true").text = url
        ET.SubElement(item, "description").text = description
        ET.SubElement(item, "category").text = topic
        ET.SubElement(item, "category").text = "Makale" if kind == "makale" else "Dava rehberi"
        if modified:
            ET.SubElement(item, f"{{{DC}}}modified").text = modified
    return rss, len(rows)

def signature(root):
    return ET.canonicalize(ET.tostring(root, encoding="unicode"), strip_text=True)

def check_rss(write=False):
    try:
        expected, count = expected_feed()
        path = ROOT / "rss.xml"
        if write:
            ET.indent(expected, space="  ")
            path.write_bytes(ET.tostring(expected, encoding="utf-8", xml_declaration=True))
        actual = ET.parse(path).getroot()
        if signature(actual) != signature(expected):
            return ["rss.xml differs from the current archive; run arda_web_rss.py --write"]
        print(f"RSS: {count} unique published entries verified")
        return []
    except (OSError, ET.ParseError, ValueError) as exc:
        return [f"RSS validation: {exc}"]

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    errors = check_rss(args.write)
    for error in errors:
        print("ERROR:", error)
    raise SystemExit(bool(errors))
