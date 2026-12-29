#!/usr/bin/env python3
"""배포 주소를 실제 브라우저로 점검한다: python3 tools/check_live.py"""
import os
from playwright.sync_api import sync_playwright

URL = "https://kim006z.github.io/galdal/"
env = dict(os.environ)
env["LD_LIBRARY_PATH"] = "/workspace/.local/chromium-libs"
env["FONTCONFIG_FILE"] = "/workspace/.config/fontconfig/fonts.conf"

PATHS = ["", "m/1/", "c/태국/", "q/travel-countries-best-general-5/", "how/", "responsive/", "m/", "c/", "q/"]

with sync_playwright() as p:
    b = p.chromium.launch(headless=True, args=["--no-sandbox"], env=env)
    for w, h in ((1920, 1080), (1440, 900), (1280, 800), (390, 844)):
        ctx = b.new_context(viewport={"width": w, "height": h})
        page = ctx.new_page()
        errs, failed = [], []
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.on("requestfailed", lambda r: failed.append(r.url))
        page.on("response", lambda r: failed.append(f"{r.status} {r.url}") if r.status >= 400 else None)
        for path in PATHS:
            page.goto(URL + path, wait_until="networkidle", timeout=45000)
            page.wait_for_timeout(600)
            ov = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
            assert ov <= 1, (w, path, ov)
        print(w, "ok", "console", errs, "failed", failed)
        ctx.close()
    # interact
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    page.goto(URL, wait_until="networkidle", timeout=45000)
    page.locator('.mchip[data-month="1"]').click(); page.locator("#dryFilter").check()
    print("1월 반팔 dry:", page.locator("#resultTitle").inner_text(), page.locator("#rows li.crow").count())
    page.locator('.chip[data-outfit="jacket"]').click()
    print("jacket:", page.locator("#resultTitle").inner_text())
    page.wait_for_timeout(3500)
    print("now sample:", page.locator("#rows .now").first.inner_text())
    print("liveFail visible:", page.locator("#liveFail").is_visible())
    b.close()
