#!/usr/bin/env python3
"""Independent mobile homepage QA, local-only. Never requests real external maps/phones.
Full checkout: python verify_mobile_homepage.py --before ./old --after ./new --report ./report.json
Subset fixture is diagnostic only: add --allow-incomplete-fixture (not full-site release proof).
"""
import argparse
import collections
import contextlib
import functools
import hashlib
import http.server
import json
import pathlib
import re
import sys
import threading
import urllib.parse
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops

LANGS = ["tr", "en", "ru", "bg", "el"]
VIEWPORTS = [(320,640),(390,844),(430,932),(1440,900)]
BASE = 'https://alparslanersoyarda-sudo.github.io/arda-hukuk-web/'
GUIDE = "dava-rehberleri/kira-davalari-ilk-basvuru-rehberi.html"
SEO_FILES = ["robots.txt","sitemap.xml","sitemap-index.xml","sitemap.txt","sitemap-tr.xml","sitemap-en.xml","sitemap-bg.xml","sitemap-ru.xml","sitemap-el.xml","rss.xml"]
class Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lang=None
        self.canon=[]
        self.alts=[]
        self.metas=[]
        self.scripts=[]
        self.title=[]
        self.h1=[]
        self.anchor_hrefs=[]
        self.ids=[]
        self._script=None
        self._text=None

    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=="html": self.lang=a.get("lang")
        if "id" in a: self.ids.append(a["id"])
        if tag=="meta": self.metas.append(tuple(sorted(a.items())))
        if tag=="link":
            if "canonical" in a.get("rel","").split(): self.canon.append(a.get("href"))
            if "alternate" in a.get("rel","").split() and a.get("hreflang"): self.alts.append((a.get("hreflang"), a.get("href")))
        if tag=="script" and a.get("type")=="application/ld+json":
            self._script=""
        if tag in ("title","h1"): self._text=(tag,[])
        if tag=="a" and "href" in a: self.anchor_hrefs.append(a["href"])

    def handle_data(self,data):
        if self._script is not None: self._script+=data
        if self._text: self._text[1].append(data)

    def handle_endtag(self, tag):
        if tag=="script" and self._script is not None:
            self.scripts.append(json.loads(self._script))
            self._script=None
        if self._text and tag==self._text[0]:
            getattr(self,tag).append(" ".join("".join(self._text[1]).split()))
            self._text=None

def parse(path):
    p=Parser()
    p.feed(path.read_text(encoding="utf-8"))
    return p

def rel(lang):
    return "" if lang=="tr" else lang+"/"

def snapshot(root, allow_incomplete):
    out={"root":str(root),"homes":{},"seo_files":{},"missing_seo_files":[]}
    for lang in LANGS:
        h=parse(root/rel(lang)/"index.html")
        assert h.lang==lang,("html lang",lang,h.lang)
        assert h.canon==[BASE+rel(lang)],("canonical",lang,h.canon)
        assert sorted(h.alts)==sorted([(s,BASE+rel(s)) for s in LANGS]+[("x-default",BASE)]),("hreflang",lang,h.alts)
        assert len(h.title)==len(h.h1)==1,("title/h1 count",lang,h.title,h.h1)
        assert len(h.ids)==len(set(h.ids)),("duplicate id",lang)
        assert any(dict(x).get("name")=="robots" and dict(x).get("content")=="index, follow" for x in h.metas),("robots",lang)
        out["homes"][lang]={"canonical":h.canon,"hreflang":sorted(h.alts),"meta":h.metas,"json_ld":h.scripts,"title":h.title,"h1":h.h1,"anchors":h.anchor_hrefs}
    for f in SEO_FILES:
        p=root/f
        if p.is_file():
            out["seo_files"][f]=hashlib.sha256(p.read_bytes()).hexdigest()
        else:
            out["missing_seo_files"].append(f)
    if out["missing_seo_files"] and not allow_incomplete:
        raise AssertionError(("incomplete source fixture",out["missing_seo_files"]))
    if (root/"sitemap.xml").exists():
        urls=[x.text.strip() for x in ET.parse(root/"sitemap.xml").getroot().findall("{*}url/{*}loc")]
        assert len(urls)==len(set(urls))==440,("sitemap expected 440 unique",len(urls),len(set(urls)))
        out["sitemap_count"]=len(urls)
        child_paths=[f"sitemap-{lang}.xml" for lang in LANGS]
        if all((root/f).is_file() for f in child_paths+["sitemap-index.xml","sitemap.txt"]):
            text_urls=[line.strip() for line in (root/"sitemap.txt").read_text(encoding="utf-8").splitlines() if line.strip()]
            assert len(text_urls)==len(set(text_urls))==440 and set(text_urls)==set(urls),"TXT sitemap set differs"
            index_urls={el.text.strip() for el in ET.parse(root/"sitemap-index.xml").getroot().findall("{*}sitemap/{*}loc")}
            assert index_urls=={BASE+f for f in child_paths},("sitemap index references",index_urls)
            childs=[]
            counts={}
            for lang,f in zip(LANGS,child_paths):
                child=[el.text.strip() for el in ET.parse(root/f).getroot().findall("{*}url/{*}loc")]
                assert len(child)==len(set(child)),("duplicate child sitemap",lang)
                counts[lang]=len(child)
                childs.extend(child)
            assert len(childs)==len(set(childs))==440 and set(childs)==set(urls),"child XML sitemap union differs"
            out["child_sitemap_counts"]=counts
        if not allow_incomplete:
            assert all((root/(u[len(BASE):]+"index.html" if u.endswith("/") else u[len(BASE):])).is_file() for u in urls), "incomplete sitemap pages"
    return out

