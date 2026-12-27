"""Exercise the real static site with Chromium, without external network dependencies."""
import functools
import http.server
import pathlib
import threading
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
class PagesHandler(http.server.SimpleHTTPRequestHandler):
    """Mimic GitHub Pages' root custom error document for missing paths."""
    def send_error(self, code, message=None, explain=None):
        if code == 404 and self.path.split("?")[0].endswith(".html"):
            data = (ROOT / "404.html").read_bytes()
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        super().send_error(code, message, explain)

server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(PagesHandler, directory=str(ROOT.parent)))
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
        # One unavailable catalogue must not hide the other search results.
        for width, height in ((1440, 900), (390, 844)):
            context = browser.new_context(
                viewport={"width": width, "height": height},
                is_mobile=width < 600,
                has_touch=width < 600,
            )
            page = context.new_page()
            page.on("pageerror", lambda error: failures.append(str(error)))
            article_requests = []

            def article_catalogue(route):
                article_requests.append(route.request.url)
                if len(article_requests) <= 2:
                    route.fulfill(status=503, body="Catalogue temporarily unavailable")
                else:
                    route.continue_()

            page.route(base + "makaleler.html", article_catalogue)
            assert page.goto(base, wait_until="domcontentloaded").ok
            form = page.locator("[data-home-search]")
            query = form.locator("[name=query]")
            status = page.locator(".home-search-status")
            partial_label = form.get_attribute("data-partial-label")
            first_result = page.locator(".home-search-results a").first

            query.fill("kiracı")
            first_result.wait_for(state="visible")
            assert first_result.get_attribute("href").endswith("/kira-davalari-ilk-basvuru-rehberi.html")
            assert partial_label in status.inner_text()

            query.fill("875/6")
            first_result.wait_for(state="visible")
            assert first_result.get_attribute("href").endswith(
                "/tekirdag-kamulastirma-ilanlari.html#cumhuriyet-karayollari"
            )
            assert partial_label in status.inner_text()
            assert len(article_requests) == 2

            query.fill("şufa davası")
            first_result.wait_for(state="visible")
            assert first_result.get_attribute("href").endswith("/onalim-sufa-davasi.html")
            assert partial_label not in status.inner_text()
            assert len(article_requests) == 3
            context.close()
            print(f"PASS homepage search with an unavailable catalogue and recovery {width}px")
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
        # A same-page jump should preserve an already filtered archive.
        archive = base + "dava-rehberleri/tekirdag-kamulastirma-ilanlari.html"
        for width, height in ((390, 844), (1440, 900)):
            context = browser.new_context(
                viewport={"width": width, "height": height},
                is_mobile=width < 600,
                has_touch=width < 600,
            )
            page = context.new_page()
            page.on("pageerror", lambda error: failures.append(str(error)))
            assert page.goto(archive, wait_until="domcontentloaded").ok
            form = page.locator(".archive-tools form")
            query = form.locator("[name=query]")
            cases = {
                "2026/381": ["ertugrul-belediye-2026-381"],
                "2026 / 381 E.": ["ertugrul-belediye-2026-381"],
                "2025/396": ["teias-2025-396"],
                "2025/731 Esas": ["tatarli-102-94-2025-731"],
                "11349": ["teias-11349-nusratli"],
                "875/6": ["cumhuriyet-karayollari"],
                "875/60": [],
                "875/6 E.": [],
                "TH 7": ["cerkezkoy-fevzipasa-th7"],
            }
            for search, expected in cases.items():
                query.fill(search)
                assert page.locator(".archive-results article:visible").evaluate_all(
                    "cards => cards.map(card => card.id)"
                ) == expected, search
            query.fill("")
            district = form.locator("[name=topic]")
            parcel = form.locator("[name=parcel]")
            visible = page.locator(".archive-results article:visible")
            district.select_option("ergene")
            parcel.fill("875/6")
            assert visible.count() == 1
            assert visible.first.get_attribute("id") == "cumhuriyet-karayollari"
            page.locator(".archive-jump").click()
            page.wait_for_function("location.hash === '#kayitlar-baslik'")
            assert district.input_value() == "ergene"
            assert parcel.input_value() == "875/6"
            assert visible.count() == 1
            assert visible.first.get_attribute("id") == "cumhuriyet-karayollari"
            page.go_back()
            page.wait_for_function("location.hash === '#ilce-ergene'")
            assert parcel.input_value() == "875/6"
            assert visible.count() == 1
            form.locator("button[type=reset]").click()
            page.wait_for_function("location.hash === '#ilce-sonuclari' && !document.querySelector('#ilan-parsel').value")
            assert district.input_value() == ""
            # The reset event schedules filter updates on the next event-loop turn.
            page.wait_for_function("[...document.querySelectorAll('.archive-results article')].filter(card => !card.hidden).length > 1")
            assert visible.count() > 1
            assert page.goto(archive + "?paylasim=ilce#ilce-cerkezkoy", wait_until="domcontentloaded").ok
            assert district.input_value() == "cerkezkoy"
            assert page.goto(archive + "?paylasim=ilan#cumhuriyet-karayollari", wait_until="domcontentloaded").ok
            assert page.locator("#cumhuriyet-karayollari").is_visible()
            context.close()
            print(f"PASS archive jump preserves filters and shared links {width}px")
        # The same company has two separate files, even under its full legal name.
        for width, height in ((390, 844), (1440, 900)):
            context = browser.new_context(
                viewport={"width": width, "height": height},
                is_mobile=width < 600,
                has_touch=width < 600,
            )
            page = context.new_page()
            page.on("pageerror", lambda error: failures.append(str(error)))
            concordat = base + "dava-rehberleri/tekirdag-konkordato-ilanlari.html"
            assert page.goto(concordat, wait_until="domcontentloaded").ok
            company = page.locator("#sirket-adi")
            case = page.locator("#esas-no")
            cards = page.locator("article[data-publication]:visible")
            for name in ("Beşel Basım", "Beşel Basım Sanayi ve Ticaret A.Ş.", "Beşel Basım Sanayi ve Ticaret Anonim Şirketi"):
                company.fill(name)
                assert cards.evaluate_all("cards => cards.map(card => card.dataset.caseNumbers)") == [
                    "2026/751", "2025/159"
                ], name
            for number, expected in (("2026/751", ["2026/751"]), ("2025 / 159 E.", ["2025/159"]), ("2025/1599", [])):
                case.fill(number)
                assert cards.evaluate_all("cards => cards.map(card => card.dataset.caseNumbers)") == expected, number
            company.fill("")
            case.fill("2025/159")
            assert cards.count() == 1 and "2025/159" in cards.first.inner_text()
            year = page.locator("#ilan-yili")
            kind = page.locator("#ilan-turu")
            combinations = (
                ("Beşel Basım", "", "2026", "", ["2026/751", "2025/159"]),
                ("Beşel Basım", "2026/751", "2026", "ret", ["2026/751"]),
                ("Beşel Basım", "2025 / 159 E.", "2026", "toplanti", ["2025/159"]),
                ("Beşel Basım", "2025/159 Esas.", "2026", "toplanti", ["2025/159"]),
                ("Beşel Basım", "2025/159", "2025", "toplanti", []),
                ("Beşel Basım", "2026/751", "2026", "toplanti", []),
                ("Beşel Basım", "2025/159", "2026", "ret", []),
                ("Kare Metal Form Sanayi ve Ticaret Anonim Şirketi", "2026/1043", "2026", "iflas", ["2026/1043"]),
                ("Kare Metal Form Sanayi ve Ticaret AŞ", "2026/1043", "2026", "ret", ["2026/1043"]),
                ("Kare Metal Form Sanayi ve Ticaret A. Ş.", "2026/2 İflas.", "2026", "iflas", ["2026/2"]),
                ("Yararlı Zahire Süt Ürünleri ve İnşaat Ticaret ve Sanayi Limited Şirketi",
                 "2025/38", "2026", "iflas", ["2025/38"]),
                ("Yararlı Zahire Süt Ürünleri ve İnşaat Ticaret ve Sanayi Limited Şirketi",
                 "2025/38", "2025", "iflas", ["2025/38"]),
                ("Nihoruz Gıda Sanayi ve Ticaret Anonim Şirketi", "2026/1204", "2026", "muhlet", ["2026/1204"]),
            )
            for name, number, selected_year, notice, expected in combinations:
                company.fill(name)
                case.fill(number)
                year.select_option(selected_year)
                kind.select_option(notice)
                assert cards.evaluate_all("cards => cards.map(card => card.dataset.caseNumbers)") == expected, (
                    name, number, selected_year, notice
                )
                assert page.locator("[data-publication-empty]").is_visible() == (not expected)
                assert page.locator("[data-publication-count]").inner_text().startswith(f"{len(expected)} ")
            company.fill("")
            case.fill("")
            year.select_option("2026")
            kind.select_option("alacak")
            assert cards.count() == 4
            page.locator(".concordat-filters button[type=reset]").click()
            page.wait_for_function("document.querySelector('[data-publication-count]').textContent.startsWith('45 ')")
            assert not any(field.input_value() for field in (company, case, year, kind))
            assert cards.count() == 45
            timeline_links = page.locator('article a[href="#kare-metal-zaman-cizelgesi"]')
            assert timeline_links.count() == 3
            for link in timeline_links.all():
                link.click()
                page.wait_for_function("location.hash === '#kare-metal-zaman-cizelgesi'")
                assert page.locator("#kare-metal-zaman-cizelgesi li h3").count() == 4
            context.close()
            print(f"PASS Beşel Basım files, company forms and combined concordat filters {width}px")
        # Inner-page mobile regression: actual narrow touch viewport, all languages.
        ctx = browser.new_context(viewport={"width": 320, "height": 640}, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        page.on("pageerror", lambda error: failures.append(str(error)))
        for locale in ("", "en/", "ru/", "bg/", "el/"):
            for path in ("makaleler.html", "dava-rehberleri.html", "calisma-alanlari.html", "bilgi-bankasi.html", "iletisim.html"):
                url = base + locale + path
                assert page.goto(url, wait_until="load").ok, url
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), url
                assert page.locator(".topbar a[href^='tel:']").is_visible(), url
                assert page.locator("header").bounding_box()["height"] <= 115, url
                assert page.locator(".brand").evaluate("""e => {
                    const box = e.closest('header').getBoundingClientRect();
                    const r = e.getBoundingClientRect();
                    return r.top >= box.top - 1 && r.bottom <= box.bottom + 1;
                }"""), url
                assert page.locator(".language-switcher summary").bounding_box()["height"] >= 44, url
                assert page.locator(".menu-toggle").bounding_box()["height"] >= 44, url
                # Check measured foreground/background contrast, not just color tokens.
                assert page.evaluate(r"""() => {
                    const lum = s => {
                      const rgb = s.match(/[\d.]+/g).slice(0,3).map(Number).map(v=>v/255)
                        .map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);
                      return .2126*rgb[0]+.7152*rgb[1]+.0722*rgb[2];
                    };
                    const light = document.querySelector('.archive-hero');
                    const bg = lum(getComputedStyle(light).backgroundColor);
                    return [...light.querySelectorAll('.property-breadcrumb, .property-breadcrumb a, .contact-overview dt, .contact-overview dd, .contact-overview a')]
                      .every(e=>{const f=lum(getComputedStyle(e).color);return (Math.max(f,bg)+.05)/(Math.min(f,bg)+.05)>=4.5;});
                }"""), url
                if path == "iletisim.html":
                    assert page.locator("main .contact-overview a[href^='tel:']").bounding_box()["height"] >= 44, url
                else:
                    query = page.locator("main form input[name=query]").first
                    r = query.bounding_box()
                    bar = page.locator(".mobile-contact-bar")
                    limit = bar.bounding_box()["y"] if bar.is_visible() else 640
                    assert r and r["y"] + r["height"] <= limit + 2, (url, r, limit)
                    query.fill("zzzzzzzz_no_match_9482")
                    section = page.locator("[data-publications]").first
                    assert section.locator("[data-publication-empty]").is_visible(), url
                    section.locator("button[type=reset]").click()
                    section.locator("[data-publication]:visible").first.wait_for(state="visible")
                    assert section.locator("[data-publication]:visible").count() > 0, url
                    if bar.is_visible():
                        assert bar.locator("a[href^='tel:']").evaluate("e=>getComputedStyle(e,'::before').backgroundImage.includes('data:image/svg+xml')"), url
        archive = base + "dava-rehberleri/tekirdag-kamulastirma-ilanlari.html"
        assert page.goto(archive, wait_until="load").ok
        assert page.locator(".archive-mobile-supplement").count() == 1
        assert not page.locator(".archive-mobile-supplement").evaluate("e=>e.open")
        jump = page.locator(".archive-jump")
        assert jump.bounding_box()["y"] < 640
        jump.click()
        assert page.locator("#ilan-ara").bounding_box()["y"] < 640
        page.locator("#ilan-parsel").fill("875/6")
        assert page.locator(".archive-results [data-publication]:visible").count() > 0
        page.locator(".archive-tools button[type=reset]").click()
        page.locator(".archive-mobile-supplement > summary").click()
        assert page.locator("[data-district-map]").is_visible()
        assert page.locator("[data-archive-recent]").is_visible()
        for wrap in page.locator(".parcel-scroll, .parcel-scroll-existing").all():
            wrap.locator("xpath=ancestor::details[1]").evaluate("e=>e.open=true")
            assert wrap.evaluate("""e => {
                const t=e.querySelector('table');
                return getComputedStyle(e).overflowX==='auto' &&
                    [...t.querySelectorAll('th,td')].every(c=>getComputedStyle(c).whiteSpace==='nowrap');
            }""")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2")
        page.goto(archive + "#ilce-haritasi", wait_until="load")
        assert page.locator(".archive-mobile-supplement").evaluate("e=>e.open")
        # Responsive rotation/desktop restores original map order.
        page.set_viewport_size({"width":1440,"height":900})
        page.wait_for_function("!document.querySelector('.archive-mobile-supplement')")
        assert page.locator(".archive-layout").evaluate("e=>e.previousElementSibling.matches('[data-archive-recent]')")
        ctx.close()
        # With scripting disabled, original links, article data, and native tables remain usable.
        ctx = browser.new_context(viewport={"width":320,"height":640}, java_script_enabled=False)
        page = ctx.new_page()
        for locale in ("", "en/", "ru/", "bg/", "el/"):
            url = base + locale + "iletisim.html"
            assert page.goto(url, wait_until="load").ok
            assert page.locator("#ana-menu").is_visible()
            assert page.locator(".language-switcher a").count() == 5
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2")
        assert page.goto(archive, wait_until="load").ok
        assert page.locator("table.parcel-cases").count() == 8
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2")
        ctx.close()
        print("PASS inner pages: 25 touch-screen visits, archive search/table/map, desktop resize, 6 no-script visits")
        # Verify requested nested URLs receive the root 404, not just direct 404.html visits.
        # The published project path is fixed; the root checkout is named arda-hukuk-web in CI.
        for width, height in ((320, 640), (390, 844), (430, 932), (1440, 900)):
            page = browser.new_page(viewport={"width": width, "height": height})
            page.on("pageerror", lambda error: failures.append(str(error)))
            for locale in ("", "en/", "ru/", "bg/", "el/"):
                for path, status in (("404.html", 200), ("makaleler/__arda_404_regression__.html", 404)):
                    url = base + locale + path
                    response = page.goto(url, wait_until="load")
                    assert response and response.status == status, url
                    assert page.url == url, url
                    assert page.locator(".error-panel").is_visible()
                    assert page.locator("html").get_attribute("lang") == (locale[:-1] or "tr"), url
                    assert page.locator('meta[name="robots"]').get_attribute("content") == "noindex, follow"
                    assert page.locator("#error-home").evaluate("e=>e.href") == base + locale, url
                    assert page.locator("#error-library").evaluate("e=>e.href") == base + locale + "bilgi-bankasi.html", url
                    assert page.locator(".error-languages a").count() == 5
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), url
                    assert all(a.bounding_box()["height"] >= 44 for a in page.locator(".error-panel a").all()), url
            assert page.goto(base + "dava-rehberleri/kamulastirma-bilirkisi-raporu-incelemesi.html", wait_until="load").ok
            table = page.locator(".report-checks")
            assert table.get_by_role("row").count() == 4
            assert table.get_by_role("rowheader").count() == 3
            assert table.get_by_role("cell").count() == 6
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2")
            if width <= 600:
                assert table.locator("tbody tr").first.evaluate("e=>getComputedStyle(e).display") == "grid"
                assert table.locator("tbody td").first.evaluate("e=>getComputedStyle(e,'::before').content") == '"Karşılaştırılacak belge"'
                assert table.locator("tbody td").first.bounding_box()["width"] >= width - 80
            else:
                assert table.evaluate("e=>getComputedStyle(e).display") == "table"
                assert table.locator("thead").evaluate("e=>getComputedStyle(e).position") == "static"
                assert table.locator("tbody td").first.evaluate("e=>getComputedStyle(e,'::before').content") == "none"
            page.close()
        ctx = browser.new_context(viewport={"width":320,"height":640}, java_script_enabled=False)
        page = ctx.new_page()
        assert page.goto(base + "en/makaleler/__arda_404_regression__.html", wait_until="load").status == 404
        assert page.locator(".error-panel").is_visible()
        assert page.locator(".error-languages a[lang=en]").evaluate("e=>e.href") == base + "en/"
        page.locator(".error-languages a[lang=en]").click()
        assert page.url == base + "en/"
        ctx.close()
        print("PASS 404: 40 direct/nested visits, five locales, four viewports; no-script recovery; responsive report table")
        browser.close()
    assert not failures, failures
finally:
    server.shutdown()
print("Browser regression: 50 archive/nav visits + 48 targeted article visits, 5 languages, 2 viewports, article JS on/off; passed.")
