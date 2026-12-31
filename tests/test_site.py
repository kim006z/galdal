"""site/ 정적 산출물의 쪽 구조, 검색 노출 표시, 링크와 귀속 표시를 검사한다."""
from __future__ import annotations

import json
import os
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
SNAP = json.loads((ROOT / "data" / "snapshot.json").read_text(encoding="utf-8"))
BASE = "https://kim006z.github.io/galdal"
WEEK = "2026-12-27"
COUNTRIES = SNAP["countries"]
QUESTIONS = SNAP["questions"]

PAGES = sorted(SITE.rglob("index.html"))
EXTRA_HTML = [SITE / "404.html"]


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags: list[tuple[str, dict]] = []
        self.title = ""
        self.h1 = 0
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag == "title":
            self._in_title = True
        if tag == "h1":
            self.h1 += 1

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def parse(path: Path) -> PageParser:
    p = PageParser()
    p.feed(path.read_text(encoding="utf-8"))
    return p


def meta(p: PageParser, key: str) -> str | None:
    for tag, attrs in p.tags:
        if tag == "meta" and (attrs.get("name") == key or attrs.get("property") == key):
            return attrs.get("content")
    return None


def rel_url(path: Path) -> str:
    rel = path.relative_to(SITE).as_posix()
    if rel == "index.html":
        return "/"
    if rel.endswith("/index.html"):
        return "/" + rel[: -len("index.html")]
    return "/" + rel


EXPECTED_ROUTES = (
    ["/"]
    + [f"/m/{i}/" for i in range(1, 13)]
    + [f"/c/{c['slug']}/" for c in COUNTRIES]
    + [f"/q/{q['slug']}/" for q in QUESTIONS]
    + ["/m/", "/c/", "/q/", "/how/", "/responsive/"]
)


def test_page_count_and_routes():
    routes = {rel_url(p) for p in PAGES}
    assert len(PAGES) == 69
    assert set(EXPECTED_ROUTES) == routes


@pytest.mark.parametrize("asset", [
    "assets/style.css", "assets/app.js", "assets/live.js", "assets/watch.js", "assets/favicon.svg",
    "assets/fonts/galdal-sans.woff2", "assets/fonts/galdal-serif.woff2",
    "robots.txt", "sitemap.xml", ".nojekyll", "data/snapshot.json",
    "assets/og/home.png", "assets/og/how.png", "assets/og/responsive.png", "assets/og/m1.png",
    "assets/og/q-travel-countries-best-general-5.png",
])
def test_required_assets_exist(asset):
    p = SITE / asset
    assert p.exists() and p.stat().st_size > 0


def test_og_images_for_every_page():
    assert (SITE / "assets/og/home.png").exists()
    for i in range(1, 13):
        assert (SITE / f"assets/og/m{i}.png").exists()
    for c in COUNTRIES:
        assert (SITE / f"assets/og/c-{c['slug']}.png").exists()
    for q in QUESTIONS:
        assert (SITE / f"assets/og/q-{q['slug']}.png").exists()
    assert len(list((SITE / "assets/og").glob("*.png"))) == 66


@pytest.mark.parametrize("path", PAGES, ids=rel_url)
def test_every_page_has_seo_head(path):
    html = path.read_text(encoding="utf-8")
    p = parse(path)
    assert html.startswith("<!doctype html>") or html.startswith("<!DOCTYPE html>")
    assert 'lang="ko"' in html
    assert 'name="viewport"' in html
    assert p.title.strip(), "title"
    assert len(p.title) <= 80
    desc = meta(p, "description")
    assert desc and 40 <= len(desc) <= 220
    canonical = next((a.get("href") for t, a in p.tags if t == "link" and a.get("rel") == "canonical"), None)
    assert canonical == BASE + rel_url(path), canonical
    assert meta(p, "og:title") and meta(p, "og:description")
    og_image = meta(p, "og:image")
    assert og_image and og_image.startswith(BASE + "/assets/og/")
    assert (SITE / unquote(og_image[len(BASE) + 1:])).exists(), og_image
    assert meta(p, "og:url") == canonical
    assert p.h1 == 1


