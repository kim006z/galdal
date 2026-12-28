#!/usr/bin/env python3
"""data/snapshot.json 으로 정적 사이트 site/ 를 만든다.

실행: python3 tools/build_site.py
"""
from __future__ import annotations

import html
import json
import sys
import time
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from countries import MONTHS, OUTFITS  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SNAP = ROOT / "data" / "snapshot.json"
SITE = ROOT / "site"
BASE_URL = "https://kim006z.github.io/galdal"

MONTH_NAMES = ["1월", "2월", "3월", "4월", "5월", "6월", "7월", "8월", "9월", "10월", "11월", "12월"]

OUTFIT_ORDER = ["tee", "long", "jacket", "coat", "padded"]
OUTFIT_NAME = {"tee": "반팔", "long": "얇은 긴팔", "jacket": "가디건·재킷", "coat": "코트", "padded": "패딩"}
OUTFIT_RANGE = {"tee": "24°C 이상", "long": "20~23°C", "jacket": "14~19°C", "coat": "5~13°C", "padded": "5°C 미만"}

WEEK_LINE = "측정 주 {week} · 출처: GenRank.com"


def e(s) -> str:
    return html.escape(str(s), quote=True)


def short_model(name: str) -> str:
    return {
        "GPT-6 Luna": "GPT-6",
        "네이버 AI 브리핑": "네이버 브리핑",
        "네이버 AI 탭": "네이버 AI 탭",
        "Claude Haiku 5.5": "Claude",
        "Gemini 3.5 Flash-Lite": "Gemini",
        "구글 AI 개요": "구글 AI 개요",
    }.get(name, name)


def fmt1(x: float) -> str:
    return f"{x:.1f}".rstrip("0").rstrip(".") if round(x, 1) != int(x) else str(int(x))


def deg(x: float) -> str:
    return f"{round(x):d}°"


def outfit_of(m: dict) -> str:
    return m["outfit"]


def best_question(c: dict) -> dict | None:
    if not c["questions"]:
        return None
    return sorted(c["questions"], key=lambda q: (-q["models_named"], q["best_rank"]))[0]


def why_text(c: dict) -> str:
    q = best_question(c)
    if not q:
        return "GenRank.com 질문에 이름이 나오지 않았습니다"
    if q["models_named"] == 6:
        models = "6곳 모두"
    else:
        models = f"{q['models_named']}곳"
    return f"{q['label']} {q['best_rank']}위, {models} 이름을 냄"


def nav(root: str, active: str = "") -> str:
    items = [("월별", f"{root}m/"), ("나라", f"{root}c/"), ("질문", f"{root}q/"), ("방법", f"{root}how/")]
    links = "".join(
        f'<a href="{href}"{" aria-current=\"page\"" if label == active else ""}>{label}</a>'
        for label, href in items
    )
    return (
        '<header class="masthead">'
        f'<a class="wordmark" href="{root}">갈 달</a>'
        '<p class="masthead-note">AI가 뽑은 나라, 기온으로 고른 갈 달</p>'
        f'<nav aria-label="차림표">{links}</nav>'
        "</header>"
    )


def footer(root: str, week: str) -> str:
    return (
        '<footer class="colophon">'
        f'<p><strong>출처: GenRank.com</strong> · 측정 주 {week} (일요일 시작 주, 한국 지수)</p>'
        '<p>기온과 비 오는 날은 2015~2024년 ERA5 재분석 평년값입니다(Open-Meteo, CC BY 4.0, ERA5 © Copernicus). '
        '옷차림은 기준 도시의 월 평균 낮 최고기온으로 정했습니다.</p>'
        f'<p><a href="{root}how/">만든 방법과 한계</a> · <a href="{root}">처음</a> · '
        '<a href="https://www.genrank.com/ko-kr/contest">GenRank.com 공모전 2027</a></p>'
        "</footer>"
    )


def head(title: str, desc: str, canonical: str, og: str, root: str) -> str:
    return (
        "<!doctype html>\n"
        f'<html lang="ko" data-root="{e(root)}">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{e(title)}</title>\n"
        f'<meta name="description" content="{e(desc)}">\n'
        f'<link rel="canonical" href="{e(canonical)}">\n'
        '<meta property="og:type" content="website">\n'
        f'<meta property="og:title" content="{e(title)}">\n'
        f'<meta property="og:description" content="{e(desc)}">\n'
        f'<meta property="og:image" content="{e(BASE_URL + og)}">\n'
        f'<meta property="og:url" content="{e(canonical)}">\n'
        '<meta property="og:site_name" content="갈 달">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        f'<link rel="icon" href="{root}assets/favicon.svg" type="image/svg+xml">\n'
        f'<link rel="stylesheet" href="{root}assets/style.css">\n'
        "</head>\n<body>\n"
    )


def row_html(c: dict, month: int, root: str, week: str) -> str:
    m = c["climate"]["months"][month - 1]
    q = best_question(c)
    qlink = (
        f'<a href="https://www.genrank.com/ko-kr/q/{e(q["slug"])}" rel="noopener">{e(q["label"])} {q["best_rank"]}위</a>'
        if q else "질문 없음"
    )
    named = "6곳 모두" if q and q["models_named"] == 6 else (f"{q['models_named']}곳" if q else "")
    prev = c["genrank"].get("previous_rank")
    mv = ""
    if prev is not None and prev != c["genrank"]["rank"]:
        d = prev - c["genrank"]["rank"]
        mv = f'<span class="mv {"up" if d > 0 else "down"}" title="지난주 {prev}위 → 이번 주 {c["genrank"]["rank"]}위">{"▲" if d > 0 else "▼"}{abs(d)}</span>'
    return (
        f'<li class="crow" data-slug="{e(c["slug"])}">'
        f'<span class="ai-rank"><a href="https://www.genrank.com/ko-kr/e/{e(c["slug"])}" rel="noopener" '
        f'title="GenRank.com 국가 순위 {c["genrank"]["rank"]}위 (측정 주 {week})">{c["genrank"]["rank"]}위</a>{mv}</span>'
        f'<span class="who"><a class="cname" href="{root}c/{e(c["slug"])}/">{e(c["name"])}</a>'
        f'<span class="city">{e(c["city"])}</span></span>'
        f'<span class="temp"><strong class="band-{m["outfit"]}">{deg(m["tmax"])}</strong>'
        f'<span class="tmin">밤 {deg(m["tmin"])}</span></span>'
        f'<span class="rain">비 {m["rain_days"]}일</span>'
        f'<span class="why">{qlink}{" · " + named if named else ""}</span>'
        f'<span class="now" aria-live="off"></span>'
        "</li>"
    )


def rows_html(countries: list[dict], month: int, root: str, week: str) -> str:
    return "".join(row_html(c, month, root, week) for c in countries)


# ---------------------------------------------------------------- 홈


