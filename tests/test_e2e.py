"""실제 브라우저(Playwright Chromium)로 site/ 를 열어 동작·오류·좁은 화면을 검사한다.

GALDAL_E2E=1 을 주었을 때만 돈다:  GALDAL_E2E=1 python3 -m pytest tests/test_e2e.py
"""
from __future__ import annotations

import functools
import http.server
import json
import os
import socketserver
import threading
from pathlib import Path
from urllib.parse import unquote

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
SNAP = json.loads((ROOT / "data" / "snapshot.json").read_text(encoding="utf-8"))
PORT = 8141
BASE = f"http://127.0.0.1:{PORT}"
LIBS = "/workspace/.local/chromium-libs"
FONTCONFIG = "/workspace/.config/fontconfig/fonts.conf"

pytestmark = pytest.mark.skipif(os.environ.get("GALDAL_E2E") != "1", reason="GALDAL_E2E=1 일 때만")


@pytest.fixture(scope="module")
def server():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SITE))
    socketserver.TCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), handler)
    httpd.daemon_threads = True
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield BASE
    httpd.shutdown()


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright

    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = LIBS
    env["FONTCONFIG_FILE"] = FONTCONFIG
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"], env=env)
        yield b
        b.close()


class Watch:
    def __init__(self, page):
        self.console_errors = []
        self.page_errors = []
        self.failed = []
        self.external = set()
        page.on("console", lambda m: self.console_errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: self.page_errors.append(str(e)))
        page.on("requestfailed", lambda r: self.failed.append(r.url))
        page.on("response", lambda r: self.failed.append(f"{r.status} {r.url}") if r.status >= 400 else None)
        page.on("request", lambda r: self.external.add(r.url) if not r.url.startswith(BASE) and not r.url.startswith("data:") else None)

    def clean(self):
        assert self.console_errors == []
        assert self.page_errors == []
        assert self.failed == []
        assert all("api.open-meteo.com" in u for u in self.external), self.external


def mock_forecast(route):
    """Open-Meteo 를 부르지 않고 같은 모양의 응답을 돌려준다 (요청한 좌표 수만큼)."""
    from urllib.parse import parse_qs, urlparse

    q = parse_qs(urlparse(route.request.url).query)
    n = len(q.get("latitude", [""])[0].split(","))
    body = [
        {"current": {"temperature_2m": 24.5 + (i % 5), "weather_code": [0, 1, 3, 61][i % 4]}, "utc_offset_seconds": 32400}
        for i in range(n)
    ]
    route.fulfill(status=200, content_type="application/json", body=json.dumps(body))


def open_page(browser, path, width=1440, height=900, block_weather=False, live=False):
    ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
    page = ctx.new_page()
    w = Watch(page)
    if block_weather:
        page.route("**/api.open-meteo.com/**", lambda route: route.abort())
    elif not live:
        page.route("**/api.open-meteo.com/**", mock_forecast)
    page.goto(BASE + path, wait_until="networkidle", timeout=30000)
    page.wait_for_timeout(500)
    return ctx, page, w


def test_home_loads_without_errors(browser, server):
    ctx, page, w = open_page(browser, "/")
    assert "갈 달" in page.title()
    assert "출처: GenRank.com" in page.content()
    w.clean()
    ctx.close()


def test_home_default_state_has_rows(browser, server):
    ctx, page, w = open_page(browser, "/")
    title = page.locator("#resultTitle").inner_text()
    assert "월 · 반팔" in title
    rows = page.locator("#rows li.crow").count()
    assert rows >= 12
    assert page.locator(".chead").first.is_visible()
    ctx.close()


def test_month_chip_changes_list(browser, server):
    ctx, page, w = open_page(browser, "/")
    page.locator('.mchip[data-month="1"]').click()
    page.wait_for_timeout(200)
    assert page.locator("#resultTitle").inner_text() == "1월 · 반팔 17곳"
    assert page.locator("#rows li.crow").count() == 17
    assert page.locator('.mchip[data-month="1"]').get_attribute("aria-pressed") == "true"
    ctx.close()