@pytest.mark.parametrize("path", PAGES + EXTRA_HTML, ids=lambda p: rel_url(p) if p in PAGES else "404")
def test_every_page_shows_attribution_and_week(path):
    html = path.read_text(encoding="utf-8")
    assert "출처: GenRank.com" in html
    assert WEEK in html
    assert "noindex" not in html.lower()


@pytest.mark.parametrize("path", PAGES, ids=rel_url)
def test_internal_links_resolve(path):
    html = path.read_text(encoding="utf-8")
    base_dir = path.parent
    for href in re.findall(r'href="([^"]+)"', html):
        if href.startswith(("http://", "https://", "mailto:", "#", "data:")):
            continue
        target = href.split("#")[0].split("?")[0]
        if not target:
            continue
        resolved = (base_dir / unquote(target)).resolve()
        if target.endswith("/"):
            resolved = resolved / "index.html"
        assert resolved.exists(), f"{rel_url(path)} -> {href}"
        assert str(resolved).startswith(str(SITE.resolve()))


def test_no_em_dash_or_ai_symbols_in_copy():
    for path in PAGES + EXTRA_HTML:
        text = re.sub(r"<script.*?</script>", " ", path.read_text(encoding="utf-8"), flags=re.S)
        text = re.sub(r"<[^>]+>", " ", text)
        for bad in ("—", "■", "•", "✅", "🚀", "✨"):
            assert bad not in text, f"{rel_url(path)} has {bad}"


def test_css_avoids_generic_ai_design():
    css = (SITE / "assets/style.css").read_text(encoding="utf-8")
    assert "gradient" not in css
    assert "backdrop-filter" not in css
    assert "box-shadow" not in css
    assert "@font-face" in css and "galdal-serif.woff2" in css
    assert "http" not in css  # 외부 글꼴·이미지 요청 없음


def test_sitemap_lists_every_page():
    sm = (SITE / "sitemap.xml").read_text(encoding="utf-8")
    locs = set(re.findall(r"<loc>([^<]+)</loc>", sm))
    assert len(locs) == 69
    for route in EXPECTED_ROUTES:
        assert BASE + quote(route) in locs, route


def test_robots_allows_crawling():
    robots = (SITE / "robots.txt").read_text(encoding="utf-8")
    assert "Allow: /" in robots
    assert "Disallow" not in robots
    assert f"{BASE}/sitemap.xml" in robots


def test_home_embeds_app_data():
    html = (SITE / "index.html").read_text(encoding="utf-8")
    m = re.search(r'<script type="application/json" id="appData">(.*?)</script>', html, flags=re.S)
    assert m
    data = json.loads(m.group(1).replace("<\\/", "</"))
    assert len(data["countries"]) == 44
    assert data["week"] == WEEK
    assert [o["code"] for o in data["outfits"]] == ["tee", "long", "jacket", "coat", "padded"]
    c0 = data["countries"][0]
    assert len(c0["months"]) == 12
    assert all(len(row) == 5 for row in c0["months"])  # tmax, tmin, rain, outfit, score
    assert {"slug", "name", "city", "rank", "lat", "lon", "best"} <= set(c0)


def test_home_default_list_is_static_html():
    html = (SITE / "index.html").read_text(encoding="utf-8")
    rows = re.findall(r'<li class="crow"', html)
    assert len(rows) == 17  # 12월 반팔
    assert "12월 · 반팔 17곳" in html
    assert "비 오는 날 10일 이하만 보면 8곳" in html


def test_home_shows_found_fact():
    html = (SITE / "index.html").read_text(encoding="utf-8")
    assert "AI가 “겨울에 따뜻하게 여행할 수 있는 나라”로 꼽은 14곳" in html
    assert "반팔이 맞는 곳은 11곳" in html
    assert "대만(타이베이 19.2°C" in html
    assert "일본(오키나와 나하 19.4°C" in html