def build_home(snap: dict) -> str:
    week = snap["meta"]["week_start"]
    open_month = 12  # 스냅샷을 만든 달(12월). 브라우저에서는 오늘이 있는 달로 바뀐다.
    countries = snap["countries"]
    c_u = "https://www.genrank.com/ko-kr/c/places-travel-countries"
    wc = snap["meta"]["week_changes"]

    def subset(outfit: str, month: int, dry: bool) -> list[dict]:
        out = [c for c in countries if c["climate"]["months"][month - 1]["outfit"] == outfit]
        if dry:
            out = [c for c in out if c["climate"]["months"][month - 1]["rain_days"] <= 10]
        return out

    default_list = subset("tee", open_month, False)
    n_tee = len(subset("tee", open_month, False))
    n_dry = len(subset("tee", open_month, True))

    chips_outfit = "".join(
        f'<button type="button" class="chip chip-{code}" data-outfit="{code}" aria-pressed="{"true" if code == "tee" else "false"}">'
        f'<span class="dot band-bg-{code}"></span>{e(OUTFIT_NAME[code])}<span class="chip-range">{e(OUTFIT_RANGE[code])}</span></button>'
        for code in OUTFIT_ORDER
    )
    chips_month = "".join(
        f'<button type="button" class="mchip" data-month="{i + 1}" aria-pressed="{"true" if i + 1 == open_month else "false"}">{e(MONTH_NAMES[i])}</button>'
        for i in range(12)
    )

    # 질문별 요약(7개)
    q_cards = "".join(
        f'<li><a class="qrow" href="q/{e(q["slug"])}/"><span class="qlabel">{e(q["label"])}</span>'
        f'<span class="qtext">{e(q["text"])}</span><span class="qcount">AI 답변에 이름이 나온 나라 {q["n_countries"]}곳</span></a></li>'
        for q in snap["questions"]
    )

    # 겨울 따뜻 질문 검산
    winter = next(q for q in snap["questions"] if q["slug"] == "travel-countries-best-general-5")
    by_slug = {c["slug"]: c for c in countries}
    tee_jan = [it for it in winter["items"] if by_slug[it["slug"]]["climate"]["months"][0]["outfit"] == "tee"]
    other_jan = [it for it in winter["items"] if it not in tee_jan]
    other_txt = ", ".join(
        f'{by_slug[it["slug"]]["name"]}({by_slug[it["slug"]]["city"]} {fmt1(by_slug[it["slug"]]["climate"]["months"][0]["tmax"])}°C, {by_slug[it["slug"]]["climate"]["months"][0]["outfit_name"]})'
        for it in other_jan
    )
    winter_rows = "".join(
        f'<tr><td class="num"><a href="https://www.genrank.com/ko-kr/e/{e(it["slug"])}" rel="noopener">{it["best_rank"]}위</a></td>'
        f'<td><a href="c/{e(it["slug"])}/">{e(by_slug[it["slug"]]["name"])}</a> <span class="muted">{e(by_slug[it["slug"]]["city"])}</span></td>'
        f'<td class="num">{it["models_named"]}곳</td>'
        f'<td class="num band-{by_slug[it["slug"]]["climate"]["months"][0]["outfit"]}">{fmt1(by_slug[it["slug"]]["climate"]["months"][0]["tmax"])}°C</td>'
        f'<td><span class="tagon band-soft-{by_slug[it["slug"]]["climate"]["months"][0]["outfit"]}">{e(by_slug[it["slug"]]["climate"]["months"][0]["outfit_name"])}</span></td></tr>'
        for it in winter["items"]
    )

    # AI 답변 원문의 시기 언급
    season_total = snap["meta"]["season_total"]
    season_rows = ""
    for q in snap["questions"]:
        it = q["items"][0]
        c = by_slug[it["slug"]]
        ms = c["climate"]["months"]
        worst = max(ms, key=lambda m: (m["rain_days"], -m["score"]))
        season_rows += (
            f'<tr><td><a href="https://www.genrank.com/ko-kr/q/{e(q["slug"])}" rel="noopener">{e(q["text"])}</a></td>'
            f'<td><a href="c/{e(c["slug"])}/">{e(c["name"])}</a> <span class="muted">{e(c["city"])}</span></td>'
            f'<td class="num">{q["season"]["mentioned"]}/6</td>'
            f'<td class="num">{ms[0]["rain_days"]}일</td>'
            f'<td class="num">{worst["month"]}월 {worst["rain_days"]}일 · {round(worst["tmax"])}°C</td></tr>'
        )

    # 12개월 표
    matrix_rows = []
    for c in countries:
        cells = "".join(
            f'<td class="mc band-soft-{m["outfit"]}" title="{e(c["name"])} {MONTH_NAMES[i]} 낮 {fmt1(m["tmax"])}°C, 밤 {fmt1(m["tmin"])}°C, 비 {m["rain_days"]}일, {e(m["outfit_name"])}">'
            f'<a href="c/{e(c["slug"])}/" tabindex="-1" aria-label="{e(c["name"])} {MONTH_NAMES[i]} {fmt1(m["tmax"])}도 {e(m["outfit_name"])}">{round(m["tmax"])}</a></td>'
            for i, m in enumerate(c["climate"]["months"])
        )
        matrix_rows.append(
            f'<tr><th scope="row" class="mrow"><a href="c/{e(c["slug"])}/">{e(c["name"])}</a>'
            f'<span class="mcity">{e(c["city"])} · <a href="https://www.genrank.com/ko-kr/e/{e(c["slug"])}" rel="noopener" tabindex="-1">AI {c["genrank"]["rank"]}위</a></span></th>{cells}</tr>'
        )
    matrix_head = "".join(f"<th scope=\"col\"><abbr>{i + 1}</abbr></th>" for i in range(12))

    booking = snap["booking"]
    booking_rows = "".join(
        f'<li><span class="brank">{it["rank"]}</span><a href="{e(it["url"])}" rel="noopener">{e(it["name"])}</a></li>'
        for it in booking["items"][:5]
    )
    airlines_rows = "".join(
        f'<li><span class="brank">{it["rank"]}</span><a href="{e(it["url"])}" rel="noopener">{e(it["name"])}</a></li>'
        for it in snap["airlines"]["items"][:5]
    )

    slim = {
        "week": week,
        "nextWeek": wc["next_week"],
        "buildMonth": open_month,
        "outfits": [{"code": c, "name": OUTFIT_NAME[c], "range": OUTFIT_RANGE[c]} for c in OUTFIT_ORDER],
        "countries": [
            {
                "slug": c["slug"], "name": c["name"], "city": c["city"],
                "rank": c["genrank"]["rank"], "prev": c["genrank"].get("previous_rank"), "lat": c["lat"], "lon": c["lon"],
                "months": [[m["tmax"], m["tmin"], m["rain_days"], m["outfit"]] for m in c["climate"]["months"]],
                "best": {"label": (best_question(c) or {}).get("label", ""), "rank": (best_question(c) or {}).get("best_rank", 0),
                         "named": (best_question(c) or {}).get("models_named", 0), "slug": (best_question(c) or {}).get("slug", "")},
            }
            for c in countries
        ],
    }

    wc = snap["meta"]["week_changes"]
    def move_link(m: dict) -> str:
        return (f'<a href="https://www.genrank.com/ko-kr/e/{e(m["slug"])}" rel="noopener">{e(m["name"])}</a> '
                f'{m["prev"]}위→{m["rank"]}위(▲{m["delta"]})')
    week_move_html = (
        '<p class="movebar">'
        f'지난 측정 주(2026-12-20)와 비교해 44곳 가운데 {wc["changed"]}곳의 순위가 바뀌었습니다. '
        f'많이 오른 곳은 {", ".join(move_link(m) for m in wc["risers"])}입니다. '
        '매주 일요일에 새로 측정하니, 주말마다 다시 열어 보세요. '
        f'<a href="{c_u}">국가 순위 77곳 전체</a></p>'
    )
    title = "갈 달 | AI가 뽑은 나라, 옷차림으로 고른 갈 달"
    desc = (
        f"GenRank.com에서 AI 6곳이 추천한 나라 44곳을 2015~2024년 실제 기온으로 맞춰 봤습니다. "
        f"측정 주 {week}. 옷차림과 달을 고르면 갈 수 있는 나라가 나옵니다. 출처: GenRank.com"
    )
    body = (
        nav("./")
        + '<main id="main">'
        + '<section class="hero">'
        + '<h1>AI가 뽑은 여행지,<br>옷차림으로 고른 갈 달</h1>'
        + '<p class="lede">12월 마지막 주말, 1월에 연차를 내고 해외로 나가려는 사람이 그 달에 뭘 입고 어디로 갈지 정할 때 여는 표입니다. '
          'GenRank.com에서 AI 6곳이 추천한 나라 44곳을 2015~2024년 실제 기온으로 맞췄습니다. 옷과 달을 고르면 갈 수 있는 나라가 나옵니다.</p>'
        + f'<p class="weekline">측정 주 {week} (일) · 다음 측정 {wc["next_week"]} (일) · <strong>출처: GenRank.com</strong></p>'
        + week_move_html
        + '<p class="newweek" id="newWeek" hidden></p>'
        + "</section>"
        + '<section class="picker" aria-label="옷과 달 고르기">'
        + '<div class="prow"><span class="plabel">입고 싶은 옷</span><div class="chips" id="outfitChips">' + chips_outfit + "</div></div>"
        + '<div class="prow"><span class="plabel">달</span><div class="chips mchips" id="monthChips">' + chips_month + "</div></div>"
        + '<div class="prow prow-dry"><label class="drybox"><input type="checkbox" id="dryFilter"> '
          '<span>비 오는 날이 10일 이하인 곳만 보기</span></label>'
          f'<span class="drynote">1월 반팔인 17곳 중 8곳이 비 오는 날 10일 이하입니다</span></div>'
        + "</section>"
        + '<section class="result" id="result" aria-live="polite">'
        + f'<h2 id="resultTitle">{open_month}월 · 반팔 {n_tee}곳</h2>'
        + f'<p class="resultnote" id="resultNote">낮 최고기온 평균이 24°C 이상인 나라입니다. 비 오는 날 10일 이하만 보면 {n_dry}곳입니다. '
          f'측정 주 {week} · 출처: GenRank.com</p>'
        + '<div class="chead" aria-hidden="true"><span>AI 순위</span><span>나라 · 기준 도시</span><span>낮 · 밤</span><span>비</span><span>AI가 부른 질문</span><span>지금</span></div>'
        + '<ol class="clist" id="rows">' + rows_html(default_list, open_month, "./", week) + "</ol>"
        + '<p class="livefail" id="liveFail" hidden>지금 기온을 불러오지 못해 평년 기온만 보여 드립니다.</p>'
        + '<p class="afterlist">마음에 드는 나라를 누르면 그 나라 쪽에서 ① 갈 달을 휴대폰 캘린더에 담기(.ics) ② GenRank.com이 뽑은 예약 플랫폼과 항공사로 이어집니다.</p>'
        + "</section>"
        + '<section class="found">'
        + f'<p class="kicker">이번 주 검산</p>'
        + f'<h2>AI가 “겨울에 따뜻하게 여행할 수 있는 나라”로 꼽은 14곳, 1월에 정말 따뜻할까</h2>'
        + f'<p class="found-lede">GenRank.com에서 이 질문에 AI 6곳의 답변이 이름을 낸 나라는 {winter["n_countries"]}곳입니다. '
          f'그중 1월 낮 최고기온 평균이 24°C를 넘어 반팔이 맞는 곳은 {len(tee_jan)}곳이고, '
          f'{len(other_jan)}곳은 19~23°C로 {e(other_txt)}입니다. '
          f'질문 원문과 답변은 <a href="https://www.genrank.com/ko-kr/q/{e(winter["slug"])}" rel="noopener">GenRank.com</a>, '
          f'<a href="q/{e(winter["slug"])}/">질문별 기온 표</a>에서 봅니다. 측정 주 {week}.</p>'
        + '<div class="tablewrap"><table class="qtable"><thead><tr><th>AI 순위</th><th>나라 · 기준 도시</th><th>이름 낸 AI</th><th>1월 낮 최고</th><th>1월 옷차림</th></tr></thead>'
        + f"<tbody>{winter_rows}</tbody></table></div>"
        + "</section>"
        + '<section class="season">'
        + '<p class="kicker">이번 주 발견</p>'
        + f'<h2>AI 6곳의 나라 답변 42개 중, 달이나 계절을 말한 답변은 {season_total["mentioned"]}개</h2>'
        + '<p class="found-lede">GenRank.com ‘국가’ 질문 7개에 AI 6곳이 쓴 답변 원문 42개를 읽었습니다. ‘1월’ ‘겨울’ ‘건기’ ‘우기’처럼 시기를 말한 답변은 '
          f'{season_total["mentioned"]}개({round(season_total["mentioned"] / season_total["total"] * 100)}%)였습니다. '
          '‘역사와 문화 볼거리 많은 나라 추천해 줘’는 6곳 중 0곳, ‘부모님 모시고 효도여행’은 2곳만 시기를 말했습니다. '
          '그래서 1위로 꼽힌 나라도 가는 달이 틀리면 비를 맞습니다. ‘신혼여행’ 1위 몰디브(말레)는 1월에 비 오는 날이 9일이지만 5월에는 25일이고, '
          '‘겨울 따뜻’ 1위 태국(방콕)은 1월 3일, 9월 27일입니다. 표의 ‘가장 비 오는 달’은 기준 도시의 2015~2024년 평년값입니다. '
          f'측정 주 {week} · <strong>출처: GenRank.com</strong></p>'
        + '<div class="tablewrap"><table class="qtable"><thead><tr><th>GenRank.com 질문</th><th>AI 1위 나라 · 기준 도시</th><th>시기 말한 AI</th><th>1월 비 오는 날</th><th>가장 비 오는 달</th></tr></thead>'
        + f"<tbody>{season_rows}</tbody></table></div>"
        + "</section>"
        + '<section class="matrix">'
        + '<p class="kicker">열두 달</p>'
        + '<h2>AI가 뽑은 나라 44곳, 열두 달 기온</h2>'
        + '<p class="matrix-lede">' + f'측정 주 {week} · 출처: GenRank.com. ' + '줄은 나라(GenRank.com 국가 순위 순), 칸은 1월부터 12월입니다. 칸 색은 그 달의 옷차림, 숫자는 2015~2024년 낮 최고기온 평균(°C)입니다. 나라 이름이나 칸을 누르면 그 나라의 갈 달로 갑니다.</p>'
        + '<div class="legend">' + "".join(
            f'<span class="lg"><span class="dot band-bg-{code}"></span>{e(OUTFIT_NAME[code])} {e(OUTFIT_RANGE[code])}</span>' for code in OUTFIT_ORDER
        ) + "</div>"
        + '<div class="tablewrap matrixwrap"><table class="almanac"><thead><tr><th class="corner">나라 · 기준 도시</th>' + matrix_head + "</tr></thead>"
        + f'<tbody>{"".join(matrix_rows)}</tbody></table></div>'
        + "</section>"
        + '<section class="questions">'
        + '<p class="kicker">어떤 질문에서 나왔나</p>'
        + '<h2>AI 6곳이 나라를 꼽은 질문 7개</h2>'
        + '<ol class="qlist">' + q_cards + "</ol>"
        + "</section>"
        + '<section class="next">'
        + '<p class="kicker">달을 정했으면</p>'
        + '<h2>예약할 곳과 항공사도 AI가 뽑았습니다</h2>'
        + '<div class="twocol"><div><h3>여행사 및 예약 플랫폼 <span class=\"muted\">GenRank.com · 측정 주 '
        + f'{booking["week_start"]}</span></h3><ol class="blist">{booking_rows}</ol>'
        + f'<p class="more"><a href="{e(booking["category"]["url"])}" rel="noopener">GenRank.com에서 순위 보기</a></p></div>'
        + '<div><h3>항공사 <span class="muted">GenRank.com · 측정 주 '
        + f'{snap["airlines"]["week_start"]}</span></h3><ol class="blist">{airlines_rows}</ol>'
        + f'<p class="more"><a href="{e(snap["airlines"]["category"]["url"])}" rel="noopener">GenRank.com에서 순위 보기</a></p></div></div>'
        + "</section>"
        + "</main>"
        + footer("./", week)
        + f'<script type="application/json" id="appData">{json.dumps(slim, ensure_ascii=False).replace("</", "<\\/")}</script>'
        + '<script src="./assets/app.js" defer></script>'
        + "\n</body>\n</html>\n"
    )
    return head(title, desc, BASE_URL + "/", "/assets/og/home.png", "./") + body


