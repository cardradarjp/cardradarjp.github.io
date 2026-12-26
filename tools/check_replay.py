"""Optional offline Chromium smoke test of a private replay generation."""
import json
from pathlib import Path
import sys
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright
from replay_post import verify

work, saved, profiles, chromium = map(Path, sys.argv[1:])
release = verify(work, (work / "CURRENT").read_text())
record = json.loads((release / "record.json").read_text())
ready = not any("reason" in a for a in record["attachments"])
errors = []


def route(request):
    url = urlparse(request.request.url)
    if url.hostname == "localhost":
        name = "osaka-nihonbashi.html" if url.path == path else url.path[1:]
        for root in (release, Path.cwd()):
            file = root / name
            if file.resolve().is_relative_to(root.resolve()) and file.is_file():
                return request.fulfill(path=file)
    if url.hostname == "pbs.twimg.com":
        folder = profiles if url.path.startswith("/profile_images/") else saved
        file = folder / Path(url.path).name
        if file.is_file():
            return request.fulfill(path=file)
    request.abort()



def gestures(page, card, step):
    cdp = page.context.new_cdp_session(page)
    def swipe(dx, dy):
        x = 285 if dx < 0 else 90 if dx else 184
        for n in [0, 2, 4, 6, 8, 10, 11]:
            cdp.send("Input.dispatchTouchEvent", {
                "type": "touchStart" if not n else "touchEnd" if n == 11 else "touchMove",
                "touchPoints": [] if n == 11 else [dict(x=x+dx*n/10, y=370+dy*n/10)]})
            page.wait_for_timeout(35)
        page.wait_for_timeout(500)
    def left():
        return card.evaluate("e=>e.parentElement.scrollLeft")
    card.evaluate("e=>e.scrollIntoView({block:'center',inline:'start'})")
    page.wait_for_timeout(550)
    start = left()
    total = sum({"grid4x2": 2, "notice": 2, "mixed": 5}.get(x["mode"], 1)
                for x in record["attachments"])
    for dx in [-216, 216]:
        for n in range(1, total):
            swipe(dx, 0)
            i = n if dx < 0 else total - 1 - n
            assert abs(left()-start-i*step) < 20, (i, left(), start)
    y = page.evaluate("scrollY")
    swipe(0, -100)
    assert page.evaluate("scrollY") > y+20
    print("touch round trip + vertical", total, step, flush=True)
    cdp.detach()

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=str(chromium), args=["--disable-gpu"])
    for path in ("/osaka-nihonbashi.html", "/osaka-nihonbashi"):
        page = browser.new_page(viewport=dict(width=375, height=667), is_mobile=True,
                                has_touch=True, service_workers="block")
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.route("**/*", route)
        page.add_init_script("Date.now=()=>Date.parse('2026-12-21T06:30:18Z')")
        page.goto("http://localhost" + path, wait_until="domcontentloaded")
        find = page.locator
        wait = page.wait_for_timeout
        find(".cr-mode").first.wait_for(state="attached", timeout=10000)
        wait(650)
        fallback = find('[data-manual-post][data-status="mock-142"]')
        feed = find('#timelineList [data-cardradar-pilot="mock-142"]')
        store = find('.store-post-card[data-cr-source="mock-142"]:not(.store-table-slice-card)')
        print(browser.version, path, fallback.count(), feed.count(), store.count(), errors, flush=True)
        assert fallback.count() == int(not ready) and feed.count() == int(ready)
        assert find("#timelineList [data-cardradar-pilot]").count() == 11 + int(ready)
        groups = find("#storeGroupList>.store-group:not(.hidden):has(.store-post-card:not(.hidden))")
        print("visible stores", groups.count(), flush=True)
        assert groups.count() == 55
        for selector in ['#timelineList [data-cardradar-pilot]:not([data-status="mock-142"])',
                         '#storeView .store-post-card[data-cr-source]:not([data-status="mock-142"])']:
            counts = find(selector).evaluate_all("""nodes=>{
              const all=nodes.flatMap(n=>n.matches('.store-post-card')?[n]:
                [...n.querySelectorAll('.timeline-image')]);
              const photos=all.filter(n=>!n.matches('.store-table-slice-card,[data-feed-panel]'));
              return [new Set(nodes.map(n=>n.dataset.status)).size,photos.length,all.length];
            }""")
            assert counts == [11,41,62], counts
        if not ready:
            assert fallback.is_visible() and fallback.locator("a").first.is_visible()
            assert fallback.locator("a").first.get_attribute("href") == record["url"]
            page.close()
            continue
        assert store.count() == len(record["attachments"])
        group = store.first.locator("xpath=ancestor::*[contains(concat(' ',@class,' '),' store-group ')][1]")
        more = group.locator(".store-expand-button")
        if more.count() and more.first.is_visible():
            more.first.evaluate("e=>e.click()")
            wait(300)
        for view, cards, width in [("store", store, 304), ("feed", feed.locator(
                ".timeline-image:not([data-feed-panel])"), 285)]:
            if view == "feed":
                find("#timelineViewButton").evaluate("e=>e.click()")
                wait(400)
            assert cards.count() == len(record["attachments"])
            for index, photo in enumerate(record["attachments"]):
                card = cards.nth(index)
                card.evaluate("e=>e.scrollIntoView({block:'center',inline:'start'})")
                wait(400)
                info = (group if view == "store" else feed).locator('.cr-post-info[data-cr-source="mock-142"]')
                assert info.is_visible() and "テスト専用" in info.text_content(), view
                mode = photo["mode"]
                n = {"grid4x2": 2, "notice": 2, "mixed": 5}.get(mode, 1)
                m = {"grid4x2": 8, "notice": 5, "mixed": 20, "grid2x2": 4}.get(mode, 1)
                for value, total in [("auto", n), (mode if m > 1 else "original", m),
                                     ("original", 1), ("auto", n)]:
                    card.locator("select").first.select_option(value, force=True)
                    wait(100)
                    result = card.evaluate("""(e,n)=>{
                      const rows=[];
                      for(let i=0;i<n;i++,e=e.nextElementSibling){
                        const img=e.querySelector('.table-split-frame')||e.querySelector('img[src*="replay_"]');
                        rows.push([e.querySelector('.cr-piece').textContent,img.getBoundingClientRect().width,
                                   e.querySelector('select').value]);
                      }
                      return rows;
                    }""", total)
                    for i, (number, w, selected) in enumerate(result, 1):
                        assert selected == value and abs(w-width) <= 3, (view, value, result)
                        assert number == (f"分割 {i}/{total}" if total > 1 else ""), result
                print(view, index+1, n, m, round(result[0][1]), flush=True)
            if path.endswith(".html"):
                gestures(page, cards.first, 325 if view == "store" else 294)
        page.close()
    browser.close()
assert not errors, errors