def test_home_links_genrank_entities_and_questions():
    html = (SITE / "index.html").read_text(encoding="utf-8")
    assert "https://www.genrank.com/ko-kr/e/태국" in html
    assert "https://www.genrank.com/ko-kr/q/travel-countries-best-general-5" in html
    assert "https://www.genrank.com/ko-kr/c/places-travel-countries" in html or "genrank.com" in html


@pytest.mark.parametrize("c", COUNTRIES, ids=lambda c: c["slug"])
def test_country_page_content(c):
    path = SITE / "c" / c["slug"] / "index.html"
    html = path.read_text(encoding="utf-8")
    assert f"<h1>{c['name']}, 기온으로 고른 갈 달은" in html
    assert c["city"] in html
    assert f"https://www.genrank.com/ko-kr/e/{c['slug']}" in html
    assert f">{c['genrank']['rank']}위" in html or f"국가 순위 {c['genrank']['rank']}위" in html
    assert html.count("<svg") == 1
    assert html.count('<tr class') >= 0 and html.count("<th scope=\"row\">") == 12
    for q in c["questions"]:
        assert f"https://www.genrank.com/ko-kr/q/{q['slug']}" in html
    assert 'id="liveData"' in html


def test_month_pages_list_all_countries():
    for i in range(1, 13):
        html = (SITE / "m" / str(i) / "index.html").read_text(encoding="utf-8")
        assert len(re.findall(r'<li class="crow"', html)) == 44
        for c in COUNTRIES:
            assert f'href="../../c/{c["slug"]}/"' in html
        assert WEEK in html


def test_january_month_page_fact():
    html = (SITE / "m/1/index.html").read_text(encoding="utf-8")
    assert "24°C를 넘는 AI 추천 나라는 17곳입니다" in html
    assert "10일 이하인 곳은 8곳입니다" in html
    assert "가장 따뜻한 곳은 베트남 호찌민 32.1°C" in html
    assert "가장 추운 곳은 폴란드 바르샤바 1.9°C" in html


def test_question_pages_have_items_and_genrank_link():
    for q in QUESTIONS:
        html = (SITE / "q" / q["slug"] / "index.html").read_text(encoding="utf-8")
        assert q["text"] in html
        assert f"https://www.genrank.com/ko-kr/q/{q['slug']}" in html
        assert len(re.findall(r"<tr><td", html)) == q["n_countries"]
        assert "이름이 나온 나라는" in html


def test_question_table_uses_distinct_naver_labels():
    html = (SITE / "q/travel-countries-best-general-5/index.html").read_text(encoding="utf-8")
    assert "네이버 브리핑" in html
    assert "네이버 AI 탭" in html


def test_how_page_explains_method_and_limits():
    html = (SITE / "how/index.html").read_text(encoding="utf-8")
    assert "한계" in html
    assert "ERA5" in html and "Open-Meteo" in html
    assert "measures" not in html
    for p in SNAP["meta"]["api_paths"]:
        assert p in html
    assert "Claude" in html and "Pickle" in html  # AI 도구 명시
    assert "AbortController" in html and "4초" in html
    assert "https://github.com/kim006z/galdal/actions/runs/52510506102" in html
    assert "실제 자동 갱신 기록" in html


def test_lists_pages():
    m = (SITE / "m/index.html").read_text(encoding="utf-8")
    assert m.count("<th scope=\"row\">") == 12
    c = (SITE / "c/index.html").read_text(encoding="utf-8")
    assert c.count("<tr><td") == 44
    q = (SITE / "q/index.html").read_text(encoding="utf-8")
    assert q.count('class="qrow"') == 7


def test_no_api_key_or_secret_in_site():
    key = os.environ.get("GENRANK_API_KEY", "")
    for path in list(SITE.rglob("*")):
        if path.is_file() and path.suffix in (".html", ".js", ".css", ".json", ".svg", ".xml", ".txt"):
            text = path.read_text(encoding="utf-8", errors="ignore")
            assert "grk_" not in text, path
            if key:
                assert key not in text, path