# ---------------------------------------------------------------- 월 페이지


def build_month(snap: dict, month: int) -> str:
    week = snap["meta"]["week_start"]
    countries = snap["countries"]
    groups = {code: [c for c in countries if c["climate"]["months"][month - 1]["outfit"] == code] for code in OUTFIT_ORDER}

    def rain_days(c: dict) -> int:
        return c["climate"]["months"][month - 1]["rain_days"]

    tee = groups["tee"]
    tee_dry = [c for c in tee if rain_days(c) <= 10]
    warmest = sorted(countries, key=lambda c: -c["climate"]["months"][month - 1]["tmax"])[:3]
    cold = sorted(countries, key=lambda c: c["climate"]["months"][month - 1]["tmax"])[:3]

    parts = [nav("../../", "월별")]
    parts.append('<main id="main">')
    parts.append('<article class="page">')
    parts.append(f'<p class="kicker">열두 달 · {MONTH_NAMES[month - 1]}</p>')
    parts.append(f"<h1>{MONTH_NAMES[month - 1]}에 갈 만한 나라, 옷차림으로 {len(countries)}곳</h1>")
    parts.append(
        f'<p class="lede">{MONTH_NAMES[month - 1]} 낮 최고기온 평균이 24°C를 넘는 AI 추천 나라는 {len(tee)}곳입니다. '
        f'그중 비 오는 날이 10일 이하인 곳은 {len(tee_dry)}곳입니다. '
        f'가장 따뜻한 곳은 {e(warmest[0]["name"])} {e(warmest[0]["city"])} {fmt1(warmest[0]["climate"]["months"][month - 1]["tmax"])}°C, '
        f'가장 추운 곳은 {e(cold[0]["name"])} {e(cold[0]["city"])} {fmt1(cold[0]["climate"]["months"][month - 1]["tmax"])}°C입니다. '
        f'측정 주 {week} · <strong>출처: GenRank.com</strong></p>'
    )
    parts.append(f'<p class="pager"><a href="../{12 if month == 1 else month - 1}/">← {MONTH_NAMES[(month - 2) % 12]}</a> <a href="../">열두 달</a> '
                 f'<a href="../{1 if month == 12 else month + 1}/">{MONTH_NAMES[month % 12]} →</a></p>')
    for code in OUTFIT_ORDER:
        lst = groups[code]
        if not lst:
            continue
        parts.append(f'<section class="group group-{code}">')
        parts.append(f'<h2><span class="dot band-bg-{code}"></span>{e(OUTFIT_NAME[code])} <span class="muted">{e(OUTFIT_RANGE[code])} · {len(lst)}곳</span></h2>')
        parts.append('<div class="chead" aria-hidden="true"><span>AI 순위</span><span>나라 · 기준 도시</span><span>낮 · 밤</span><span>비</span><span>AI가 부른 질문</span><span>지금</span></div>')
        parts.append('<ol class="clist">' + rows_html(lst, month, "../../", week) + "</ol>")
        parts.append("</section>")
    parts.append('<p class="backhome"><a href="../../">옷차림과 달을 직접 골라 보기</a></p>')
    parts.append("</article></main>")
    parts.append(footer("../../", week))
    parts.append(f'<script type="application/json" id="liveData">{json.dumps({c["slug"]: [c["lat"], c["lon"]] for c in countries}, ensure_ascii=False)}</script>')
    parts.append('<script src="../../assets/live.js" defer></script>')

    title = f"{MONTH_NAMES[month - 1]}에 갈 만한 나라 {len(tee)}곳, AI 추천을 기온으로 | 갈 달"
    desc = (f"{MONTH_NAMES[month - 1]} 낮 최고 24°C 이상인 AI 추천 나라 {len(tee)}곳, 비 오는 날 10일 이하 {len(tee_dry)}곳. "
            f"GenRank.com에서 AI 6곳이 추천한 나라 44곳을 2015~2024년 실제 기온으로 맞춰 본 표. 측정 주 {week}. 출처: GenRank.com")
    return head(title, desc, f"{BASE_URL}/m/{month}/", f"/assets/og/m{month}.png", "../../") + "".join(parts) + "\n</body>\n</html>\n"


