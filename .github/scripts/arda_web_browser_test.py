"""Exercise the real static site with Chromium, without external network dependencies."""
import functools
import http.server
import pathlib
import threading
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT.parent)))
threading.Thread(target=server.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{server.server_port}/{ROOT.name}/"
failures = []
try:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width, height in [(1440, 900), (390, 844)]:
            page = browser.new_page(viewport={"width": width, "height": height})
            page.on("pageerror", lambda error: failures.append(str(error)))
            for lang in ["", "en/", "ru/", "bg/", "el/"]:
                for path in ["", "makaleler.html", "dava-rehberleri.html", "calisma-alanlari/ceza-hukuku.html", "bilgi-bankasi.html"]:
                    url = base + lang + path
                    response = page.goto(url, wait_until="domcontentloaded")
                    assert response and response.ok, url
                    assert page.locator("h1").count() == 1, url
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), "Horizontal overflow: " + url
                    assert page.locator("main").count() == 1, url
                    if not path:
                        # The mobile home contact link retains the visible name and existing tel target.
                        labels = {"": "Büroyu ara", "en/": "Call the office", "ru/": "Позвонить в бюро", "bg/": "Обадете се", "el/": "Καλέστε"}
                        bar = page.locator(".mobile-contact-bar")
                        icon = bar.locator(".mobile-phone-icon")
                        assert icon.count() == 1 and icon.get_attribute("aria-hidden") == "true", url
                        assert bar.locator("a").get_attribute("href") == "tel:+905333899193", url
                        if width == 390:
                            assert icon.is_visible() and bar.get_by_role("link", name=labels[lang], exact=True).count() == 1, url
                            ib, lb = icon.bounding_box(), bar.locator("a").bounding_box()
                            assert ib and lb and ib["width"] > 0 and lb["height"] >= 44, url
                            assert lb["x"] <= ib["x"] and ib["x"] + ib["width"] <= lb["x"] + lb["width"], url
                        else:
                            assert not bar.is_visible() and not icon.is_visible(), url
                    if path:
                        for section in page.locator("[data-publications]").all():
                            form = section.locator("[data-publication-filters]")
                            assert form.is_visible(), "Filter not initialized: " + url
                            cards = section.locator("[data-publication]")
                            n = cards.count()
                            assert n and section.locator("[data-publication]:visible").count() == n, url
                            query = form.locator("[name=query]")
                            query.fill("zzzzzzzz_no_match_9482")
                            assert section.locator("[data-publication]:visible").count() == 0, url
                            assert section.locator("[data-publication-empty]").is_visible(), url
                            form.locator("button[type=reset]").click()
                            page.wait_for_function("(n) => [...document.querySelectorAll('[data-publication]')].filter(el => !el.hidden).length >= n", arg=n)
                            assert section.locator("[data-publication]:visible").count() == n, url
                    if lang == "" and path == "bilgi-bankasi.html":
                        assert page.locator("#kavramlar details").count() == 28, url
                        page.locator("#kavramlar details summary").first.click()
                        assert page.locator("#kavramlar details[open] a").first.is_visible(), url
                    if width == 390 and lang == "":
                        page.wait_for_load_state("load")
                        metrics = page.evaluate("""() => {
                            const n = performance.getEntriesByType('navigation')[0];
                            const r = performance.getEntriesByType('resource');
                            return {dom_ms: Math.round(n.domContentLoadedEventEnd),
                                    load_ms: Math.round(n.loadEventEnd),
                                    resource_count: r.length,
                                    transfer_bytes: r.reduce((a,x)=>a+x.transferSize,0)};
                        }""")
                        print(f"MOBILE LOCAL LAB {path or '/'}: {metrics}")
                    if width == 390:
                        toggle = page.locator(".menu-toggle")
                        if toggle.is_visible():
                            toggle.click()
                            assert toggle.get_attribute("aria-expanded") == "true", url
                            page.keyboard.press("Escape")
                            assert toggle.get_attribute("aria-expanded") == "false", url
                print(f"PASS {lang or 'tr'} {width}px")
            page.close()
        # Regression for the five 21 December 2026 legal findings (four published pages).
        legal_updates = {
            "makaleler/ceza-yargilamasinda-dijital-deliller.html": ("2026-2027-gecis-donemi", "arama-yonetmeligi-2026"),
            "dava-rehberleri/munzam-zarar-enflasyon-faiz-hesap-rehberi.html": ("tcmb-aralik-2026", "faiz-kosullu-oran"),
            "makaleler/is-kazasi-trafik-kazasi-tazminat-hesabi.html": ("trafik-sigortasi-2027", "servise-birakilan-arac"),
            "makaleler/imar-uygulamasinda-fiili-kullanim.html": ("karar-ve-yururluk", "muvafakat-ve-fiili-kullanim"),
        }
        for locale in ("en", "ru", "bg", "el"):
            for path, sections in list(legal_updates.items()):
                if path.startswith(("dava-rehberleri/munzam-", "makaleler/is-kazasi-")):
                    legal_updates[locale + "/" + path] = sections
        for width, height in [(1440, 900), (390, 844)]:
            for javascript_enabled in (True, False):
                context = browser.new_context(viewport={"width": width, "height": height},
                                              java_script_enabled=javascript_enabled)
                page = context.new_page()
                page.on("pageerror", lambda error: failures.append(str(error)))
                for path, sections in legal_updates.items():
                    url = base + path
                    response = page.goto(url, wait_until="domcontentloaded")
                    assert response and response.ok, url
                    assert page.locator("h1").count() == 1 and page.locator("main").count() == 1, url
                    expected_lang = path.split("/")[0] if path.split("/")[0] in ("en", "ru", "bg", "el") else "tr"
                    assert page.locator("html").get_attribute("lang") == expected_lang, url
                    if "munzam-zarar-enflasyon-faiz" in path or "is-kazasi-trafik-kazasi-tazminat-hesabi" in path:
                        assert page.locator('link[rel="alternate"][hreflang]').count() == 6, url
                        assert page.locator('main a[href*="resmigazete.gov.tr"]').count() > 0, url
                    assert page.locator("meta[name=robots]").get_attribute("content") == "index, follow", url
                    assert all(page.locator(f'[id="{section}"]').is_visible() for section in sections), url
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), "Horizontal overflow: " + url
                    assert page.locator("main article").get_by_text("Özel inceleme taslağı", exact=False).count() == 0, url
                    if javascript_enabled:
                        page.keyboard.press("Tab")
                        assert page.evaluate("document.activeElement !== document.body"), "Keyboard focus: " + url
                context.close()
                print(f"PASS 21 December article releases {width}px JS={javascript_enabled}")
        browser.close()
    assert not failures, failures
finally:
    server.shutdown()
print("Browser regression: 50 archive/nav visits + 48 targeted article visits, 5 languages, 2 viewports, article JS on/off; passed.")