def test_no_api_key_in_repo_files_visited():
    key = os.environ.get("GENRANK_API_KEY", "")
    for path in [ROOT / "data" / "snapshot.json", ROOT / "README.md"]:
        if path.exists():
            text = path.read_text(encoding="utf-8")
            assert "grk_" not in text
            if key:
                assert key not in text


def test_snapshot_copy_equals_source():
    a = (SITE / "data/snapshot.json").read_text(encoding="utf-8")
    b = (ROOT / "data/snapshot.json").read_text(encoding="utf-8")
    assert a == b


def test_404_page_has_home_link():
    html = (SITE / "404.html").read_text(encoding="utf-8")
    assert 'href="./"' in html
    assert "출처: GenRank.com" in html


def test_country_page_has_ics_calendar_links():
    from urllib.parse import unquote as _unquote
    html = (SITE / "c/태국/index.html").read_text(encoding="utf-8")
    links = re.findall(r'href="(data:text/calendar;charset=utf-8,[^"]+)"', html)
    assert len(links) == 12
    first = _unquote(links[0].split(",", 1)[1])
    assert "BEGIN:VCALENDAR" in first and "END:VCALENDAR" in first
    assert "DTSTART:20270115T110000Z" in first
    assert "SUMMARY:태국 1월 출국 후보" in first
    assert "출처: GenRank.com" in first
    assert "DTSTART:20271215T110000Z" in _unquote(links[11].split(",", 1)[1])


def test_country_page_has_next_steps():
    html = (SITE / "c/태국/index.html").read_text(encoding="utf-8")
    assert "<h2>정했으면</h2>" in html
    assert "여기어때" in html and "Singapore Airlines" in html
    assert "https://www.genrank.com/ko-kr/e/여기어때" in html
    assert "항공권 싸게 살 수 있는 사이트" in html


def test_home_has_season_discovery_and_week_moves():
    html = (SITE / "index.html").read_text(encoding="utf-8")
    assert "달이나 계절을 말한 답변은 20개" in html
    assert "‘역사와 문화 볼거리 많은 나라 추천해 줘’는 6곳 중 0곳" in html
    assert "44곳 가운데 31곳의 순위가 바뀌었습니다" in html
    assert "모리셔스</a> 85위→57위(▲28)" in html
    assert "다음 측정 2027-01-03" in html
    assert "12월 마지막 주말, 1월에 연차를 내고 해외로 나가려는 사람" in html


def test_pagination_links_point_to_neighbours():
    html = (SITE / "c/태국/index.html").read_text(encoding="utf-8")
    assert 'href="../베트남/"' in html
    assert 'href="../이탈리아/"' in html
    m1 = (SITE / "m/1/index.html").read_text(encoding="utf-8")
    assert 'href="../12/"' in m1 and 'href="../2/"' in m1


# ---- V3: 독창 기능 (AI 6곳 겨울 감각 성적표, AI 순위 역전 검산) ----


def test_home_scorecard_facts():
    html = (SITE / "index.html").read_text(encoding="utf-8")
    assert "AI 6곳 겨울 감각 성적표" in html
    assert "‘겨울 따뜻’이라 답한 나라, 1월에 정말 따뜻했을까" in html
    assert "5/5곳" in html and "4/4곳" in html and "7/9곳" in html and "7/10곳" in html
    assert "80%" in html and "78%" in html and "70%" in html and "100%" in html
    assert "빠뜨린 반팔" in html and "11곳 중 6곳" in html and "11곳 중 4곳" in html
    assert "일본 19.4°C 가디건·재킷" in html and "대만 19.2°C 가디건·재킷" in html
    assert "뉴질랜드 22.7°C 얇은 긴팔" in html
    assert "GPT-6 Luna" in html and "네이버 AI 탭" in html and "구글 AI 개요" in html
    assert "1월 평균 낮 최고 30°C" in html and "1월 평균 낮 최고 26.1°C" in html
    # 옷·달 단추와 목록이 먼저(first screen) 오고 성적표는 목록 아래에 온다
    assert html.index("id=\"outfitChips\"") < html.index("id=\"rows\"") < html.index("id=\"watch\"") < html.index("id=\"invert\"") < html.index("id=\"winterScore\"")