def compare_invariants(before,after):
    assert before["seo_files"]==after["seo_files"],"sitemap/RSS/robots content changed"
    assert before["missing_seo_files"]==after["missing_seo_files"],"different fixture scope"
    for lang in LANGS:
        b=before["homes"][lang]; a=after["homes"][lang]
        for k in ("canonical","hreflang","meta","json_ld","title","h1"):
            assert b[k]==a[k],("homepage SEO invariant changed",lang,k)
        # Allow a new accessible shortcut to existing internal anchors; preserve all public navigation targets.
        old=collections.Counter(h for h in b["anchors"] if not h.startswith("#"))
        new=collections.Counter(h for h in a["anchors"] if not h.startswith("#"))
        assert set(old).issubset(new),("homepage nonfragment navigation target removed",lang,sorted(set(old)-set(new)))

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
@contextlib.contextmanager
def serve(root):
    server=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(QuietHandler,directory=str(root.parent)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield "http://127.0.0.1:%s/%s/"%(server.server_port,urllib.parse.quote(root.name))
    finally:
        server.shutdown()
        server.server_close()

def get_box(page,selector):
    el=page.locator(selector).first
    b=el.bounding_box() if el.count() and el.is_visible() else None
    return {k:round(v,1) for k,v in b.items()} if b else None

def measure_page(page):
    return {name:get_box(page,selector) for name,selector in {
        "h1":"h1","intro":".home-introduction .property-intro","hero_photo":".home-hero-visual",
        "lawyers":".home-lawyers","search":"#home-search-query","documents":".document-picker > summary",
        "contact":".home-first-contact","contact_bar":".mobile-contact-bar","map":".home-office-map-actions",
        "document_shortcut":"[data-document-picker-shortcut]"
    }.items()}

def run_browser(browser,root, screenshot_dir=None, require_phone_visual=False):
    entries=[]
    with serve(root) as base:
        for width,height in VIEWPORTS:
            for lang in LANGS:
                context=browser.new_context(viewport={"width":width,"height":height},device_scale_factor=1)
                # All external calls blocked or stubbed. Google map opens a local accessibility fixture only;
                # no real Google network calls or proof of Google's live function.
                def route(r):
                    if r.request.url.startswith(base.split(root.name)[0]):r.continue_()
                    elif r.request.url.startswith("https://www.google.com/maps/embed?"):
                        r.fulfill(status=200,content_type="text/html",body="<html><head><title>Local map fixture</title></head><body>Mock map</body></html>")
                    else:r.abort()
                context.route("**/*",route)
                page=context.new_page()
                errors=[];failed=[]
                page.on("pageerror",lambda error:errors.append(str(error)))
                page.on("response", lambda response:failed.append((response.status,response.url)) if response.url.startswith(base) and response.status>=400 else None)
                url=base+rel(lang)
                try:
                    response=page.goto(url,wait_until="networkidle")
                    assert response and response.ok,("HTTP",url)
                    page.evaluate("document.fonts.ready.then(()=>true)")
                    assert page.locator("h1").count()==page.locator("main").count()==1,(lang,width,"single h1/main")
                    assert page.locator("html").get_attribute("lang")==lang,(lang,width,"lang")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2"),(lang,width,"horizontal scroll")
                    photo=page.locator(".home-hero-visual")
                    assert photo.evaluate("el=>el.complete && el.naturalWidth>0"),(lang,width,"hero photo broken")
                    assert page.locator("#home-search-query").is_visible(),(lang,width,"search unavailable")
                    assert page.get_by_role("search").count()==1 and page.get_by_role("searchbox").count()==1,(lang,width,"search semantic roles")
                    assert page.locator("header nav[aria-label]").count()==1 and page.locator("main#icerik").count()==1,(lang,width,"nav/main semantic landmarks")
                    assert page.locator("#home-search-query").get_attribute("aria-controls")=="home-search-results"
                    assert page.locator("label[for=home-search-query]").count()==1
                    assert page.locator(".home-first-contact a[href='tel:+905333899193']").count()==1
                    assert page.locator(".home-office-map-actions a[href*='google.com/maps?cid=']").count()==1
                    box=measure_page(page)
                    img=box["hero_photo"]; search=box["search"]; bar=box["contact_bar"]; heading=box["h1"]
                    assert img and search and heading,(lang,width,"missing boxes")
                    entry={"locale":lang,"width":width,"height":height,"geometry":box,
                           "search_ends_above_fold":search["y"]+search["height"]<= (bar["y"] if bar else height),
                           "hero_source":photo.evaluate("el=>el.currentSrc"),
                           "hero_natural_width":photo.evaluate("el=>el.naturalWidth"),
                           "main_focusable_visual_order":page.evaluate("""() => [...document.querySelectorAll('main a[href],main button,main input,main summary')].filter(e=>e.getClientRects().length && e.tabIndex>=0).slice(0,22).map((e)=>({tag:e.tagName,id:e.id,href:e.getAttribute('href'),text:(e.innerText||e.getAttribute('placeholder')||'').trim().slice(0,80),top:Math.round(e.getBoundingClientRect().top)}))""")}
                    if width<=430:
                        assert bar is not None,(lang,width,"mobile contact bar missing")
                        assert 0 <= bar["y"] <=height and bar["y"]+bar["height"]<=height+2,(lang,width,"contact bar out of viewport")
                        assert page.locator(".mobile-contact-bar a[href='tel:+905333899193']").count()==1
                        if require_phone_visual:
                            contact_link=page.locator(".mobile-contact-bar a[href='tel:+905333899193']")
                            contact_box=contact_link.bounding_box()
                            assert contact_box and contact_box["width"]>=44 and contact_box["height"]>=44,(lang,width,"small phone target")
                            icon=contact_link.evaluate("""async el=>{const s=getComputedStyle(el,'::before');const u=s.backgroundImage.slice(4,-1).replace(/^["']|["']$/g,'');const image=new Image();image.src=u;let decoded=false;try{await image.decode();decoded=true}catch(e){}return {width:parseFloat(s.width),height:parseFloat(s.height),backgroundImage:s.backgroundImage.startsWith('url(')&&u.startsWith('data:image/svg+xml,'),decoded:decoded,text:el.textContent.trim()}}""")
                            assert icon["backgroundImage"] and icon["decoded"] and icon["width"]>=32 and icon["height"]>=32 and icon["text"],(lang,width,"phone icon missing or unreadable",icon)
                            entry["phone_visual"]=icon
                        assert page.evaluate("parseFloat(getComputedStyle(document.body).paddingBottom)")>=bar["height"]-2,(lang,width,"bar not reserved in layout")
                        if screenshot_dir:
                            screenshot_dir.mkdir(parents=True,exist_ok=True)
                            page.screenshot(path=str(screenshot_dir/f"{lang}-{width}.png"))
                        button=page.locator(".menu-toggle")
                        if button.is_visible():
                            button.click()
                            assert button.get_attribute("aria-expanded")=="true"
                            page.keyboard.press("Escape")
                            assert button.get_attribute("aria-expanded")=="false"
                    else:
                        assert bar is None,(lang,width,"desktop shows mobile contact bar")
                        assert page.locator("body.home-mobile-pilot, .home-mobile-tools, .home-mobile-locality").count()==0,(lang,width,"mobile enhancement leaking into desktop")
                        if screenshot_dir:
                            screenshot_dir.mkdir(parents=True,exist_ok=True)
                            # Wait for in-viewport image decoding and eliminate blink/animation noise.
                            page.evaluate("""async()=>{await document.fonts.ready;await Promise.all([...document.images].filter(i=>i.getBoundingClientRect().top<innerHeight && i.getBoundingClientRect().bottom>0).map(i=>i.decode().catch(()=>{})));await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));}""")
                            for n in range(3):
                                suffix="" if n==0 else f"-repeat{n}"
                                page.screenshot(path=str(screenshot_dir/f"{lang}-{width}{suffix}.png"),animations="disabled",caret="hide",scale="css")
                                page.wait_for_timeout(100)
                    language_switcher=page.locator("details.language-switcher")
                    assert language_switcher.count()==1
                    language_summary=language_switcher.locator("summary").first
                    assert language_summary.get_attribute("aria-label")
                    language_summary.click()
                    assert language_switcher.evaluate("el=>el.open")
                    assert language_switcher.locator("a[hreflang]").count()==5 and language_switcher.locator('a[aria-current="true"]').count()==1
                    page.keyboard.press("Escape")
                    assert not language_switcher.evaluate("el=>el.open")
                    # Trigger the actual document picker via its native summary; test localized shortcut if present.
                    picker=page.locator(".document-picker")
                    shortcut=page.locator("[data-document-picker-shortcut]")
                    if shortcut.count() and shortcut.first.is_visible():
                        shortcut.first.evaluate("el=>el.scrollIntoView({block:'center',behavior:'instant'})")
                        shortcut.first.click()
                    else:
                        picker.locator("summary").first.evaluate("el=>el.scrollIntoView({block:'center',behavior:'instant'})")
                        picker.locator("summary").first.click()
                    assert picker.evaluate("el=>el.open"),(lang,width,"document picker failed")
                    assert picker.locator("nav a").count()>=4
                    picker.locator("summary").first.focus()
                    page.keyboard.press("Escape")
                    assert not picker.evaluate("el=>el.open"),(lang,width,"document picker escape failed")
                    # Query a known language-localized alias. All catalogs must be present in the checkout.
                    form=page.locator("[data-home-search]")
                    query=form.locator("[name=query]")
                    alias=form.get_attribute("data-rental-aliases").split("|")[0]
                    assert len(alias)>=2
                    query.fill(alias)
                    page.wait_for_function("""g=>[...document.querySelectorAll('.home-search-results a')].some(a=>a.href.includes(g))""",arg=GUIDE,timeout=8000)
                    assert page.locator(".home-search-results").is_visible(),(lang,width,"localized search failed")
                    query.fill("")
                    assert not page.locator(".home-search-results").is_visible(),(lang,width,"clear result failed")
                    # Map should remain unloaded until user selects show; test only local UI.
                    panel=page.locator("#home-office-map")
                    toggle=page.locator("[data-office-map-toggle]")
                    assert panel.locator("iframe").count()==0,(lang,width,"map preloaded")
                    toggle.evaluate("el=>el.scrollIntoView({block:'center',behavior:'instant'})")
                    toggle.click()
                    assert toggle.get_attribute("aria-expanded")=="true" and panel.locator("iframe").count()==1,(lang,width,"map show")
                    assert panel.locator("iframe").get_attribute("title"),(lang,width,"map iframe title")
                    toggle.click()
                    assert toggle.get_attribute("aria-expanded")=="false" and panel.locator("iframe").count()==0,(lang,width,"map hide")
                    # Reflow dynamic mobile enhancements on resize without losing focus or duplicating controls.
                    if width==390:
                        query.focus()
                        initial_intro=query.evaluate("el=>!!el.closest('.home-introduction')")
                        page.set_viewport_size({"width":1440,"height":900})
                        page.wait_for_function("!document.querySelector('[data-home-search]').closest('.home-introduction')")
                        assert page.locator("#home-search-query").count()==1 and picker.count()==1
                        assert query.evaluate("el=>el===document.activeElement"),(lang,width,"focus lost resizing desktop")
                        page.set_viewport_size({"width":width,"height":height})
                        page.wait_for_function("expected=>!!document.querySelector('[data-home-search]').closest('.home-introduction')===expected",arg=initial_intro)
                        assert page.locator("#home-search-query").count()==1 and picker.count()==1
                        assert query.evaluate("el=>el===document.activeElement"),(lang,width,"focus lost resizing mobile")
                        query.fill(alias)
                        page.wait_for_function("""g=>[...document.querySelectorAll('.home-search-results a')].some(a=>a.href.includes(g))""",arg=GUIDE,timeout=8000)
                        query.fill("")
                        entry["resize_round_trip"]="passed"
                    page.evaluate("window.scrollTo({top:document.body.scrollHeight,behavior:'instant'})")
                    if bar:
                        last_footer=page.locator("footer .legal").bounding_box()
                        assert last_footer and last_footer["y"]+last_footer["height"]<=bar["y"]+2,(lang,width,"bottom footer obscured")
                    entry.update({"menu_documents_localized_search_map_toggle":"passed","pageerrors":errors,"failed_local_responses":failed})
                    assert not errors,(lang,width,"JS errors",errors)
                    assert not failed,(lang,width,"failed local resources",failed)
                    entries.append(entry)
                    print("PASS",root.name,lang,width,"search_y",search["y"],"contact_y",box["contact"]["y"],flush=True)
                finally:
                    context.close()
            # Basic no-JS fallback across all 5 languages (use 390px only).
        for lang in LANGS:
            context=browser.new_context(viewport={"width":390,"height":844},java_script_enabled=False)
            page=context.new_page()
            context.route("**/*",lambda r:r.continue_() if r.request.url.startswith(base.split(root.name)[0]) else r.abort())
            response=page.goto(base+rel(lang),wait_until="load")
            assert response and response.ok and page.locator("h1").count()==1
            assert page.locator(".document-picker > summary").is_visible() and page.locator("main a[href='tel:+905333899193']").count()>0
            assert page.locator(".home-office-map-actions a[href*='google.com/maps?cid=']").is_visible()
            assert page.locator(".home-office-map iframe").count()==0
            context.close()
            print("PASS no-JS",root.name,lang,flush=True)
    return entries

def check_compact_navigation(browser,root,screenshot_dir=None):
    """Targeted narrow and short viewport regression checks (candidate only)."""
    results=[]
    with serve(root) as base:
        for width,height in [(320,640),(360,740),(390,844),(430,932),(740,360),(667,375)]:
            for lang in LANGS:
                context=browser.new_context(viewport={"width":width,"height":height},device_scale_factor=1)
                context.route("**/*",lambda r:r.continue_() if r.request.url.startswith(base.split(root.name)[0]) else r.abort())
                page=context.new_page()
                errors=[]
                page.on("pageerror",lambda error:errors.append(str(error)))
                try:
                    response=page.goto(base+rel(lang),wait_until="networkidle")
                    assert response and response.ok
                    page.evaluate("document.fonts.ready.then(()=>true)")
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+2"),(lang,width,"horizontal overflow")
                    brand=page.locator(".brand > span:last-child")
                    assert brand.is_visible()
                    words=brand.evaluate(r"""el=>{
                      const walker=document.createTreeWalker(el,NodeFilter.SHOW_TEXT),splits=[],overflow=[];
                      const box=el.getBoundingClientRect();
                      while(walker.nextNode()){
                        const n=walker.currentNode;
                        for(const m of n.textContent.matchAll(/\S+/gu)){
                          const range=document.createRange();
                          range.setStart(n,m.index);range.setEnd(n,m.index+m[0].length);
                          const rs=[...range.getClientRects()];
                          if(new Set(rs.map(r=>Math.round(r.top))).size>1)splits.push(m[0]);
                          if(rs.some(r=>r.left<box.left-1||r.right>box.right+1))overflow.push(m[0]);
                        }
                      }
                      return {splits,overflow};
                    }""")
                    if width<=390:
                        assert words=={"splits":[],"overflow":[]},(lang,width,"brand word split/overflow",words)
                    code=page.locator(".language-code")
                    assert code.text_content()==lang.upper()
                    assert code.get_attribute("translate")=="no" and "notranslate" in code.get_attribute("class").split()
                    button=page.locator(".menu-toggle")
                    summary=page.locator(".language-switcher summary")
                    for control in (button,summary):
                        b=control.bounding_box()
                        assert b and b["width"]>=44 and b["height"]>=44,(lang,width,"small touch target",b)
                    top=get_box(page,"header")
                    bar=get_box(page,".mobile-contact-bar")
                    search=get_box(page,"#home-search-query")
                    docs=get_box(page,".document-picker > summary")
                    if width<=430:
                        assert bar and search["y"]+search["height"]<=bar["y"],(lang,width,"search under fixed bar")
                        assert docs["y"]+docs["height"]<=bar["y"]+1,(lang,width,"quick document link below fixed bar",docs,bar)
                    if screenshot_dir:
                        screenshot_dir.mkdir(parents=True,exist_ok=True)
                        page.screenshot(path=str(screenshot_dir/f"{lang}-{width}x{height}.png"),animations="disabled",caret="hide")
                    def verify_popover(popover):
                        bound=popover.bounding_box()
                        available=page.evaluate("""() => {
                          const bar=document.querySelector('.mobile-contact-bar');
                          return Math.min(innerHeight,bar?.getClientRects().length?bar.getBoundingClientRect().top:innerHeight);
                        }""")
                        assert bound and bound["y"]>=0 and bound["y"]+bound["height"]<=available-6,(lang,width,"popover hidden under fixed bar",bound,available)
                        size=popover.evaluate("e=>({client:e.clientHeight,scroll:e.scrollHeight,overflow:getComputedStyle(e).overflowY})")
                        assert size["overflow"]=="auto",(lang,width,"non-scrollable popover")
                        last=popover.locator("a").last
                        last.scroll_into_view_if_needed()
                        last_box=last.bounding_box()
                        visible=popover.bounding_box()
                        assert last_box and last_box["y"]+last_box["height"]<=visible["y"]+visible["height"]+1,(lang,width,"last link is not reachable")
                        return size
                    button.click()
                    assert button.get_attribute("aria-expanded")=="true"
                    menu=page.locator("#ana-menu")
                    menu_size=verify_popover(menu)
                    assert menu.locator("a").count()>=7
                    page.keyboard.press("Escape")
                    assert button.get_attribute("aria-expanded")=="false"
                    assert button.evaluate("e=>e===document.activeElement")
                    summary.click()
                    choices=page.locator(".language-choices")
                    assert choices.locator("a[hreflang]").count()==5
                    assert choices.locator("a[hreflang][translate=no]").count()==5
                    assert choices.locator("a[aria-current=true]").get_attribute("hreflang")==lang
                    page.wait_for_function("document.querySelector('.language-choices').style.overflowY==='auto'")
                    lang_size=verify_popover(choices)
                    page.keyboard.press("Escape")
                    assert not page.locator("details.language-switcher").evaluate("e=>e.open")
                    assert summary.evaluate("e=>e===document.activeElement")
                    if width<=430:
                        # Opening a popover then reducing visual space via a resized viewport.
                        button.click()
                        page.set_viewport_size({"width":width,"height":360})
                        page.wait_for_timeout(80)
                        verify_popover(menu)
                        page.keyboard.press("Escape")
                        page.set_viewport_size({"width":width,"height":height})
                        # Search can still take focus and accept keystrokes.
                        page.locator("#home-search-query").focus()
                        assert page.locator("#home-search-query").evaluate("e=>e===document.activeElement")
                        page.keyboard.type("2026")
                        assert page.locator("#home-search-query").input_value()=="2026"
                    assert not errors,(lang,width,errors)
                    results.append({"locale":lang,"width":width,"height":height,"header":top,"search":search,"documents":docs,"bar":bar,"brand_words":words,"menu":menu_size,"language":lang_size})
                    print("PASS compact navigation",lang,width,height,flush=True)
                finally:
                    context.close()
    return results


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--before",required=True,type=pathlib.Path)
    ap.add_argument("--after",required=True,type=pathlib.Path)
    ap.add_argument("--report",type=pathlib.Path)
    ap.add_argument("--screenshots",type=pathlib.Path)
    ap.add_argument("--allow-incomplete-fixture",action="store_true")
    ap.add_argument("--chromium",default=None,help="Use bundled Playwright Chromium by default; optional explicit executable path")
    ap.add_argument("--require-search-improvement",action="store_true")
    ap.add_argument("--require-phone-visual",action="store_true")
    ap.add_argument("--require-compact-navigation",action="store_true")
    ap.add_argument("--require-desktop-pixel-identical",action="store_true",help="Requires --screenshots")
    ap.add_argument("--desktop-max-changed-pixels",type=int,default=None,help="Explicit tiny visual raster tolerance, per frame; requires exact desktop geometry and screenshots")
    args=ap.parse_args()
    if (args.require_desktop_pixel_identical or args.desktop_max_changed_pixels is not None) and not args.screenshots:
        ap.error("desktop pixel gate needs --screenshots")
    if args.desktop_max_changed_pixels is not None and not 0<=args.desktop_max_changed_pixels<=64:
        ap.error("visual threshold must be within 0..64 pixels")
    before=args.before.resolve();after=args.after.resolve()
    before_source=snapshot(before,args.allow_incomplete_fixture);after_source=snapshot(after,args.allow_incomplete_fixture)
    compare_invariants(before_source,after_source)
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path=args.chromium,args=["--no-sandbox"])
        b=run_browser(browser,before,args.screenshots/"before" if args.screenshots else None)
        a=run_browser(browser,after,args.screenshots/"after" if args.screenshots else None,require_phone_visual=args.require_phone_visual)
        compact=check_compact_navigation(browser,after,args.screenshots/"compact" if args.screenshots else None) if args.require_compact_navigation else []
        browser.close()
    comp=[]
    for old,new in zip(b,a):
        assert (old["locale"],old["width"])==(new["locale"],new["width"])
        row={"locale":old["locale"],"width":old["width"],"height":old["height"]}
        for key in ("h1","hero_photo","search","documents","contact"):
            row[key+"_before_y"]=old["geometry"][key]["y"]
            row[key+"_after_y"]=new["geometry"][key]["y"]
            row[key+"_delta_y"]=round(new["geometry"][key]["y"]-old["geometry"][key]["y"],1)
        if old["width"]>=1440:
            if args.screenshots:
                suffixes=["","-repeat1","-repeat2"]
                def images(side,locale):
                    return [Image.open(args.screenshots/side/f"{locale}-1440{suffix}.png").convert("RGB") for suffix in suffixes]
                bi,ai=images("before",old["locale"]),images("after",new["locale"])
                assert len({i.size for i in bi+ai})==1
                def pixel_count(left,right):
                    r,g,b=ImageChops.difference(left,right).split()
                    peak=ImageChops.lighter(ImageChops.lighter(r,g),b)
                    histogram=peak.histogram()
                    return left.width*left.height-histogram[0]
                cross=[pixel_count(x,y) for x in bi for y in ai]
                repeat_before=[pixel_count(bi[0],i) for i in bi[1:]]
                repeat_after=[pixel_count(ai[0],i) for i in ai[1:]]
                row["desktop_changed_pixels"]=min(cross)
                row["desktop_cross_repeat_pixels"]=cross
                row["desktop_baseline_render_variation"]=repeat_before
                row["desktop_candidate_render_variation"]=repeat_after
                row["desktop_total_pixels"]=bi[0].width*bi[0].height
                if args.desktop_max_changed_pixels is not None:
                    row["desktop_pixel_tolerance"]=args.desktop_max_changed_pixels
                    assert max(cross+repeat_before+repeat_after)<=args.desktop_max_changed_pixels,("desktop visual tolerance exceeded",row)
                if args.require_desktop_pixel_identical:
                    # Require exact matching frame; report all pairs transparently.
                    assert row["desktop_changed_pixels"]==0,("desktop screenshot changed",row)
            for key in ("h1","hero_photo","search","documents","contact"):
                for coord in ("x","y","width","height"):
                    assert old["geometry"][key][coord]==new["geometry"][key][coord],("desktop changed",row["locale"],key,coord,old["geometry"][key],new["geometry"][key])
        if args.require_search_improvement and old["width"]<=430:
            assert row["search_delta_y"] < -1,("search did not move earlier",row)
        if args.require_compact_navigation and old["width"]==320:
            assert row["search_delta_y"]<=-15,("320px search did not move up",row)
        if args.require_compact_navigation and 320<old["width"]<=430:
            assert row["search_delta_y"]<=2,("search moved down",row)
        comp.append(row)
    result={"scope":"local synthetic Chromium, no device keyboard/Google indexing/remote map assurance","fully_materialized_site":not args.allow_incomplete_fixture,"seo_invariants":True,
            "before_static":before_source,"after_static":after_source,"before":b,"after":a,"comparison":comp,"compact_navigation":compact}
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print("PASS all mobile homepage static/browser checks",len(a),"candidate viewports+locale combinations")
    print(json.dumps(comp,ensure_ascii=False,indent=2))
if __name__=="__main__":
    main()