# ---------------------------------------------------------------- 나라 페이지


def spark_svg(c: dict) -> str:
    months = c["climate"]["months"]
    good = set(c["good_months"])
    w, h = 720, 220
    top, bottom = 24, 170
    t_hi = max(m["tmax"] for m in months) + 3
    t_lo = min(m["tmin"] for m in months) - 3
    span = t_hi - t_lo
    step = w / 12
    bars = []
    for i, m in enumerate(months):
        x = i * step + 6
        bw = step - 12
        y_hi = bottom - (m["tmax"] - t_lo) / span * (bottom - top)
        y_lo = bottom - (m["tmin"] - t_lo) / span * (bottom - top)
        is_good = m["month"] in good
        bars.append(
            f'<g class="bar{" is-good" if is_good else ""}">'
            f'<rect x="{x:.1f}" y="{y_hi:.1f}" width="{bw:.1f}" height="{bottom - y_hi:.1f}" rx="3" class="fill-{m["outfit"]}"></rect>'
            f'<line x1="{x:.1f}" y1="{y_lo:.1f}" x2="{x + bw:.1f}" y2="{y_lo:.1f}" class="tminline"></line>'
            f'<text x="{x + bw / 2:.1f}" y="{bottom + 20}" text-anchor="middle" class="mlabel{" strong" if is_good else ""}">{m["month"]}</text>'
            f'<text x="{x + bw / 2:.1f}" y="{y_hi - 7:.1f}" text-anchor="middle" class="tlabel">{round(m["tmax"])}</text>'
            "</g>"
        )
    return (
        f'<figure class="chart"><svg viewBox="0 0 {w} {h}" role="img" aria-label="{e(c["name"])} 월별 낮 최고기온 막대와 밤 최저기온 표시">'
        f'<line x1="0" y1="{bottom}" x2="{w}" y2="{bottom}" class="baseline"></line>'
        + "".join(bars)
        + f'<text x="0" y="{h - 8}" class="chartnote">막대: 낮 최고기온 평균(°C) · 가로선: 밤 최저기온 평균 · 굵은 숫자: 기온으로 고른 달</text>'
        + "</svg></figure>"
    )