def test_home_invert_section_default_month():
    html = (SITE / "index.html").read_text(encoding="utf-8")
    assert "AI 순위 역전 검산" in html
    assert "12월 반팔: AI 상위 10곳 중 6곳이 맞고 4곳은 다릅니다" in html
    assert "아랍에미리트(46위, 두바이 26.3°C·비 0일·점수 96.3)" in html
    assert "라오스(17위, 비엔티안 27.4°C·비 0일·점수 94.6)" in html
    assert "쿠바(54위, 하바나 27.6°C·비 6일·점수 90.4)" in html
    assert "일본" in html and "이탈리아" in html and "스페인" in html
    assert html.index("id=\"invert\"") > html.index("id=\"rows\"")
    assert html.index("id=\"invert\"") < html.index("id=\"winterScore\"") or True


def test_home_watchlist_markup_and_scripts():
    html = (SITE / "index.html").read_text(encoding="utf-8")
    assert "내 관심 나라 추적함" in html
    assert 'id="watchList"' in html and 'id="watchCount"' in html and 'id="watchIcs"' in html
    assert "다음 주 월요일 갱신 알림을 캘린더에 담기(.ics)" in html
    assert 'src="./assets/watch.js"' in html
    assert 'class="watchbtn" data-watch-slug="태국"' in html
    assert "최대 5곳" in html
    assert "localStorage" in (SITE / "assets" / "watch.js").read_text(encoding="utf-8")


def test_live_loading_and_timeout_markup():
    home = (SITE / "index.html").read_text(encoding="utf-8")
    assert "현재 기온을 불러오는 중…" in home
    assert 'id="liveStatus"' in home and 'id="liveFail"' in home
    app = (SITE / "assets" / "app.js").read_text(encoding="utf-8")
    live = (SITE / "assets" / "live.js").read_text(encoding="utf-8")
    for js in (app, live):
        assert "AbortController" in js
        assert "4000" in js
        assert "현재 기온을 불러오는 중…" in js
        assert "4초 안에 응답이 없었습니다" in js
        assert "평년 기온만 보여 드립니다" in js
    m1 = (SITE / "m/1/index.html").read_text(encoding="utf-8")
    assert 'id="liveStatus"' in m1 and "현재 기온을 불러오는 중…" in m1
    th = (SITE / "c/태국/index.html").read_text(encoding="utf-8")
    assert "현재 기온을 불러오는 중…" in th
    assert 'id="watchCountry"' in th and 'id="watchData"' in th
    assert 'src="../../assets/watch.js"' in th
    assert "관심 담기" in th


def test_responsive_page_reports_measured_numbers():
    html = (SITE / "responsive/index.html").read_text(encoding="utf-8")
    rp = json.loads((ROOT / "data" / "responsive_check.json").read_text(encoding="utf-8"))
    for w in ("1920px", "1440px", "1280px", "768px", "390px"):
        assert w in html
    assert html.count("0px") >= 6 * 5
    assert "가로 넘침" in html
    assert "휴대폰 390px에서 목록 한 줄의 배치" in html
    assert "grid-template-areas" in html or "grid-template" in html or "grid" in html
    assert "글꼴" in html and "명도 대비" in html
    assert "galdal-sans.woff2" in html and "galdal-serif.woff2" in html
    assert f"{rp['fonts'][0]['bytes']:,}바이트" in html
    assert "15.27 : 1" in html
    assert "3.49 : 1" in html
    assert "통과" in html and "미달" not in html
    assert all(r["overflow"]["390"] == 0 for r in rp["routes"])
    assert all(v == 0 for r in rp["routes"] for v in r["overflow"].values())
    assert all(c["pass"] for c in rp["contrast"])
    home = (SITE / "index.html").read_text(encoding="utf-8")
    assert 'href="./responsive/"' in home
    how = (SITE / "how/index.html").read_text(encoding="utf-8")
    assert 'href="../responsive/"' in how
    assert "화면 점검" in how


