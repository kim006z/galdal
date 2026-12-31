#!/usr/bin/env python3
"""화면 사진을 만든다 (README·/responsive/ 쪽에 쓰는 것). 로컬 site/ 를 띄우고 찍는다.

실행: python3 tools/screenshots.py
"""
from __future__ import annotations

import functools
import http.server
import json
import os
import socketserver
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
OUT = ROOT / "media" / "screenshots"
SHOTS = SITE / "assets" / "shots"
PORT = 8157
LIBS = "/workspace/.local/chromium-libs"
FONTCONFIG = "/workspace/.config/fontconfig/fonts.conf"


def mock_forecast(route):
    from urllib.parse import parse_qs, urlparse
    q = parse_qs(urlparse(route.request.url).query)
    n = len(q.get("latitude", [""])[0].split(","))
    body = [
        {"current": {"temperature_2m": 27.0 + (i % 4), "weather_code": [0, 1, 2, 0][i % 4]}, "utc_offset_seconds": 32400}
        for i in range(n)
    ]
    route.fulfill(status=200, content_type="application/json", body=json.dumps(body))


def main() -> int:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SITE))
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}"
    OUT.mkdir(parents=True, exist_ok=True)
    SHOTS.mkdir(parents=True, exist_ok=True)

    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = LIBS
    env["FONTCONFIG_FILE"] = FONTCONFIG

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"], env=env)

        # 데스크톱 처음 화면
        ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page = ctx.new_page()
        page.route("**/api.open-meteo.com/**", mock_forecast)
        page.goto(base + "/", wait_until="networkidle")
        page.wait_for_timeout(500)
        page.screenshot(path=str(OUT / "home-desktop-1440.png"))
        page.locator("#winterScore").screenshot(path=str(OUT / "score-desktop-1440.png"))
        page.locator("#outfitChips").scroll_into_view_if_needed()
        # 1월 반팔 + 관심 담기 3곳
        page.locator('.mchip[data-month="1"]').click()
        page.wait_for_timeout(200)
        for i in range(3):
            page.locator("#rows li.crow").nth(i).locator(".watchbtn").click()
            page.wait_for_timeout(80)
        page.locator("#result").screenshot(path=str(OUT / "invert-desktop-1440.png"))
        page.locator("#invert").screenshot(path=str(OUT / "invert-section-1440.png"))
        page.locator("#watch").screenshot(path=str(OUT / "watch-desktop-1440.png"))
        # 나라 쪽
        page.goto(base + "/c/태국/", wait_until="networkidle")
        page.wait_for_timeout(600)
        page.screenshot(path=str(OUT / "country-desktop-1440.png"))
        # 질문 쪽
        page.goto(base + "/q/travel-countries-best-general-5/", wait_until="networkidle")
        page.wait_for_timeout(500)
        page.screenshot(path=str(OUT / "question-desktop-1440.png"))
        # 처음 화면으로 돌아가 검산·발견·표
        page.goto(base + "/", wait_until="networkidle")
        page.wait_for_timeout(500)
        page.locator("section.season").screenshot(path=str(OUT / "season-1440.png"))
        page.locator("section#clothing").screenshot(path=str(OUT / "clothing-1440.png"))
        page.locator("section.matrix .matrixwrap").screenshot(path=str(OUT / "matrix-1440.png"))
        # 화면 점검 쪽
        page.goto(base + "/responsive/", wait_until="networkidle")
        page.wait_for_timeout(400)
        page.screenshot(path=str(OUT / "responsive-desktop-1440.png"))
        ctx.close()

        # 휴대폰 390
        ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
        page = ctx.new_page()
        page.route("**/api.open-meteo.com/**", mock_forecast)
        page.goto(base + "/", wait_until="networkidle")
        page.wait_for_timeout(500)
        page.screenshot(path=str(OUT / "home-mobile-390.png"))
        page.locator("#winterScore").screenshot(path=str(OUT / "score-mobile-390.png"))
        page.locator("#rows li.crow").nth(0).scroll_into_view_if_needed()
        page.wait_for_timeout(200)
        page.locator("#rows li.crow").nth(0).locator(".watchbtn").click()
        page.wait_for_timeout(200)
        page.locator("#invert").screenshot(path=str(OUT / "invert-mobile-390.png"))
        page.goto(base + "/c/태국/", wait_until="networkidle")
        page.wait_for_timeout(600)
        page.screenshot(path=str(OUT / "country-mobile-390.png"))
        page.goto(base + "/responsive/", wait_until="networkidle")
        page.wait_for_timeout(400)
        page.screenshot(path=str(OUT / "responsive-mobile-390.png"))
        ctx.close()
        b.close()
    httpd.shutdown()

    # /responsive/ 쪽에 보여 줄 처음 화면 두 장을 site 안으로 복사
    for name in ("home-desktop-1440.png", "home-mobile-390.png", "clothing-1440.png"):
        (SHOTS / name).write_bytes((OUT / name).read_bytes())
    print("saved", len(list(OUT.glob("*.png"))), "screenshots ->", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