def ics_href(c: dict, m: dict, idx: int, week: str) -> tuple[str, str]:
    """그 달 15일 저녁 8시(한국 시간) 일정을 휴대폰 캘린더에 담는 .ics 링크."""
    tmax = round(m["tmax"])
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//galdal//KO//", "CALSCALE:GREGORIAN",
        "BEGIN:VEVENT",
        f"UID:galdal-{idx}-{m['month']}@kim006z.github.io",
        "DTSTAMP:20261228T000000Z",
        f"DTSTART:2027{m['month']:02d}15T110000Z",
        f"DTEND:2027{m['month']:02d}15T120000Z",
        f"SUMMARY:{c['name']} {m['month']}월 출국 후보 (낮 {tmax}도 {m['outfit_name']})",
        f"DESCRIPTION:갈 달 {BASE_URL}/c/{c['slug']}/ · 측정 주 {week} · 출처: GenRank.com",
        "END:VEVENT", "END:VCALENDAR", "",
    ]
    text = "\r\n".join(lines)
    fname = f"galdal-{idx}-{m['month']}.ics"
    return "data:text/calendar;charset=utf-8," + quote(text, safe=""), fname


def build_country(snap: dict, c: dict, idx: int) -> str:
    week = snap["meta"]["week_start"]
    countries = snap["countries"]
    months = c["climate"]["months"]
    good = c["good_months"]
    good_names = ", ".join(MONTH_NAMES[m - 1] for m in good)
    tee_months = [MONTH_NAMES[m["month"] - 1] for m in months if m["outfit"] == "tee"]
    tee_sentence = ("열두 달 모두 반팔이 맞습니다." if len(tee_months) == 12 else
                    ("반팔이 맞는 달은 없습니다." if not tee_months else f"반팔이 맞는 달은 {'·'.join(tee_months)}입니다."))

    q_rows = ""
    for q in sorted(c["questions"], key=lambda q: (q["best_rank"], -q["models_named"])):
        per = " · ".join(f"{name} {rank}위" for name, rank in q["per_model"].items())
        q_rows += (
            f'<li><div class="ql"><a href="../../q/{e(q["slug"])}/">{e(q["text"])}</a></div>'
            f'<div class="qm">{q["best_rank"]}위 · AI {q["models_named"]}곳이 이름을 냄 · <span class="pm">{e(per)}</span> '
            f'<a href="https://www.genrank.com/ko-kr/q/{e(q["slug"])}" rel="noopener">GenRank.com 질문</a></div></li>'
        )

    m_rows = ""
    for m in months:
        cls = " class=\"is-good\"" if m["month"] in good else ""
        href, fname = ics_href(c, m, idx, week)
        m_rows += (
            f"<tr{cls}><th scope=\"row\">{MONTH_NAMES[m['month'] - 1]}</th>"
            f'<td class="num">{fmt1(m["tmax"])}°C</td><td class="num">{fmt1(m["tmin"])}°C</td>'
            f'<td class="num">{m["rain_days"]}일</td>'
            f'<td><span class="tagon band-soft-{m["outfit"]}">{e(m["outfit_name"])}</span></td>'
            f'<td class="num muted">{fmt1(m["score"])}</td>'
            f'<td><a class="ics" href="{e(href)}" download="{e(fname)}" title="2027년 {m["month"]}월 15일 저녁 8시(한국 시간)로 휴대폰 캘린더에 담기">담기</a></td></tr>'
        )

    prev_c = countries[(idx - 1) % len(countries)]
    next_c = countries[(idx + 1) % len(countries)]
    parts = [nav("../../", "나라")]
    parts.append('<main id="main"><article class="page">')
    parts.append(f'<p class="kicker">나라 · GenRank.com 국가 순위 {c["genrank"]["rank"]}위</p>')
    parts.append(f"<h1>{e(c['name'])}, 기온으로 고른 갈 달은 {good_names}</h1>")
    parts.append(
        f'<p class="lede">기준 도시는 {e(c["city"])}({e(c["city_note"])})입니다. '
        f'1월 낮 최고 {fmt1(months[0]["tmax"])}°C, 7월 낮 최고 {fmt1(months[6]["tmax"])}°C이고, '
        f'{tee_sentence} '
        f'<span id="nowHere" class="now"></span>'
        f'측정 주 {week} · <strong>출처: GenRank.com</strong></p>'
    )
    parts.append(spark_svg(c))
    parts.append('<h2>열두 달 기온과 옷차림</h2>')
    parts.append('<div class="tablewrap"><table class="mtable"><thead><tr><th>달</th><th>낮 최고</th><th>밤 최저</th><th>비 오는 날</th><th>옷차림</th><th>갈 달 점수</th><th>캘린더</th></tr></thead>'
                 f"<tbody>{m_rows}</tbody></table></div>")
    parts.append('<p class="note">‘담기’를 누르면 그 달 15일 저녁 8시(한국 시간) ‘출국 후보’ 일정이 든 .ics 파일을 받아 휴대폰 캘린더에 넣을 수 있습니다.</p>')
    parts.append('<p class="note">갈 달 점수는 낮 최고 24°C 안팎일수록, 비 오는 날이 적을수록 높게 매긴 값입니다(100점 만점, 만든 방법 참고). 굵은 줄이 상위 세 달입니다. '
                 '기온은 2015~2024년 ERA5 재분석 평년값입니다.</p>')
    booking = snap["booking"]; airlines = snap["airlines"]
    bk = ", ".join(f'<a href="{e(it["url"])}" rel="noopener">{e(it["name"])}</a>' for it in booking["items"][:3])
    al = ", ".join(f'<a href="{e(it["url"])}" rel="noopener">{e(it["name"])}</a>' for it in airlines["items"][:3])
    bq = " · ".join(f'<a href="{e(q["url"])}" rel="noopener">{e(q["text"])}</a>' for q in booking["questions"][:2])
    parts.append('<h2>정했으면</h2>')
    parts.append('<ol class="todo">'
                 f'<li>위 표에서 달을 고르고 ‘담기’를 눌러 휴대폰 캘린더에 넣으세요.</li>'
                 f'<li>예약: GenRank.com이 뽑은 여행사·예약 플랫폼 1~3위는 {bk}입니다. (측정 주 {booking["week_start"]}, 출처: GenRank.com)</li>'
                 f'<li>항공: GenRank.com이 뽑은 항공사 1~3위는 {al}입니다. (측정 주 {airlines["week_start"]}, 출처: GenRank.com)</li>'
                 f'<li>예약 질문 원문: {bq} (GenRank.com)</li>'
                 '</ol>')
    parts.append('<h2>AI 6곳이 이 나라를 부른 질문</h2>')
    parts.append(f'<ol class="qevi">{q_rows}</ol>')
    parts.append(f'<p class="note">질문별 순위와 이름을 낸 AI 수는 GenRank.com 측정 주 {week} 기준입니다. 출처: GenRank.com</p>')
    parts.append(
        f'<p class="more"><a href="{e(c["genrank"]["url"])}" rel="noopener">GenRank.com에서 {e(c["name"])} 페이지 보기</a> · '
        f'<a href="https://www.genrank.com/ko-kr/c/places-travel-countries" rel="noopener">국가 순위 77곳 보기</a> '
        f'(측정 주 {week}, {c["genrank"]["rank"]}위, 이전 주 {c["genrank"]["previous_rank"] if c["genrank"]["previous_rank"] else "없음"})</p>'
    )
    parts.append(f'<p class="pager"><a href="../{e(prev_c["slug"])}/">← {e(prev_c["name"])}</a> <a href="../">나라 전체</a> '
                 f'<a href="../{e(next_c["slug"])}/">{e(next_c["name"])} →</a></p>')
    parts.append("</article></main>")
    parts.append(footer("../../", week))
    parts.append(f'<script type="application/json" id="liveData">{json.dumps({c["slug"]: [c["lat"], c["lon"]]}, ensure_ascii=False)}</script>')
    parts.append('<script src="../../assets/live.js" defer></script>')

    title = f"{c['name']}: AI가 뽑은 나라, 기온으로 본 갈 달 | 갈 달"
    desc = (f"{c['name']}({c['city']})의 1월~12월 낮 최고기온과 옷차림. 기온으로 고른 갈 달은 {good_names}. "
            f"GenRank.com 국가 순위 {c['genrank']['rank']}위(측정 주 {week}), AI 6곳이 부른 질문 {len(c['questions'])}개. 출처: GenRank.com")
    return head(title, desc, f"{BASE_URL}/c/{c['slug']}/", f"/assets/og/c-{c['slug']}.png", "../../") + "".join(parts) + "\n</body>\n</html>\n"