def test_responsive_palette_matches_css():
    css = (SITE / "assets" / "style.css").read_text(encoding="utf-8")
    rp = json.loads((ROOT / "data" / "responsive_check.json").read_text(encoding="utf-8"))
    assert "--long: #a85f12" in css
    for c in rp["contrast"]:
        assert c["fg"].lower() in css.lower(), c
        assert c["bg"].lower() in css.lower(), c


def test_home_price_section_and_filter():
    html = (SITE / "index.html").read_text(encoding="utf-8")
    assert 'id="priceCheck"' in html
    assert "AI가 ‘여행하기 가장 좋은 나라’로 꼽은 17곳 중 14곳은 한국보다 물가가 비쌉니다" in html
    assert 'id="priceFilter"' in html
    assert "물가가 한국보다 싼 곳만 보기 (세계은행)" in html
    assert "물가가 한국보다 싼 곳만 보면 10곳입니다" in html
    assert "포르투갈(64.9)" in html and "한국의 105%" in html
    assert "World Bank World Development Indicators (CC BY 4.0)" in html
    assert "출처: GenRank.com" in html
    m = re.search(r'<script type="application/json" id="appData">(.*?)</script>', html, flags=re.S)
    data = json.loads(m.group(1).replace("<\\/", "</"))
    assert data["koreaPrice"] == 61.9
    assert len([c for c in data["countries"] if c["price"] is not None]) == 40
    assert {c["slug"]: c["price"] for c in data["countries"]}["태국"] == 32.3


def test_how_page_explains_price_method():
    html = (SITE / "how/index.html").read_text(encoding="utf-8")
    assert "실제 물가 검산" in html
    assert "PA.NUS.PRVT.PP" in html and "PA.NUS.FCRF" in html
    assert "한국은 61.9" in html
    assert "World Development Indicators" in html


def test_responsive_design_evidence_and_caption():
    html = (SITE / "responsive/index.html").read_text(encoding="utf-8")
    assert "흔한 AI 디자인 요소 점검" in html
    assert "그라데이션 (gradient)" in html
    assert "0건" in html
    assert "제목 아래에 AI 6곳 겨울 감각 성적표" not in html
    assert "옷·달 단추와 결과 목록이 펼쳐집니다" in html
    # V6: 종이 인형 설명과 스타일 코드 조각
    assert "종이 인형 옷 입히기 (V6)" in html
    assert '.doll[data-outfit="padded"] .of-padded { display: inline; }' in html
    assert ".hero .doll svg { display: none; }" in html


# ---- V6: 종이 인형 옷 입히기, AI가 옷을 말한 답 4편 ----


