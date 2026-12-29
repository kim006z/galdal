#!/usr/bin/env python3
"""site/ 를 로컬에서 열어 화면 폭별 가로 넘침, 글꼴 용량, 명도 대비를 재고
data/responsive_check.json 에 적는다. /responsive/ 쪽이 이 값을 글로 보여 준다.

실행: python3 tools/measure_responsive.py
"""
from __future__ import annotations

import functools
import http.server
import json
import os
import socketserver
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
OUT = ROOT / "data" / "responsive_check.json"
PORT = 8151
LIBS = "/workspace/.local/chromium-libs"
FONTCONFIG = "/workspace/.config/fontconfig/fonts.conf"

WIDTHS = [1920, 1440, 1280, 768, 390]
ROUTES = [
    ("/", "처음 화면"),
    ("/m/1/", "월별 쪽"),
    ("/c/태국/", "나라 쪽"),
    ("/q/travel-countries-best-general-5/", "질문 쪽"),
    ("/how/", "방법 쪽"),
    ("/responsive/", "화면 점검 쪽"),
]

# CSS 쪽 변수(site/assets/style.css)와 같은 값이어야 한다. 시험이 값을 견준다.
PALETTE = {
    "paper": "#f3eee2", "paper-2": "#fbf8f0", "ink": "#1b1815", "muted": "#6c6456",
    "tee": "#bd3f24", "long": "#a85f12", "jacket": "#6f8737", "coat": "#2f7289", "padded": "#27456c",
    "tee-soft": "#f1d4c7", "long-soft": "#f4e1c4", "jacket-soft": "#e3e7c6", "coat-soft": "#d2e2e8", "padded-soft": "#d3dae8",
    "tee-text": "#8c2c18", "long-text": "#824f0f", "jacket-text": "#4b5d22", "coat-text": "#1f5266", "padded-text": "#1b3357",
}

CONTRAST_PAIRS = [
    ("본문 글씨 (잉크 / 종이)", "ink", "paper", "본문", 4.5),
    ("보조 글씨 (회색 / 종이)", "muted", "paper", "보조 본문", 4.5),
    ("반팔 온도 숫자", "tee", "paper", "큰 글씨", 3.0),
    ("얇은 긴팔 온도 숫자", "long", "paper", "큰 글씨", 3.0),
    ("가디건·재킷 온도 숫자", "jacket", "paper", "큰 글씨", 3.0),
    ("코트 온도 숫자", "coat", "paper", "큰 글씨", 3.0),
    ("패딩 온도 숫자", "padded", "paper", "큰 글씨", 3.0),
    ("반팔 꼬리표", "tee-text", "tee-soft", "본문", 4.5),
    ("얇은 긴팔 꼬리표", "long-text", "long-soft", "본문", 4.5),
    ("가디건·재킷 꼬리표", "jacket-text", "jacket-soft", "본문", 4.5),
    ("코트 꼬리표", "coat-text", "coat-soft", "본문", 4.5),
    ("패딩 꼬리표", "padded-text", "padded-soft", "본문", 4.5),
    ("눌린 단추 글씨 (종이 / 잉크)", "paper", "ink", "본문", 4.5),
]


def luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))

    def f(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def mock_forecast(route):
    body = json.dumps({"current": {"temperature_2m": 26.0, "weather_code": 1}, "utc_offset_seconds": 32400})
    route.fulfill(status=200, content_type="application/json", body=body)


def main() -> int:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SITE))
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{PORT}"

    from playwright.sync_api import sync_playwright

    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = LIBS
    env["FONTCONFIG_FILE"] = FONTCONFIG
    measured = []
    mobile_facts = {}
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"], env=env)
        for path, label in ROUTES:
            row = {"path": path, "label": label, "overflow": {}}
            for w in WIDTHS:
                ctx = b.new_context(viewport={"width": w, "height": 900 if w > 500 else 844}, device_scale_factor=1)
                page = ctx.new_page()
                page.route("**/api.open-meteo.com/**", mock_forecast)
                page.goto(base + path, wait_until="networkidle", timeout=30000)
                page.wait_for_timeout(300)
                ov = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
                row["overflow"][str(w)] = int(ov)
                if path == "/" and w == 390:
                    mobile_facts = page.evaluate(
                        """() => {
                          const head = document.querySelector('.chead');
                          const crow = document.querySelector('.crow');
                          const main = document.querySelector('main');
                          const cs = getComputedStyle(crow);
                          return {
                            chead_display: getComputedStyle(head).display,
                            crow_columns: cs.gridTemplateColumns,
                            crow_areas: cs.gridTemplateAreas,
                            body_font: getComputedStyle(document.body).fontSize,
                            main_padding: getComputedStyle(main).paddingLeft,
                            crow_width: Math.round(crow.getBoundingClientRect().width),
                          };
                        }"""
                    )
                if path == "/" and w == 1440:
                    mobile_facts["desktop"] = page.evaluate(
                        """() => {
                          const main = document.querySelector('main');
                          const crow = document.querySelector('.crow');
                          return {
                            main_width: Math.round(main.getBoundingClientRect().width),
                            main_padding: getComputedStyle(main).paddingLeft,
                            crow_columns: getComputedStyle(crow).gridTemplateColumns,
                            body_font: getComputedStyle(document.body).fontSize,
                          };
                        }"""
                    )
                ctx.close()
            measured.append(row)
        b.close()
    httpd.shutdown()

    fonts = [{"file": fp.name, "bytes": fp.stat().st_size} for fp in sorted((SITE / "assets" / "fonts").glob("*.woff2"))]
    home_html = (SITE / "index.html").stat().st_size
    css = (SITE / "assets" / "style.css").stat().st_size
    js_files = ["app.js", "live.js", "watch.js"]
    js = sum((SITE / "assets" / f).stat().st_size for f in js_files if (SITE / "assets" / f).exists())

    contrast_rows = []
    for label, fg, bg, use, minimum in CONTRAST_PAIRS:
        ratio = round(contrast(PALETTE[fg], PALETTE[bg]), 2)
        contrast_rows.append({"label": label, "fg": PALETTE[fg], "bg": PALETTE[bg], "use": use, "min": minimum,
                              "ratio": ratio, "pass": ratio >= minimum})

    data = {
        "measured_at": time.strftime("%Y-%m-%d"),
        "browser": "Chromium (Playwright, headless)",
        "widths": WIDTHS,
        "routes": measured,
        "fonts": fonts,
        "home_weight": {"html": home_html, "css": css, "js": js},
        "contrast": contrast_rows,
        "mobile": mobile_facts,
    }
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", OUT)
    for r in measured:
        print(r["path"], r["overflow"])
    print("fonts", fonts)
    print("contrast min", min(c["ratio"] for c in contrast_rows), "all pass:", all(c["pass"] for c in contrast_rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
