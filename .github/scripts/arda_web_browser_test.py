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
        browser.close()
    assert not failures, failures
finally:
    server.shutdown()
print("Browser regression: 50 page visits, 5 languages, 2 viewports; passed.")