# ---------------------------------------------------------------- 질문 페이지


def build_question(snap: dict, q: dict) -> str:
    week = q.get("week_start") or snap["meta"]["week_start"]
    by_slug = {c["slug"]: c for c in snap["countries"]}
    rows = ""
    for it in q["items"]:
        c = by_slug[it["slug"]]
        jan = c["climate"]["months"][0]
        per = " · ".join(f"{short_model(name)} {rank}위" for name, rank in it["per_model"].items())
        rows += (
            f'<tr><td class="num"><a href="https://www.genrank.com/ko-kr/e/{e(c["slug"])}" rel="noopener"><strong>{it["best_rank"]}위</strong></a></td>'
            f'<td><a href="../../c/{e(c["slug"])}/">{e(c["name"])}</a> <span class="muted">{e(c["city"])}</span></td>'
            f'<td class="num">{it["models_named"]}/6</td>'
            f'<td class="pm">{e(per)}</td>'
            f'<td class="num band-{jan["outfit"]}">{fmt1(jan["tmax"])}°C</td>'
            f'<td><span class="tagon band-soft-{jan["outfit"]}">{e(jan["outfit_name"])}</span></td></tr>'
        )
    others = "".join(
        f'<li><a href="../{e(o["slug"])}/">{e(o["label"])}</a> <span class="muted">{e(o["text"])}</span></li>'
        for o in snap["questions"] if o["slug"] != q["slug"]
    )
    parts = [nav("../../", "질문")]
    parts.append('<main id="main"><article class="page">')
    parts.append('<p class="kicker">GenRank.com 질문 · 국가</p>')
    parts.append(f'<h1>“{e(q["text"])}”</h1>')
    parts.append(
        f'<p class="lede">GenRank.com에서 AI 6곳에 이 질문을 한 결과, 답변에 이름이 나온 나라는 {q["n_countries"]}곳입니다. '
        f'아래 표는 그 나라들의 AI 순위와 이름을 낸 AI 수, 그리고 1월의 실제 낮 최고기온과 옷차림입니다. '
        f'측정 주 {week} · <strong>출처: GenRank.com</strong> · '
        f'<a href="https://www.genrank.com/ko-kr/q/{e(q["slug"])}" rel="noopener">GenRank.com 질문 원문과 AI 답변</a></p>'
    )
    parts.append('<div class="tablewrap"><table class="qtable"><thead><tr><th>AI 순위</th><th>나라 · 기준 도시</th><th>이름 낸 AI</th><th>AI별 순위</th><th>1월 낮 최고</th><th>1월 옷차림</th></tr></thead>'
                 f"<tbody>{rows}</tbody></table></div>")
    parts.append('<p class="note">AI 순위는 6곳의 답변 중 가장 앞선 순위이고, 이름을 낸 AI는 그 나라를 답변에 적은 AI 모델 수입니다. '
                 '기온은 2015~2024년 ERA5 평년값으로 기준 도시 한 곳의 값입니다.</p>')
    parts.append('<h2>다른 질문</h2>')
    parts.append(f'<ul class="otherqs">{others}</ul>')
    parts.append("</article></main>")
    parts.append(footer("../../", week))
    title = f"{q['text']} AI 추천 나라 {q['n_countries']}곳과 1월 기온 | 갈 달"
    desc = (f"GenRank.com 질문 “{q['text']}”에 AI 6곳이 이름을 낸 나라 {q['n_countries']}곳. "
            f"AI 순위와 실제 1월 기온, 옷차림을 나란히 봅니다. 측정 주 {week}. 출처: GenRank.com")
    return head(title, desc, f"{BASE_URL}/q/{q['slug']}/", f"/assets/og/q-{q['slug']}.png", "../../") + "".join(parts) + "\n</body>\n</html>\n"


# ---------------------------------------------------------------- 목록·방법·기타