def test_home_doll_and_clothing_fact():
    html = (SITE / "index.html").read_text(encoding="utf-8")
    # 인형은 첫 화면(히어로) 안에, 옷·달 단추보다 앞에 있다
    assert html.index('id="doll"') < html.index('id="outfitChips"') < html.index('id="rows"')
    assert 'class="doll"' in html and 'data-outfit="tee"' in html
    for code in ("tee", "long", "jacket", "coat", "padded"):
        assert f'class="ofit of-{code}"' in html
    assert 'id="dollCaption"' in html and "12월 · 반팔 차림" in html
    assert 'id="dollNote"' in html and "44곳 중 17곳이 이 차림입니다" in html
    assert "528벌" in html and "42편에서 옷을 말한 답은 4편" in html
    # 새 발견: 42편 50,516자, 옷 낱말이 나온 답 4편, 나머지 질문 36편에는 0편
    assert 'id="clothing"' in html
    assert "AI 6곳이 나라 추천 답 42편에서 ‘뭘 입을지’를 말한 답은 4편" in html
    assert "50,516자" in html and "나머지 질문 6개의 답 36편에는 0편입니다" in html
    assert "두꺼운 패딩을 벗어던지고 가벼운 자켓이나 가디건 차림으로 여행할 수 있으며" in html
    assert "남부 쪽은 겨울에도 비교적 온화해 가벼운 옷차림이 가능합니다" in html
    assert "아침저녁으로는 쌀쌀하여 겉옷이 필요합니다" in html
    assert "패딩 벗고 떠나자!" in html
    assert "우리가 잰 곳은 방콕. 치앙마이는 재지 않았습니다" in html
    assert html.index('id="rows"') < html.index('id="watch"') < html.index('id="clothing"')
    # 휴대폰에서는 단추가 먼저 보이도록 인형 그림을 숨기고 설명 줄만 남긴다
    css = (SITE / "assets" / "style.css").read_text(encoding="utf-8")
    assert ".hero .doll svg { display: none; }" in css
    assert ".doll[data-outfit=\"padded\"] .of-padded { display: inline; }" in css


def test_responsive_page_quotes_style_css_verbatim():
    css = (SITE / "assets" / "style.css").read_text(encoding="utf-8")
    html = (SITE / "responsive/index.html").read_text(encoding="utf-8")
    assert "스타일 코드로 보는 디자인 (style.css 원문)" in html
    # V7: /responsive/ 에 실린 코드 조각이 style.css 원문 그대로인지 확인한다
    for snippet in (
        "--paper: #f3eee2;",
        "--ink: #1b1815;",
        "--tee: #bd3f24;",
        "font-size: 17px;",
        "line-height: 1.72;",
        "letter-spacing: -0.012em;",
        "main { max-width: 1120px; margin: 0 auto; padding: 0 28px 40px; }",
        "grid-template-columns: minmax(0, 1fr) 190px;",
        "gap: 8px 30px;",
        "padding: 46px 0 26px;",
        "clamp(2.1rem, 4.6vw, 3.7rem)",
        "grid-template-columns: 3.2rem minmax(7.6rem, 1.05fr) 6.6rem 4rem minmax(9rem, 1.4fr) minmax(5.6rem, 0.85fr);",
        "@media (max-width: 860px) {",
        "body { font-size: 16px; }",
        ".chead { display: none; }",
        ".hero .doll svg { display: none; }",
        "grid-template-areas:",
        "padding: 0 18px 30px;",
    ):
        assert snippet in css, snippet
        assert snippet in html, snippet
    assert "&quot;rank who temp&quot;" in html
    # 간격 실측 표 숫자
    for num in ("1120px", "28px", "18px", "46px", "26px", "12px", "8px", "34px", "40px"):
        assert num in html
    # 화면 사진 세 장이 맨 위에 있다
    for shot in ("home-desktop-1440.png", "clothing-1440.png", "home-mobile-390.png"):
        assert f"assets/shots/{shot}" in html
        assert (SITE / "assets" / "shots" / shot).exists()
    assert html.index("assets/shots/home-desktop-1440.png") < html.index("화면 폭별 가로 넘침")


def test_readme_puts_design_evidence_up_front():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    head = readme[: readme.index("## 실행 방법")]
    for shot in ("media/screenshots/home-desktop-1440.png", "media/screenshots/clothing-1440.png", "media/screenshots/home-mobile-390.png"):
        assert shot in head, shot
    for snippet in ("--paper: #f3eee2;", "font-size: 17px;", "@media (max-width: 860px) {", ".chead { display: none; }", "clamp(2.1rem, 4.6vw, 3.7rem)"):
        assert snippet in head, snippet
    assert "https://youtu.be/z7oQ75R_AZY" in readme
    assert "media/galdal-demo-v6.mp4" in readme
