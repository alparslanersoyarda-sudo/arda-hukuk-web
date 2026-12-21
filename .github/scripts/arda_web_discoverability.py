#!/usr/bin/env python3
"""Verify navigation reachability, indexing directives and optional public HTTP endpoints."""
import collections
import datetime
import pathlib
import re
import sys
import urllib.parse
import urllib.request
import urllib.robotparser
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from arda_web_audit import ROOT, BASE, relative
from arda_web_sitemaps import check_language_sitemaps
from arda_web_rss import check_rss

class Navigation(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.directives = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        if tag == "meta" and a.get("name", "").lower() in {"robots", "googlebot"}:
            self.directives.append(a.get("content", "").lower())

def xml_urls(data):
    return [x.text.strip() for x in ET.fromstring(data).findall("{*}url/{*}loc") if x.text]

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "ARDA-WEB-public-availability-check/1.0"})
    with urllib.request.urlopen(req, timeout=15) as response:
        return response.status, response.headers, response.read()

def main():
    data = (ROOT / "sitemap.xml").read_bytes()
    urls = xml_urls(data)
    paths = {relative(u): u for u in urls}
    graph = {}
    errors = check_language_sitemaps() + check_rss()
    for path, url in paths.items():
        p = Navigation()
        p.feed((ROOT / path).read_text(encoding="utf-8"))
        graph[path] = {relative(urllib.parse.urljoin(url, a)) for a in p.links} & paths.keys()
        if any(re.search(r"\b(?:noindex|none)\b", d) for d in p.directives):
            errors.append(f"Sitemap page blocks indexing: {path}")
    queue = collections.deque([relative(BASE)])
    distance = {relative(BASE): 0}
    while queue:
        p = queue.popleft()
        for target in graph.get(p, set()):
            if target not in distance:
                distance[target] = distance[p] + 1
                queue.append(target)
    missing = sorted(paths.keys() - distance.keys())
    print(f"Navigation: {len(distance)}/{len(paths)} sitemap pages reachable from homepage")
    print("Click depth distribution:", dict(sorted(collections.Counter(distance.values()).items())))
    for p in missing:
        errors.append(f"Unreachable via HTML anchors: {p}")
    for item in ET.fromstring(data).findall("{*}url/{*}lastmod"):
        try:
            if datetime.date.fromisoformat(item.text) > datetime.date.today():
                errors.append(f"Future sitemap lastmod: {item.text}")
        except (ValueError, TypeError):
            errors.append(f"Invalid sitemap lastmod: {item.text}")
    print(f"Indexing directives checked: {len(paths)} pages")
    if "--live" in sys.argv:
        origin = urllib.parse.urlunsplit((*urllib.parse.urlsplit(BASE)[:2], "/robots.txt", "", ""))
        status, headers, body = fetch(origin)
        robot_text = body.decode("utf-8")
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(robot_text.splitlines())
        bots = ("Googlebot", "Googlebot-Image", "Bingbot", "YandexBot",
                "OAI-SearchBot", "Claude-SearchBot", "PerplexityBot")
        for bot in bots:
            allowed = sum(rp.can_fetch(bot, url) for url in urls)
            print(f"Live robots {bot}: {allowed}/{len(urls)} URLs permitted")
            if allowed != len(urls):
                errors.append(f"Live robots.txt disallows sitemap URLs for {bot}")
        declared = set(rp.site_maps() or [])
        for name in ("sitemap.xml", "sitemap-index.xml"):
            if BASE + name not in declared:
                errors.append(f"Live robots.txt lacks {name}")
        print(f"Live robots.txt HTTP {status}")
        def xml_signature(raw):
            return ET.canonicalize(raw.decode("utf-8"), strip_text=True)
        for name in ("sitemap.xml", "sitemap-index.xml", "sitemap-tr.xml",
                     "sitemap-en.xml", "sitemap-bg.xml", "sitemap-ru.xml",
                     "sitemap-el.xml", "rss.xml"):
            status, headers, body = fetch(BASE + name)
            expected = (ROOT / name).read_bytes()
            if xml_signature(body) != xml_signature(expected):
                errors.append(f"Live XML differs from repository: {name}")
            print(f"Live HTTP {status}: {name}; {len(body)} bytes")
        for path in ["", "bilgi-bankasi.html", "makaleler.html", "calisma-alanlari/ceza-hukuku.html", "makaleler/munzam-zarar-yargitay-kararlari.html", "makaleler/tehdit-sucunun-unsurlari-ve-ispati.html", "makaleler/ceza-muhakemesinde-hukuka-aykiri-delil.html", "makaleler/kismi-dava-talep-artirimi-2026.html", "makaleler/ceza-yargilamasinda-dijital-deliller.html", "dava-rehberleri/munzam-zarar-enflasyon-faiz-hesap-rehberi.html", "makaleler/is-kazasi-trafik-kazasi-tazminat-hesabi.html", "makaleler/imar-uygulamasinda-fiili-kullanim.html", "hakkimizda.html", "iletisim.html"]:
            url = BASE + path
            status, headers, body = fetch(url)
            p = Navigation()
            p.feed(body.decode("utf-8"))
            if any(re.search(r"\b(?:noindex|none)\b", d) for d in p.directives+[headers.get("X-Robots-Tag", "").lower()]):
                errors.append(f"Live indexing block: {url}")
            print(f"Live priority HTTP {status}: {path or '/'}")
    for error in errors:
        print("ERROR:", error)
    print(f"Discoverability result: {len(errors)} errors")
    return bool(errors)

if __name__ == "__main__":
    sys.exit(main())