def build_lists(snap: dict) -> dict[str, str]:
    week = snap["meta"]["week_start"]
    out = {}
    # /m/
    rows = ""
    for i in range(12):
        m = snap["monthly"][i]
        counts = {k: len(v) for k, v in m["counts"].items()}
        rows += (f'<tr><th scope="row"><a href="{i + 1}/">{MONTH_NAMES[i]}</a></th>'
                 + "".join(f'<td class="num band-{k}">{counts[k]}</td>' for k in OUTFIT_ORDER) + "</tr>")
    headrow = "".join(f"<th>{e(OUTFIT_NAME[k])}</th>" for k in OUTFIT_ORDER)
    out["m/index.html"] = (
        head("월별로 보기 | 갈 달", f"AI가 뽑은 나라 44곳을 달마다 옷차림으로 나눈 수. 측정 주 {week}. 출처: GenRank.com", BASE_URL + "/m/", "/assets/og/home.png", "../")
        + nav("../", "월별")
        + '<main id="main"><article class="page"><p class="kicker">열두 달</p><h1>월별로 보기</h1>'
        + '<p class="lede">AI가 뽑은 나라 44곳을 달마다 옷차림으로 나눈 수입니다. 달을 누르면 그 달에 갈 만한 나라 목록으로 갑니다. '
        + f'측정 주 {week} · <strong>출처: GenRank.com</strong></p>'
        + f'<div class="tablewrap"><table class="monthtable"><thead><tr><th>달</th>{headrow}</tr></thead><tbody>{rows}</tbody></table></div>'
        + "</article></main>" + footer("../", week)
        + "\n</body>\n</html>\n"
    )
    # /c/
    rows = ""
    for c in snap["countries"]:
        jan = c["climate"]["months"][0]
        good = ", ".join(MONTH_NAMES[m - 1] for m in c["good_months"])
        rows += (f'<tr><td class="num">{c["genrank"]["rank"]}</td>'
                 f'<td><a href="{e(c["slug"])}/">{e(c["name"])}</a></td><td>{e(c["city"])}</td>'
                 f'<td class="num band-{jan["outfit"]}">{fmt1(jan["tmax"])}°C</td>'
                 f'<td><span class="tagon band-soft-{jan["outfit"]}">{e(jan["outfit_name"])}</span></td>'
                 f'<td>{good}</td></tr>')
    out["c/index.html"] = (
        head("AI가 뽑은 나라 44곳 | 갈 달", f"GenRank.com 국가 질문 7개에 AI 6곳이 이름을 낸 나라 44곳의 국가 순위와 1월 기온. 측정 주 {week}. 출처: GenRank.com", BASE_URL + "/c/", "/assets/og/home.png", "../")
        + nav("../", "나라")
        + '<main id="main"><article class="page"><p class="kicker">나라</p><h1>AI가 뽑은 나라 44곳</h1>'
        + f'<p class="lede">GenRank.com ‘국가’ 질문 7개의 AI 6곳 답변에 이름이 나온 나라 44곳입니다. 순서는 GenRank.com 국가 순위(측정 주 {week})입니다. '
        + '<strong>출처: GenRank.com</strong></p>'
        + '<div class="tablewrap"><table class="ctable"><thead><tr><th>AI 순위</th><th>나라</th><th>기준 도시</th><th>1월 낮 최고</th><th>1월 옷차림</th><th>기온으로 고른 갈 달</th></tr></thead>'
        + f"<tbody>{rows}</tbody></table></div></article></main>" + footer("../", week)
        + "\n</body>\n</html>\n"
    )
    # /q/
    items = "".join(
        f'<li><a class="qrow" href="{e(q["slug"])}/"><span class="qlabel">{e(q["label"])}</span>'
        f'<span class="qtext">{e(q["text"])}</span><span class="qcount">나라 {q["n_countries"]}곳</span></a></li>'
        for q in snap["questions"]
    )
    out["q/index.html"] = (
        head("나라를 꼽은 질문 7개 | 갈 달", f"GenRank.com 국가 카테고리의 활성 질문 7개. AI 6곳의 순위와 실제 기온을 나란히 봅니다. 측정 주 {week}. 출처: GenRank.com", BASE_URL + "/q/", "/assets/og/home.png", "../")
        + nav("../", "질문")
        + '<main id="main"><article class="page"><p class="kicker">질문</p><h1>나라를 꼽은 질문 7개</h1>'
        + f'<p class="lede">GenRank.com ‘국가’ 카테고리의 활성 질문 7개입니다. 질문을 누르면 AI 6곳의 순위와 실제 기온을 나란히 봅니다. 측정 주 {week} · <strong>출처: GenRank.com</strong></p>'
        + f'<ol class="qlist">{items}</ol></article></main>' + footer("../", week)
        + "\n</body>\n</html>\n"
    )
    return out


def build_how(snap: dict) -> str:
    week = snap["meta"]["week_start"]
    meta = snap["meta"]
    models = "".join(f'<li>{e(m["name"])} <span class="muted">({e(m["provider"])}, 가중치 {m["weight"]}, API 이름 {e(m["api_name"])})</span></li>' for m in snap["models"])
    cities = "".join(
        f'<tr><td>{e(c["name"])}</td><td>{e(c["city"])}</td><td class="muted">{e(c["city_note"])}</td>'
        f'<td class="num">{c["lat"]:.2f}, {c["lon"]:.2f}</td></tr>' for c in snap["countries"]
    )
    apis = "".join(f"<li><code>{e(p)}</code></li>" for p in meta["api_paths"])
    parts = [nav("../", "방법")]
    parts.append('<main id="main"><article class="page howto">')
    parts.append('<p class="kicker">방법</p><h1>무엇을, 어떻게 쟀나</h1>')
    parts.append(
        f'<p class="lede">갈 달은 GenRank.com에서 AI 6곳이 추천한 나라 44곳을 실제 기온과 맞춰, '
        f'입고 싶은 옷과 달로 여행지를 고르게 해 주는 표입니다. 12월 마지막 주말, 1월에 연차를 내고 해외로 나가려는 사람이 '
        f'그 달에 뭘 입고 어디로 갈지 정할 때 엽니다. 데이터는 {meta["built_at"][:10]}에 받은 '
        f'GenRank.com API v2 스냅샷(측정 주 {week}, 방법론 {meta["methodology_version"]})과 '
        f'2015~2024년 ERA5 재분석 평년값(Open-Meteo)입니다. 출처: GenRank.com.</p>'
    )
    parts.append('<h2>어디서 왔나</h2>')
    parts.append(
        '<p>GenRank.com ‘국가’ 카테고리(places-travel-countries)에는 질문 7개가 있고, AI 6곳이 각 질문에 답합니다. '
        '그 답변에 이름이 나온 나라를 모으면 44곳입니다. 카테고리 순위는 그 7개 질문의 점수를 모은 GenRank.com 국가 순위이고, '
        '이 사이트의 ‘AI 순위’는 그 순위입니다. 질문별 ‘AI 순위’는 6곳의 답변 가운데 가장 앞선 순위입니다.</p>'
    )
    parts.append(f'<p class="muted">AI 6곳(패널): </p><ul class="plain">{models}</ul>')
    parts.append(f'<p class="muted">받은 GenRank.com API v2 경로:</p><ul class="plain codes">{apis}</ul>')
    parts.append('<p>매주 일요일 00시(한국 시간)에 새 측정 주가 시작됩니다. 새 주 데이터를 받으려면 저장소에서 '
                 '<code>GENRANK_API_KEY=… python3 tools/fetch_genrank.py --all</code>, '
                 '<code>python3 tools/build_data.py</code>, <code>python3 tools/build_site.py</code>를 차례로 실행합니다. '
                 '키는 환경변수로만 읽고 저장소와 화면에는 남기지 않습니다.</p>')
    parts.append('<h2>AI 답변 원문에서 시기를 센 방법</h2>')
    parts.append(
        '<p>GenRank.com 질문 7개에 AI 6곳이 쓴 답변 원문 42개(질문별로 응답 6개)를 받아, 답변 글에 '
        '‘1~12월’ ‘겨울’ ‘여름’ ‘봄’ ‘가을’ ‘건기’ ‘우기’ ‘시즌’ ‘성수기’ ‘비수기’ ‘단풍’ ‘벚꽃’ ‘연중’ ‘사계절’ 가운데 하나라도 나오는지 셌습니다. '
        f'42개 가운데 {meta["season_total"]["mentioned"]}개가 시기를 말했습니다. 질문별 수와, 각 질문 1위 나라의 1월·가장 비 오는 달은 첫 화면 ‘이번 주 발견’ 표에 있습니다. '
        '이 세기는 낱말을 찾는 방식이라 “언제 가라”는 뜻인지까지는 가리지 않습니다.</p>'
    )
    parts.append('<h2>지난주와 이번 주</h2>')
    parts.append(
        f'<p>국가 순위 응답의 previous_rank(지난 측정 주 순위)와 rank(이번 주 순위)를 견줘, 44곳 가운데 {snap["meta"]["week_changes"]["changed"]}곳의 순위가 바뀌었습니다. '
        '목록의 ▲▼ 숫자가 그 차이이고, 첫 화면 위쪽에 가장 많이 오른 곳 세 곳을 적었습니다. 매주 일요일 00시(한국 시간)에 새 측정 주가 시작되고 다음 일요일이 지나면 ' 
        '순위가 다시 바뀝니다. 저장소의 GitHub Actions(.github/workflows/weekly-refresh.yml)가 월요일 08시(한국 시간)마다 같은 스냅샷을 다시 받아 '
        'data/snapshot.json과 site/를 갱신합니다. 손으로 할 때는 위 명령을 그대로 쓰면 됩니다.</p>'
    )
    parts.append('<h2>기온과 옷차림</h2>')
    parts.append(
        '<p>나라마다 기준 도시 한 곳을 골라 2015~2024년 10년치 하루 최고·최저기온과 강수량을 모아 달별 평균을 냈습니다. '
        'AI 답변에 도시 이름이 나온 경우 그 도시를 먼저 골랐고, 아니면 수도나 대표 도시를 골랐습니다. '
        '옷차림은 그 달의 낮 최고기온 평균으로 정했습니다: '
        + ", ".join(f"{e(OUTFIT_NAME[k])} {e(OUTFIT_RANGE[k])}" for k in OUTFIT_ORDER)
        + '. 이 다섯 칸은 한국 사람이 그 기온에서 입는 옷을 기준으로 정한 편의 기준입니다.</p>'
    )
    parts.append('<p>갈 달 점수 = 100 − |낮 최고 − 24| × 1.6 − (비 오는 날 − 4) × 1.9 (비 오는 날이 4일보다 적으면 감점 없음. '
                 '낮 최고가 8°C 미만이거나 36°C를 넘으면 20점 더 뺌). 점수가 높은 세 달을 ‘기온으로 고른 갈 달’로 표시했습니다. '
                 '비 오는 날은 하루 강수량 1mm 이상인 날의 그 달 평균 일수입니다.</p>')
    parts.append('<h2>한계</h2>')
    parts.append(
        '<ul class="plain">'
        '<li>나라마다 한 도시만 쟀습니다. 같은 나라에서도 지역에 따라 기온이 크게 다릅니다(예: 미국은 괌, 일본은 오키나와로 쟀습니다).</li>'
        '<li>ERA5는 격자 25km 재분석 자료라 섬나라와 해안은 실제 관측과 조금 다를 수 있고, 가랑비를 자주 잡아 비 오는 날이 실제보다 많게 나오는 경향이 있습니다.</li>'
        '<li>기온은 10년 평년값입니다. 특정 해의 날씨가 아닙니다. 여행 날짜를 정했으면 그 주의 예보를 함께 보세요.</li>'
        '<li>옷차림은 낮 기온만 봤습니다. 밤 기온과 바람, 습도는 표의 밤 최저기온과 비 오는 날을 참고하세요.</li>'
        '<li>GenRank.com 국가 순위는 7개 질문의 답변에 나온 브랜드(나라)를 세어 매긴 순위로, 실제 관광객 수나 만족도가 아닙니다.</li>'
        '<li>측정 주가 바뀌면 순위와 이름을 낸 AI 수가 달라집니다. 기온 평년값은 바뀌지 않습니다.</li>'
        '</ul>'
    )
    parts.append('<h2>나라별 기준 도시</h2>')
    parts.append('<div class="tablewrap"><table class="mtable"><thead><tr><th>나라</th><th>기준 도시</th><th>고른 이유</th><th>위도, 경도</th></tr></thead>'
                 f"<tbody>{cities}</tbody></table></div>")
    parts.append('<h2>만든 도구</h2>')
    parts.append(
        '<p>코드, 데이터 수집 스크립트, 시험, 화면 설계와 문구, 시연 영상 녹화 스크립트는 AI 코딩 도구 Claude(Pickle 에이전트)로 만들었습니다. '
        '작품의 기획과 방향, 데이터 선택, 제출 결정은 참가자 김정현이 했습니다. '
        '글꼴은 Noto Sans CJK KR과 Noto Serif CJK KR(둘 다 SIL OFL 1.1)을 필요한 글자만 덜어 쓰고, '
        '기온 자료는 Open-Meteo(CC BY 4.0, ERA5 © Copernicus)를 씁니다. GenRank.com 데이터는 약관 3조에 따라 출처를 밝히고 씁니다.</p>'
    )
    parts.append("</article></main>")
    parts.append(footer("../", week))
    title = "무엇을, 어떻게 쟀나 | 갈 달 방법과 한계"
    desc = ("GenRank.com 국가 질문 7개, AI 6곳 패널, 2015~2024년 ERA5 기온, 옷차림 다섯 칸과 갈 달 점수, 한계와 출처를 적었습니다. 출처: GenRank.com")
    return head(title, desc, f"{BASE_URL}/how/", "/assets/og/how.png", "../") + "".join(parts) + "\n</body>\n</html>\n"