def test_dry_filter_narrows_to_eight(browser, server):
    ctx, page, w = open_page(browser, "/")
    page.locator('.mchip[data-month="1"]').click()
    page.locator("#dryFilter").check()
    page.wait_for_timeout(200)
    assert "비 오는 날 10일 이하" in page.locator("#resultTitle").inner_text()
    assert page.locator("#rows li.crow").count() == 8
    ctx.close()


def test_outfit_chip_changes_list(browser, server):
    ctx, page, w = open_page(browser, "/")
    page.locator('.mchip[data-month="1"]').click()
    page.locator('.chip[data-outfit="jacket"]').click()
    page.wait_for_timeout(200)
    assert page.locator("#resultTitle").inner_text() == "1월 · 가디건·재킷 6곳"
    assert page.locator("#rows li.crow").count() == 6
    names = page.locator("#rows .cname").all_inner_texts()
    assert "대만" in names and "일본" in names
    ctx.close()


def test_empty_result_shows_message(browser, server):
    ctx, page, w = open_page(browser, "/")
    page.locator('.mchip[data-month="7"]').click()
    page.locator('.chip[data-outfit="padded"]').click()
    page.wait_for_timeout(200)
    assert page.locator("#resultTitle").inner_text().endswith("0곳")
    assert page.locator("#rows .empty").count() == 1
    assert "없습니다" in page.locator("#rows .empty").inner_text()
    ctx.close()


def test_url_reflects_selection(browser, server):
    ctx, page, w = open_page(browser, "/")
    page.locator('.mchip[data-month="7"]').click()
    page.locator('.chip[data-outfit="coat"]').click()
    page.locator("#dryFilter").check()
    page.wait_for_timeout(200)
    url = unquote(page.url)
    assert "outfit=coat" in url and "month=7" in url and "dry=1" in url
    ctx.close()


def test_url_query_restores_state(browser, server):
    ctx, page, w = open_page(browser, "/?outfit=padded&month=1")
    assert page.locator("#resultTitle").inner_text() == "1월 · 패딩 7곳"
    assert page.locator('.chip[data-outfit="padded"]').get_attribute("aria-pressed") == "true"
    ctx.close()


def test_live_temperature_or_failure_note(browser, server):
    ctx, page, w = open_page(browser, "/", live=True)
    page.wait_for_timeout(4500)
    nows = page.locator("#rows .now").all_inner_texts()
    has_live = any(t.startswith("지금") for t in nows)
    fail_visible = page.locator("#liveFail").is_visible()
    assert has_live or fail_visible
    if has_live:
        row = page.locator("#rows li.crow").first
        assert row.locator(".now").inner_text().startswith("지금")
    ctx.close()


def test_live_temperature_with_mock_forecast(browser, server):
    ctx, page, w = open_page(browser, "/")
    page.wait_for_timeout(400)
    texts = page.locator("#rows .now").all_inner_texts()
    assert any(t.startswith("지금 ") for t in texts), texts[:3]
    assert page.locator("#liveFail").is_hidden()
    w.clean()
    ctx.close()


def test_weather_failure_is_announced(browser, server):
    ctx, page, w = open_page(browser, "/", block_weather=True)
    page.wait_for_timeout(1200)
    assert page.locator("#liveFail").is_visible()
    assert "불러오지 못해" in page.locator("#liveFail").inner_text()
    assert page.locator("#rows li.crow").count() >= 12  # 평년 목록은 그대로
    ctx.close()


def test_country_navigation_and_page(browser, server):
    ctx, page, w = open_page(browser, "/")
    page.locator('.mchip[data-month="1"]').click()
    first_name = page.locator("#rows .cname").first.inner_text()
    page.locator("#rows .cname").first.click()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(500)
    assert "/c/" in unquote(page.url)
    assert first_name in page.locator("h1").inner_text()
    assert page.locator("svg").count() == 1
    assert page.locator("table.mtable tbody tr").count() == 12
    assert "출처: GenRank.com" in page.content()
    ctx.close()


def test_month_page(browser, server):
    ctx, page, w = open_page(browser, "/m/1/")
    assert "1월에 갈 만한 나라" in page.locator("h1").inner_text()
    assert page.locator("li.crow").count() == 44
    assert "17곳" in page.locator(".lede").inner_text()
    w.clean()
    ctx.close()