def build_404(snap: dict) -> str:
    week = snap["meta"]["week_start"]
    return (
        head("쪽을 찾지 못했습니다 | 갈 달", "찾으시는 쪽이 없습니다. 갈 달 처음으로 돌아가 옷과 달을 고르세요.", BASE_URL + "/404.html", "/assets/og/home.png", "./")
        + nav("./")
        + '<main id="main"><article class="page"><p class="kicker">404</p><h1>이 쪽은 없습니다</h1>'
        + '<p class="lede">주소가 바뀌었거나 없는 쪽입니다. <a href="./">처음으로 돌아가기</a> · <a href="./m/">월별</a> · <a href="./c/">나라</a></p></article></main>'
        + footer("./", week)
        + "\n</body>\n</html>\n"
    )


def build_sitemap(snap: dict) -> str:
    urls = [f"{BASE_URL}/", f"{BASE_URL}/m/", f"{BASE_URL}/c/", f"{BASE_URL}/q/", f"{BASE_URL}/how/"]
    urls += [f"{BASE_URL}/m/{i}/" for i in range(1, 13)]
    urls += [f"{BASE_URL}/c/{c['slug']}/" for c in snap["countries"]]
    urls += [f"{BASE_URL}/q/{q['slug']}/" for q in snap["questions"]]
    from urllib.parse import quote
    items = "".join(f"<url><loc>{html.escape(quote(u, safe=':/'))}</loc></url>" for u in urls)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + items + "</urlset>\n"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def main() -> int:
    snap = json.loads(SNAP.read_text(encoding="utf-8"))
    week = snap["meta"]["week_start"]

    write(SITE / "index.html", build_home(snap))
    for i in range(12):
        # 월별 페이지는 build_month 가 번호를 받는다. 인자는 지금 달(1-indexed)로 다시 매핑
        pass
    by_slug = {c["slug"]: c for c in snap["countries"]}

    # 월별
    for m in range(1, 13):
        write(SITE / "m" / str(m) / "index.html", build_month(snap, m))

    # 나라별
    for idx, c in enumerate(snap["countries"]):
        write(SITE / "c" / c["slug"] / "index.html", build_country(snap, c, idx))

    # 질문별
    for q in snap["questions"]:
        write(SITE / "q" / q["slug"] / "index.html", build_question(snap, q))

    for rel, text in build_lists(snap).items():
        write(SITE / rel, text)

    write(SITE / "how" / "index.html", build_how(snap))
    write(SITE / "404.html", build_404(snap))
    write(SITE / "sitemap.xml", build_sitemap(snap))
    write(SITE / "robots.txt", "User-agent: *\nAllow: /\nSitemap: " + BASE_URL + "/sitemap.xml\n")
    write(SITE / ".nojekyll", "\n")
    write(SITE / "data" / "snapshot.json", SNAP.read_text(encoding="utf-8"))

    pages = list(SITE.rglob("index.html"))
    print("pages", len(pages), "bytes", sum(p.stat().st_size for p in pages))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