def test_question_page(browser, server):
    ctx, page, w = open_page(browser, "/q/travel-countries-best-general-5/")
    assert "겨울에 따뜻하게" in page.locator("h1").inner_text()
    assert page.locator("table.qtable tbody tr").count() == 14
    assert "대만" in page.content()
    w.clean()
    ctx.close()


def test_how_page(browser, server):
    ctx, page, w = open_page(browser, "/how/")
    assert "무엇을, 어떻게 쟀나" in page.locator("h1").inner_text()
    assert "한계" in page.content()
    w.clean()
    ctx.close()


@pytest.mark.parametrize("path", ["/", "/m/1/", "/c/태국/", "/q/travel-countries-best-general-5/", "/how/", "/c/", "/m/", "/q/"])
def test_mobile_390_has_no_horizontal_overflow(browser, server, path):
    ctx, page, w = open_page(browser, path, width=390, height=844)
    overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    assert overflow <= 1, (path, overflow)
    w.clean()
    ctx.close()


@pytest.mark.parametrize("width", [1920, 1440, 1280])
def test_desktop_widths_have_no_overflow(browser, server, width):
    ctx, page, w = open_page(browser, "/", width=width, height=950)
    overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    assert overflow <= 1, (width, overflow)
    assert page.locator("#outfitChips").is_visible()
    w.clean()
    ctx.close()


def test_mobile_controls_work(browser, server):
    ctx, page, w = open_page(browser, "/", width=390, height=844)
    page.locator('.mchip[data-month="1"]').click()
    page.locator('.chip[data-outfit="jacket"]').click()
    page.wait_for_timeout(200)
    assert page.locator("#rows li.crow").count() == 6
    ctx.close()


def test_every_route_loads_without_console_errors(browser, server):
    paths = ["/m/", "/c/", "/q/", "/m/7/", "/c/일본/", "/c/스페인/"]
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    page.route("**/api.open-meteo.com/**", mock_forecast)
    w = Watch(page)
    for path in paths:
        resp = page.goto(BASE + path, wait_until="networkidle")
        assert resp.status == 200, path
        page.wait_for_timeout(250)
    assert w.page_errors == []
    assert w.console_errors == []
    ctx.close()


def test_unknown_url_returns_404(browser, server):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    resp = page.goto(BASE + "/c/브라질-없음/", wait_until="load")
    assert resp.status == 404
    # GitHub Pages 는 모르는 주소에 404.html 을 보여 준다. 파일 자체는 링크와 출처를 갖췄다.
    html = Path(SITE / "404.html").read_text(encoding="utf-8")
    assert "출처: GenRank.com" in html
    ctx.close()


def test_home_shows_week_moves_and_season_fact(browser, server):
    ctx, page, w = open_page(browser, "/")
    content = page.content()
    assert "31곳의 순위가 바뀌었습니다" in content
    assert "달이나 계절을 말한 답변은 20개" in content
    assert page.locator(".movebar").is_visible()
    assert page.locator("section.season table tbody tr").count() == 7
    assert page.locator("#rows .mv").count() >= 1
    ctx.close()


def test_country_has_calendar_links_and_next_steps(browser, server):
    ctx, page, w = open_page(browser, "/c/태국/")
    links = page.locator("table.mtable a.ics")
    assert links.count() == 12
    first = links.first
    assert first.get_attribute("download") == "galdal-2-1.ics"
    href = first.get_attribute("href")
    assert href.startswith("data:text/calendar")
    assert page.locator(".todo li").count() == 4
    assert "여기어때" in page.locator(".todo").inner_text()
    w.clean()
    ctx.close()


def test_calendar_link_downloads_ics(browser, server):
    ctx, page, w = open_page(browser, "/c/태국/")
    with page.expect_download() as dl:
        page.locator("table.mtable a.ics").first.click()
    d = dl.value
    assert d.suggested_filename.endswith(".ics")
    body = Path(d.path()).read_text(encoding="utf-8", errors="ignore")
    assert "BEGIN:VCALENDAR" in body and "태국 1월" in body
    ctx.close()


def test_fonts_and_assets_loaded(browser, server):
    ctx, page, w = open_page(browser, "/")
    fonts = page.evaluate("() => Array.from(document.fonts).map(f => f.family + ':' + f.status)")
    assert any("Galdal Serif" in f for f in fonts)
    assert any("Galdal Sans" in f for f in fonts)
    ctx.close()
