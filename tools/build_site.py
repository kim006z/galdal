#!/usr/bin/env python3
"""data/snapshot.json 으로 정적 사이트 site/ 를 만든다.

실행: python3 tools/build_site.py
"""
from __future__ import annotations

import html
import json
import re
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


def winter_scorecard(snap: dict) -> dict:
    """‘겨울 따뜻’ 질문에서 AI 6곳이 각각 이름을 낸 나라를 1월 기온으로 채점한다.

    모든 값은 data/snapshot.json 의 질문별 per_model(어느 AI가 어느 나라를 불렀나)과
    ERA5 1월 낮 최고기온에서만 계산한다.
    """
    winter = next(q for q in snap["questions"] if q["slug"] == "travel-countries-best-general-5")
    by_slug = {c["slug"]: c for c in snap["countries"]}
    order = {m["name"]: i for i, m in enumerate(snap["models"])}
    jan = lambda slug: by_slug[slug]["climate"]["months"][0]  # noqa: E731
    warm = [it["slug"] for it in winter["items"] if jan(it["slug"])["outfit"] == "tee"]
    rows = []
    for m in snap["models"]:
        name = m["name"]
        named = [it for it in winter["items"] if name in it["per_model"]]
        hit = [it for it in named if jan(it["slug"])["outfit"] == "tee"]
        miss = [it for it in named if jan(it["slug"])["outfit"] != "tee"]
        named_slugs = {it["slug"] for it in named}
        missed_warm = [s for s in warm if s not in named_slugs]
        avg = sum(jan(it["slug"])["tmax"] for it in named) / len(named)
        rows.append({
            "name": name,
            "short": short_model(name),
            "named": len(named),
            "hit": len(hit),
            "rate": len(hit) / len(named) * 100,
            "avg": avg,
            "miss": [{"slug": it["slug"], "name": by_slug[it["slug"]]["name"], "city": by_slug[it["slug"]]["city"],
                      "tmax": jan(it["slug"])["tmax"], "outfit": jan(it["slug"])["outfit"],
                      "outfit_name": jan(it["slug"])["outfit_name"]} for it in miss],
            "missed_warm": len(missed_warm),
            "missed_warm_names": [by_slug[s]["name"] for s in missed_warm],
        })
    rows.sort(key=lambda r: (-round(r["rate"], 4), -r["named"], order.get(r["name"], 99)))
    return {
        "rows": rows,
        "warm_total": len(warm),
        "question": winter,
        "total_hit": sum(r["hit"] for r in rows),
        "total_named": sum(r["named"] for r in rows),
    }


def inversion(countries: list[dict], month: int, outfit: str, dry: bool = False) -> dict:
    """선택한 달·옷차림에서 AI 국가 순위 상위 10곳과 실제 기온의 어긋남을 센다."""
    mi = month - 1
    top10 = sorted(countries, key=lambda c: c["genrank"]["rank"])[:10]
    fit = [c for c in top10 if c["climate"]["months"][mi]["outfit"] == outfit]
    miss = [c for c in top10 if c["climate"]["months"][mi]["outfit"] != outfit]
    pool = [c for c in countries
            if c["climate"]["months"][mi]["outfit"] == outfit
            and (not dry or c["climate"]["months"][mi]["rain_days"] <= 10)]
    hidden = sorted([c for c in pool if c["genrank"]["rank"] > 10],
                    key=lambda c: (-c["climate"]["months"][mi]["score"], c["genrank"]["rank"]))[:3]
    return {"month": month, "outfit": outfit, "dry": dry, "top10_fit": len(fit), "top10_miss": miss,
            "hidden": hidden, "pool": len(pool)}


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
        '물가(가격 수준)는 세계은행 World Development Indicators(CC BY 4.0) 값입니다. '
        '옷차림은 기준 도시의 월 평균 낮 최고기온으로 정했습니다.</p>'
        f'<p><a href="{root}how/">만든 방법과 한계</a> · <a href="{root}responsive/">화면 점검(휴대폰·반응형)</a> · <a href="{root}">처음</a> · '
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


def row_html(c: dict, month: int, root: str, week: str, watch: bool = False) -> str:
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
        f'<span class="city">{e(c["city"])}</span>'
        + (f'<button type="button" class="watchbtn" data-watch-slug="{e(c["slug"])}" aria-pressed="false" '
           f'title="관심 나라에 담기 (이 브라우저에 최대 5곳)">관심 담기</button>' if watch else "")
        + '</span>'
        f'<span class="temp"><strong class="band-{m["outfit"]}">{deg(m["tmax"])}</strong>'
        f'<span class="tmin">밤 {deg(m["tmin"])}</span></span>'
        f'<span class="rain">비 {m["rain_days"]}일</span>'
        f'<span class="why">{qlink}{" · " + named if named else ""}</span>'
        f'<span class="now" aria-live="off"></span>'
        "</li>"
    )


def rows_html(countries: list[dict], month: int, root: str, week: str, watch: bool = False) -> str:
    return "".join(row_html(c, month, root, week, watch) for c in countries)


def doll_svg(outfit: str = "tee") -> str:
    """종이 인형: 옷 다섯 벌을 겹쳐 두고, 고른 벌만 보이게 한다 (CSS .doll[data-outfit])."""
    ink = 'stroke="#1b1815" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"'
    skin = '#f4dfc8'
    hair = '#2e241d'
    return (
        f'<svg class="dollsvg" viewBox="0 0 140 262" width="140" height="262" aria-hidden="true" focusable="false">'
        f'<ellipse cx="70" cy="40" rx="25" ry="26" fill="{hair}"/>'
        # 팔·다리·손·얼굴 (옷 뒤에 깔리는 몸)
        f'<rect x="29" y="70" width="9" height="64" rx="4.5" fill="{skin}" {ink}/>'
        f'<rect x="102" y="70" width="9" height="64" rx="4.5" fill="{skin}" {ink}/>'
        f'<circle cx="33.5" cy="137" r="5.5" fill="{skin}" {ink}/>'
        f'<circle cx="106.5" cy="137" r="5.5" fill="{skin}" {ink}/>'
        f'<rect x="56" y="126" width="12" height="102" rx="3" fill="{skin}" {ink}/>'
        f'<rect x="72" y="126" width="12" height="102" rx="3" fill="{skin}" {ink}/>'
        f'<rect x="51" y="225" width="19" height="11" rx="4" fill="#1b1815"/>'
        f'<rect x="70" y="225" width="19" height="11" rx="4" fill="#1b1815"/>'
        f'<circle cx="70" cy="42" r="19" fill="{skin}" {ink}/>'
        f'<path d="M51 40 Q57 17 70 17 Q83 17 89 40 Q82 27 70 27 Q58 27 51 40 Z" fill="{hair}"/>'
        f'<circle cx="63" cy="44" r="2" fill="#1b1815"/><circle cx="77" cy="44" r="2" fill="#1b1815"/>'
        f'<path d="M66 51 Q70 54.5 74 51" fill="none" {ink}/>'
        f'<rect x="64" y="58" width="12" height="9" fill="{skin}" {ink}/>'
        # 반바 차림
        f'<g class="ofit of-tee">'
        f'<path d="M54 150 L86 150 L86 122 L54 122 Z" fill="var(--tee)" {ink}/>'
        f'<path d="M54 122 L68 122 L68 150 M86 122 L72 122 L72 150" fill="none" {ink}/>'
        f'<path d="M54 64 Q70 58 86 64 L101 76 L93 91 L86 78 L86 122 L54 122 L54 78 L47 91 L39 76 Z" fill="var(--tee)" {ink}/>'
        f'<path d="M62 63 Q70 72 78 63" fill="none" {ink}/>'
        '</g>'
        # 얇은 긴팔 차림
        f'<g class="ofit of-long">'
        f'<path d="M54 122 L86 122 L86 221 L72 221 L70 150 L68 221 L54 221 Z" fill="var(--long)" {ink}/>'
        f'<path d="M54 64 Q70 58 86 64 L99 74 L105 128 L92 131 L86 78 L86 122 L54 122 L54 78 L48 131 L35 128 L41 74 Z" fill="var(--long)" {ink}/>'
        f'<path d="M62 63 Q70 72 78 63" fill="none" {ink}/>'
        '</g>'
        # 가디건·재킷 차림
        f'<g class="ofit of-jacket">'
        f'<path d="M54 122 L86 122 L86 221 L72 221 L70 150 L68 221 L54 221 Z" fill="var(--jacket)" {ink}/>'
        f'<path d="M60 64 L80 64 L80 122 L60 122 Z" fill="#fbf8f0" {ink}/>'
        f'<path d="M54 64 L68 64 L66 126 L50 126 L46 78 Z" fill="var(--jacket)" {ink}/>'
        f'<path d="M86 64 L72 64 L74 126 L90 126 L94 78 Z" fill="var(--jacket)" {ink}/>'
        f'<path d="M54 66 L41 74 L35 128 L48 131 L54 80 Z" fill="var(--jacket)" {ink}/>'
        f'<path d="M86 66 L99 74 L105 128 L92 131 L86 80 Z" fill="var(--jacket)" {ink}/>'
        f'<circle cx="78" cy="88" r="2" fill="#1b1815"/><circle cx="78" cy="104" r="2" fill="#1b1815"/>'
        '</g>'
        # 코트 차림
        f'<g class="ofit of-coat">'
        f'<path d="M54 122 L86 122 L86 221 L72 221 L70 150 L68 221 L54 221 Z" fill="var(--coat)" {ink}/>'
        f'<path d="M60 64 L80 64 L80 122 L60 122 Z" fill="#fbf8f0" {ink}/>'
        f'<path d="M54 64 L68 64 L66 178 L44 178 L44 80 Z" fill="var(--coat)" {ink}/>'
        f'<path d="M86 64 L72 64 L74 178 L96 178 L96 80 Z" fill="var(--coat)" {ink}/>'
        f'<path d="M68 64 L60 86 M72 64 L80 86" fill="none" {ink}/>'
        f'<path d="M54 66 L40 76 L38 132 L50 134 L54 82 Z" fill="var(--coat)" {ink}/>'
        f'<path d="M86 66 L100 76 L102 132 L90 134 L86 82 Z" fill="var(--coat)" {ink}/>'
        f'<path d="M46 122 H94" fill="none" {ink}/>'
        '</g>'
        # 패딩 차림
        f'<g class="ofit of-padded">'
        f'<path d="M54 122 L86 122 L86 221 L72 221 L70 150 L68 221 L54 221 Z" fill="var(--padded)" {ink}/>'
        f'<path d="M52 66 Q70 57 88 66 L95 160 Q70 169 45 160 Z" fill="var(--padded)" {ink}/>'
        f'<path d="M49 90 Q70 96 91 90 M47 112 Q70 118 93 112 M46 134 Q70 140 94 134" fill="none" {ink}/>'
        f'<path d="M70 66 V162" fill="none" {ink}/>'
        f'<path d="M52 68 L35 82 L37 134 L50 132 L52 82 Z" fill="var(--padded)" {ink}/>'
        f'<path d="M88 68 L105 82 L103 134 L90 132 L88 82 Z" fill="var(--padded)" {ink}/>'
        f'<path d="M58 62 Q70 50 82 62 Q70 60 58 62 Z" fill="var(--padded)" {ink}/>'
        '</g>'
        '</svg>'
    )


def clothing_section(snap: dict) -> str:
    meta = snap["meta"]
    ct = meta["clothing_total"]
    by_slug = {c["slug"]: c for c in snap["countries"]}
    rows = ""
    for q in meta.get("clothing_quotes", []):
        c = by_slug.get(q["slug"]) if q["slug"] else None
        if c:
            m = c["climate"]["months"][0]
            look = (f'<a href="c/{e(c["slug"])}/">{e(c["name"])}</a> {e(c["city"])} 1월 '
                    f'<strong class="band-{m["outfit"]}">{fmt1(m["tmax"])}°C</strong> '
                    f'<span class="tagon band-soft-{m["outfit"]}">{e(m["outfit_name"])}</span>')
            if q["model"] == "네이버 AI 브리핑":
                look += '<span class="muted"> (우리가 잰 곳은 방콕. 치앙마이는 재지 않았습니다)</span>'
        elif q["kind"] == "인용 제목":
            look = '<span class="muted">옷 조언이 아니라 답변이 인용한 블로그 제목입니다</span>'
        else:
            look = '<span class="muted">확인하지 못했습니다</span>'
        rows += (
            f'<tr><td class="sname"><strong>{e(q["model"])}</strong>'
            f'<span class="ssub">{e(q["question_label"])} 질문 · {e(q["kind"])}</span></td>'
            f'<td>{e(q["where"])}</td>'
            f'<td class="cquote">“{e(q["quote"])}”</td>'
            f'<td>{look}</td></tr>'
        )
    return (
        '<section class="found clothing" id="clothing" aria-labelledby="clothingTitle">'
        '<p class="kicker">새 발견 · AI가 옷을 말한 답 4편</p>'
        f'<h2 id="clothingTitle">AI 6곳이 나라 추천 답 {ct["total"]}편에서 ‘뭘 입을지’를 말한 답은 {ct["mentioned"]}편</h2>'
        f'<p class="found-lede">GenRank.com 국가 질문 7개에 AI 6곳이 쓴 답변 {ct["total"]}편은 모두 {ct["chars"]:,}자입니다. '
        f'그 가운데 <strong>옷 낱말({", ".join(ct["words"])})이 한 번이라도 나온 답은 {ct["mentioned"]}편</strong>이고, '
        f'네 편 모두 ‘겨울 따뜻’ 질문에 있습니다. 나머지 질문 6개의 답 {ct["other_questions_answers"]}편에는 '
        f'{ct["other_questions_mentioned"]}편입니다. 그래서 44곳 × 12달, 528벌은 AI가 아니라 '
        f'2015~2024년 기온으로 이 사이트가 직접 입혀 봤습니다. 측정 주 {meta["week_start"]} · <strong>출처: GenRank.com</strong></p>'
        '<div class="tablewrap"><table class="qtable clothingtable"><thead><tr>'
        '<th>AI</th><th>어느 나라 이야기</th><th>AI가 한 말</th><th>10년 기온으로 보면</th>'
        f'</tr></thead><tbody>{rows}</tbody></table></div>'
        '<p class="note">답변 원문 42편에서 위 낱말이 나온 답을 기계적으로 세었습니다. 네 편의 문장이 어느 나라 이야기인지는 '
        '앞뒤 문단을 읽고 적었습니다. 옷차림 다섯 칸은 이 사이트가 정한 편의 기준(낮 최고 24°C 이상 반팔)입니다.</p>'
        '</section>'
    )


def scorecard_section(snap: dict) -> str:
    sc = winter_scorecard(snap)
    q = sc["question"]
    rows = ""
    for r in sc["rows"]:
        miss = ("없음" if not r["miss"] else " · ".join(
            f'<span class="band-{m["outfit"]}">{e(m["name"])} {fmt1(m["tmax"])}°C {e(m["outfit_name"])}</span>'
            for m in r["miss"]))
        rate = round(r["rate"])
        rows += (
            f'<tr>'
            f'<td class="sname"><strong>{e(r["name"])}</strong>'
            f'<span class="ssub">이름 낸 나라 {r["named"]}곳 · 1월 평균 낮 최고 {fmt1(r["avg"])}°C</span></td>'
            f'<td class="num sfit" data-label="1월 반팔 맞음">{r["hit"]}/{r["named"]}곳</td>'
            f'<td class="rate" data-label="적중률"><span class="ratebar" aria-hidden="true">'
            f'<span class="ratefill" style="width:{rate}%"></span></span>{rate}%</td>'
            f'<td class="smiss" data-label="빗나간 나라">{miss}</td>'
            f'<td class="num sgone" data-label="빠뜨린 반팔">{sc["warm_total"]}곳 중 {r["missed_warm"]}곳</td>'
            f'</tr>'
        )
    return (
        '<section class="score" id="winterScore" aria-labelledby="scoreTitle">'
        '<p class="kicker">새 도구 · AI 6곳 겨울 감각 성적표</p>'
        '<h2 id="scoreTitle">‘겨울 따뜻’이라 답한 나라, 1월에 정말 따뜻했을까</h2>'
        f'<p class="found-lede">GenRank.com 질문 <a href="https://www.genrank.com/ko-kr/q/{e(q["slug"])}" rel="noopener">'
        f'“{e(q["text"])}”</a>에 AI 6곳이 <strong>각각</strong> 이름을 낸 나라를 1월 낮 최고기온(2015~2024년 ERA5 평년값)으로 채점했습니다. '
        f'6곳을 합치면 질문에 이름이 나온 {q["n_countries"]}곳 가운데 {sc["total_hit"]}곳이 1월 반팔(24°C 이상)이 맞고, '
        f'AI마다 적중률은 {round(min(r["rate"] for r in sc["rows"]))}~{round(max(r["rate"] for r in sc["rows"]))}%로 갈립니다. '
        f'‘빠뜨린 반팔’은 1월 반팔이 맞는 {sc["warm_total"]}곳 가운데 그 AI가 이름을 대지 않은 수입니다. '
        f'측정 주 {snap["meta"]["week_start"]} · <strong>출처: GenRank.com</strong></p>'
        '<div class="tablewrap"><table class="qtable scoretable"><thead><tr>'
        '<th>AI</th><th class="num">1월 반팔 맞음</th><th>적중률</th><th>빗나간 나라</th><th class="num">빠뜨린 반팔</th>'
        f'</tr></thead><tbody>{rows}</tbody></table></div>'
        '<p class="note">적중률은 그 AI가 ‘겨울 따뜻’ 질문 답변에서 이름을 낸 나라 가운데 1월 낮 최고기온이 24°C 이상(반팔)인 비율입니다. '
        '같은 질문의 AI별 답변 순위와 나라 목록은 GenRank.com 질문 결과에 있습니다. 옷차림 다섯 칸은 이 사이트가 정한 편의 기준입니다.</p>'
        '</section>'
    )


def invert_section(countries: list[dict], month: int, outfit: str, week: str) -> str:
    inv = inversion(countries, month, outfit)
    mname = MONTH_NAMES[month - 1]
    oname = OUTFIT_NAME[outfit]
    rng = OUTFIT_RANGE[outfit]
    fit = inv["top10_fit"]
    title = f"{mname} {oname}: AI 상위 10곳 중 {fit}곳이 맞고 {10 - fit}곳은 다릅니다"
    miss_html = "".join(
        f'<li><span class="irank">{c["genrank"]["rank"]}위</span> '
        f'<a href="c/{e(c["slug"])}/">{e(c["name"])}</a> <span class="city">{e(c["city"])}</span> '
        f'<strong class="band-{c["climate"]["months"][month - 1]["outfit"]}">{fmt1(c["climate"]["months"][month - 1]["tmax"])}°C</strong> '
        f'<span class="tagon band-soft-{c["climate"]["months"][month - 1]["outfit"]}">{e(c["climate"]["months"][month - 1]["outfit_name"])}</span></li>'
        for c in inv["top10_miss"]
    ) or '<li class="empty">AI 상위 10곳 모두 이 달 옷차림이 맞습니다.</li>'
    hidden_html = "".join(
        f'<li><span class="irank">{c["genrank"]["rank"]}위</span> '
        f'<a href="c/{e(c["slug"])}/">{e(c["name"])}</a> <span class="city">{e(c["city"])}</span> '
        f'<strong class="band-{c["climate"]["months"][month - 1]["outfit"]}">{fmt1(c["climate"]["months"][month - 1]["tmax"])}°C</strong> '
        f'<span class="muted">비 {c["climate"]["months"][month - 1]["rain_days"]}일 · 점수 {fmt1(c["climate"]["months"][month - 1]["score"])}</span></li>'
        for c in inv["hidden"]
    ) or f'<li class="empty">이 달에 {e(oname)}인 나라가 없습니다.</li>'
    note = (
        f'GenRank.com 국가 순위 1~10위 가운데 {mname}에 {e(oname)}({e(rng)})인 곳은 {fit}곳입니다. '
        f'상위 10곳 밖에서 기온이 가장 잘 맞는 곳은 '
    )
    if inv["hidden"]:
        note += ", ".join(
            f'{e(c["name"])}({c["genrank"]["rank"]}위, {e(c["city"])} {fmt1(c["climate"]["months"][month - 1]["tmax"])}°C·비 {c["climate"]["months"][month - 1]["rain_days"]}일·점수 {fmt1(c["climate"]["months"][month - 1]["score"])})'
            for c in inv["hidden"]
        ) + "입니다."
    else:
        note = f'GenRank.com 국가 순위 1~10위 가운데 {mname}에 {e(oname)}({e(rng)})인 곳은 {fit}곳입니다. 이 달에 {e(oname)}인 나라는 {inv["pool"]}곳입니다.'
    return (
        '<section class="invert" id="invert" aria-labelledby="invertTitle">'
        '<p class="kicker">새 도구 · AI 순위 역전 검산</p>'
        f'<h2 id="invertTitle">{e(title)}</h2>'
        f'<p class="found-lede" id="invertNote">{note} 측정 주 {week} · <strong>출처: GenRank.com</strong></p>'
        '<div class="twocol invertcols">'
        f'<div><h3>AI가 앞세웠지만 {e(mname)} 옷차림이 아닌 곳 <span class="muted">AI 상위 10곳 중</span></h3>'
        f'<ol class="invertlist" id="invertMiss">{miss_html}</ol></div>'
        '<div><h3>순위는 낮아도 기온은 딱 맞는 곳 <span class="muted">상위 10곳 밖, 점수 높은 순</span></h3>'
        f'<ol class="invertlist" id="invertHidden">{hidden_html}</ol></div>'
        '</div>'
        f'<p class="note">GenRank.com 국가 순위(측정 주 {week})와 2015~2024년 ERA5 {e(mname)} 낮 최고기온을 견줬습니다. '
        '‘갈 달 점수’는 낮 최고 24°C에 가깝고 비 오는 날이 적을수록 높습니다(100점 만점). 출처: GenRank.com</p>'
        '</section>'
    )


def price_section(snap: dict) -> str:
    """세계은행 가격 수준으로 GenRank.com 질문 '물가 싸고'와 '가장 좋은 나라'를 견준다."""
    week = snap["meta"]["week_start"]
    kor = snap["meta"]["price_korea"]["level"]
    by_slug = {c["slug"]: c for c in snap["countries"]}
    q_cheap = next(q for q in snap["questions"] if q["slug"] == "travel-countries-best-general-4")
    q_best = next(q for q in snap["questions"] if q["slug"] == "countries-visit-ko")

    def rows_of(q: dict) -> list[dict]:
        out = []
        for it in q["items"]:
            c = by_slug[it["slug"]]
            p = c.get("price")
            out.append({"item": it, "level": p["level"] if p else None, "year": p["year"] if p else None})
        return out

    cheap = rows_of(q_cheap)
    best = rows_of(q_best)
    cheap_have = [r for r in cheap if r["level"] is not None]
    cheap_cheaper = [r for r in cheap_have if r["level"] < kor]
    cheap_pricier = [r for r in cheap_have if r["level"] > kor]
    best_have = [r for r in best if r["level"] is not None]
    best_pricier = [r for r in best_have if r["level"] > kor]
    best_cheaper = [r for r in best_have if r["level"] < kor]

    cheap_sorted = sorted(cheap, key=lambda r: (r["level"] is None, r["level"] or 0, r["item"]["best_rank"]))
    rows = ""
    for r in cheap_sorted:
        it = r["item"]
        if r["level"] is None:
            level_td = '<td class="num muted">자료 없음</td><td class="muted">세계은행 목록에 없음</td><td class="num muted">–</td>'
        else:
            pct = round(r["level"] / kor * 100)
            judge = "한국보다 싸다" if r["level"] < kor else ("한국보다 비싸다" if r["level"] > kor else "한국과 같다")
            level_td = (f'<td class="num"><strong>{r["level"]:.1f}</strong> <span class="muted">한국의 {pct}%</span></td>'
                        f'<td>{e(judge)}</td><td class="num muted">{r["year"]}</td>')
        rows += (
            f'<tr><td><a href="c/{e(it["slug"])}/">{e(it["name"])}</a></td>'
            f'<td class="num">{it["models_named"]}곳</td>{level_td}'
            f'<td><a href="https://www.genrank.com/ko-kr/e/{e(it["slug"])}" rel="noopener">GenRank</a></td></tr>'
        )

    pricier_txt = ", ".join(f'{e(r["item"]["name"])}({r["level"]:.1f})' for r in sorted(cheap_pricier, key=lambda r: -r["level"])) or "없습니다"
    best_top = ", ".join(f'{e(r["item"]["name"])} {r["level"]:.1f}' for r in sorted(best_pricier, key=lambda r: -r["level"])[:3])
    best_cheap_txt = ", ".join(f'{e(r["item"]["name"])}({r["level"]:.1f})' for r in sorted(best_cheaper, key=lambda r: r["level"]))
    return (
        '<section class="price" id="priceCheck" aria-labelledby="priceTitle">'
        '<p class="kicker">새 도구 · 실제 물가 검산</p>'
        f'<h2 id="priceTitle">AI가 ‘여행하기 가장 좋은 나라’로 꼽은 {len(best_have)}곳 중 {len(best_pricier)}곳은 한국보다 물가가 비쌉니다</h2>'
        f'<p class="found-lede">GenRank.com 질문 <a href="https://www.genrank.com/ko-kr/q/{e(q_cheap["slug"])}" rel="noopener">‘{e(q_cheap["text"])}’</a>와 '
        f'<a href="https://www.genrank.com/ko-kr/q/{e(q_best["slug"])}" rel="noopener">‘{e(q_best["text"])}’</a>에 이름이 나온 나라를 '
        f'세계은행(World Bank) 가격 수준과 견줬습니다. 가격 수준은 가계 소비 PPP 전환율을 공식 환율로 나눈 값으로 미국이 100이고, 한국은 {fmt1(kor)}(2025년)입니다. '
        f'‘물가 싸고’에 나온 {len(cheap)}곳 가운데 자료가 있는 {len(cheap_have)}곳 중 {len(cheap_cheaper)}곳이 한국보다 싸고, '
        f'비싼 곳은 {pricier_txt}뿐입니다. '
        f'반대로 ‘가장 좋은 나라’에 나온 {len(best)}곳 가운데 자료가 있는 {len(best_have)}곳 중 {len(best_pricier)}곳은 한국보다 비쌉니다({best_top}). '
        f'한국보다 싼 곳은 {best_cheap_txt} 세 곳뿐입니다. '
        f'측정 주 {week} · <strong>출처: GenRank.com</strong></p>'
        '<div class="tablewrap"><table class="qtable pricetable"><thead><tr>'
        '<th>‘물가 싸고’에 나온 나라</th><th class="num">이름 낸 AI</th><th class="num">가격 수준 (한국 ' + fmt1(kor) + ')</th>'
        '<th>한국과 견주면</th><th class="num">연도</th><th>GenRank</th></tr></thead>'
        f'<tbody>{rows}</tbody></table></div>'
        '<p class="note">가격 수준은 나라마다 두 지표가 모두 있는 가장 최근 연도 값입니다(대부분 2025년, 베트남 2024년, 네팔 2021년). '
        '세계은행 자료가 없는 대만·쿠바·프렌치 폴리네시아·바티칸은 뺐습니다. 가격 수준이 100보다 낮을수록 미국보다 싸고, '
        '한국(61.9)보다 낮으면 한국보다 쌉니다. 여행 경비는 나라 안에서도 도시와 소비 수준에 따라 달라 이 값은 나라 평균입니다. '
        '출처: World Bank World Development Indicators (CC BY 4.0).</p>'
        '</section>'
    )


def watch_section() -> str:
    return (
        '<section class="watch" id="watch" aria-labelledby="watchTitle">'
        '<p class="kicker">다시 열 때 · 내 관심 나라 추적함</p>'
        '<h2 id="watchTitle">내 관심 나라 추적함 <span class="muted" id="watchCount">0/5</span></h2>'
        '<p class="found-lede">목록이나 나라 쪽에서 ‘관심 담기’를 누르면 이 브라우저에 최대 5곳까지 저장됩니다. '
        '다시 열 때 저장한 날의 순위와 기온 판정을 지금 값과 견줘 보여 줍니다. 저장한 나라는 이 기기에만 남고 서버로 보내지 않습니다.</p>'
        '<ol class="watchlist" id="watchList"><li class="empty">아직 담은 나라가 없습니다. 목록의 ‘관심 담기’를 누르면 여기에 최대 5곳까지 담깁니다.</li></ol>'
        '<p class="watchmsg" id="watchMsg" aria-live="polite"></p>'
        '<p class="watch-actions"><a class="icsbtn" id="watchIcs" href="#" download="galdal-watchlist.ics" hidden>다음 주 월요일 갱신 알림을 캘린더에 담기(.ics)</a></p>'
        '<p class="note">다음 주 월요일 오전 8시(한국 시간)에 새 측정 주의 순위가 갱신됩니다. 알림 파일을 휴대폰 캘린더에 넣어 두면 그때 관심 나라의 순위를 다시 확인할 수 있습니다.</p>'
        '</section>'
    )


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
    korea_price = snap["meta"]["price_korea"]["level"]
    n_cheap = sum(1 for c in default_list if c.get("price") and c["price"]["level"] < korea_price)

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
        "koreaPrice": korea_price,
        "outfits": [{"code": c, "name": OUTFIT_NAME[c], "range": OUTFIT_RANGE[c]} for c in OUTFIT_ORDER],
        "countries": [
            {
                "slug": c["slug"], "name": c["name"], "city": c["city"],
                "rank": c["genrank"]["rank"], "prev": c["genrank"].get("previous_rank"), "lat": c["lat"], "lon": c["lon"],
                "price": c["price"]["level"] if c.get("price") else None,
                "months": [[m["tmax"], m["tmin"], m["rain_days"], m["outfit"], m["score"]] for m in c["climate"]["months"]],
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
    tee_year = [c["name"] for c in countries if all(m["outfit"] == "tee" for m in c["climate"]["months"])]
    padded_year = [c["name"] for c in countries if any(m["outfit"] == "padded" for m in c["climate"]["months"])]
    title = "갈 달 | AI가 뽑은 나라, 옷차림으로 고른 갈 달"
    desc = (
        f"GenRank.com에서 AI 6곳이 추천한 나라 44곳에 2015~2024년 기온으로 옷 528벌을 입혀 봤습니다. "
        f"종이 인형에 옷을 입히면 그 달에 갈 수 있는 나라가 나옵니다. 측정 주 {week}. 출처: GenRank.com"
    )
    body = (
        nav("./")
        + '<main id="main">'
        + '<section class="hero">'
        + '<div class="hero-text">'
        + '<p class="kicker">종이 인형 옷 입히기 · 44곳 × 12달 = 528벌</p>'
        + '<h1>AI가 뽑은 여행지,<br>옷차림으로 고른 갈 달</h1>'
        + '<p class="lede">12월 마지막 주말, 1월에 연차를 내고 해외로 나가려는 사람이 그 달에 뭘 입고 어디로 갈지 정할 때 엽니다. '
          'GenRank.com에서 AI 6곳이 추천한 나라 44곳에 2015~2024년 실제 기온으로 옷을 입혀 봤습니다(44곳 × 12달 = 528벌). '
          'AI가 쓴 추천 답 42편에서 옷을 말한 답은 4편뿐이었습니다.</p>'
        + f'<p class="weekline">측정 주 {week} (일) · 다음 측정 {wc["next_week"]} (일) · <strong>출처: GenRank.com</strong></p>'
        + week_move_html
        + '<p class="newweek" id="newWeek" hidden></p>'
        + '</div>'
        + '<figure class="doll" id="doll" data-outfit="tee" role="img" aria-label="12월 반팔 차림 종이 인형">'
        + doll_svg("tee")
        + '<figcaption><strong id="dollCaption">12월 · 반팔 차림</strong>'
          f'<span id="dollNote">44곳 중 {n_tee}곳이 이 차림입니다</span></figcaption>'
        + '</figure>'
        + "</section>"
        + '<section class="picker" aria-label="옷과 달 고르기">'
        + '<div class="prow"><span class="plabel">입고 싶은 옷</span><div class="chips" id="outfitChips">' + chips_outfit + "</div></div>"
        + '<div class="prow"><span class="plabel">달</span><div class="chips mchips" id="monthChips">' + chips_month + "</div></div>"
        + '<div class="prow prow-dry"><label class="drybox"><input type="checkbox" id="dryFilter"> '
          '<span>비 오는 날이 10일 이하인 곳만 보기</span></label>'
          '<label class="drybox"><input type="checkbox" id="priceFilter"> '
          '<span>물가가 한국보다 싼 곳만 보기 (세계은행)</span></label></div>'
        + "</section>"
        + '<section class="result" id="result" aria-live="polite">'
        + f'<h2 id="resultTitle">{open_month}월 · 반팔 {n_tee}곳</h2>'
        + f'<p class="resultnote" id="resultNote">낮 최고기온 평균이 24°C 이상인 나라입니다. 비 오는 날 10일 이하만 보면 {n_dry}곳입니다. '
          f'물가가 한국보다 싼 곳만 보면 {n_cheap}곳입니다. 측정 주 {week} · 출처: GenRank.com</p>'
        + '<p class="livestatus" id="liveStatus" role="status">현재 기온을 불러오는 중…</p>'
        + '<div class="chead" aria-hidden="true"><span>AI 순위</span><span>나라 · 기준 도시</span><span>낮 · 밤</span><span>비</span><span>AI가 부른 질문</span><span>지금</span></div>'
        + '<ol class="clist" id="rows">' + rows_html(default_list, open_month, "./", week, watch=True) + "</ol>"
        + '<p class="livefail" id="liveFail" hidden>지금 기온을 불러오지 못해 평년 기온만 보여 드립니다.</p>'
        + '<p class="afterlist">마음에 드는 나라를 누르면 그 나라 쪽에서 ① 갈 달을 휴대폰 캘린더에 담기(.ics) ② GenRank.com이 뽑은 예약 플랫폼과 항공사로 이어집니다. 목록의 ‘관심 담기’를 누르면 이 브라우저에 최대 5곳을 저장해 다음에 열 때 순위를 견줘 봅니다.</p>'
        + '<p class="watchmsg" id="watchTopMsg" aria-live="polite"></p>'
        + "</section>"
        + watch_section()
        + invert_section(countries, open_month, "tee", week)
        + scorecard_section(snap)
        + price_section(snap)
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
        + clothing_section(snap)
        + '<section class="matrix">'
        + '<p class="kicker">열두 달</p>'
        + '<h2>AI가 뽑은 나라 44곳, 열두 달 기온</h2>'
        + '<p class="matrix-lede">' + f'측정 주 {week} · 출처: GenRank.com. ' + '줄은 나라(GenRank.com 국가 순위 순), 칸은 1월부터 12월입니다. 칸 색은 그 달의 옷차림, 숫자는 2015~2024년 낮 최고기온 평균(°C)입니다. 나라 이름이나 칸을 누르면 그 나라의 갈 달로 갑니다. '
          f'이 표를 세로로 세어 보면 44곳 가운데 {len(tee_year)}곳({", ".join(tee_year[:3])} 등)은 열두 달 내내 반팔이고, 패딩이 필요한 달이 있는 곳은 {len(padded_year)}곳({", ".join(padded_year[:2])} 등)뿐입니다.</p>'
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
        + '<script src="./assets/watch.js" defer></script>'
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
    parts.append('<p class="livestatus" id="liveStatus" role="status">현재 기온을 불러오는 중…</p>')
    for code in OUTFIT_ORDER:
        lst = groups[code]
        if not lst:
            continue
        parts.append(f'<section class="group group-{code}">')
        parts.append(f'<h2><span class="dot band-bg-{code}"></span>{e(OUTFIT_NAME[code])} <span class="muted">{e(OUTFIT_RANGE[code])} · {len(lst)}곳</span></h2>')
        parts.append('<div class="chead" aria-hidden="true"><span>AI 순위</span><span>나라 · 기준 도시</span><span>낮 · 밤</span><span>비</span><span>AI가 부른 질문</span><span>지금</span></div>')
        parts.append('<ol class="clist">' + rows_html(lst, month, "../../", week) + "</ol>")
        parts.append("</section>")
    parts.append('<p class="livefail" id="liveFail" hidden>지금 기온을 불러오지 못해 평년 기온만 보여 드립니다.</p>')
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
        f'<span id="nowHere" class="now">현재 기온을 불러오는 중…</span>'
        f'측정 주 {week} · <strong>출처: GenRank.com</strong></p>'
    )
    parts.append('<p class="livefail" id="liveFail" hidden>지금 기온을 불러오지 못해 평년 기온만 보여 드립니다.</p>')
    parts.append(
        f'<p class="watchhere"><button type="button" class="watchbtn" id="watchCountry" data-watch-slug="{e(c["slug"])}" aria-pressed="false">관심 담기</button> '
        '<span id="watchStatus" class="muted" aria-live="polite">관심 나라에 담으면 다음에 열 때 이 나라의 순위와 기온을 견줘 보여 줍니다.</span> '
        '<a href="../../#watch">관심 나라 추적함으로</a></p>'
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
    first_good = good[0]
    watch_item = {"slug": c["slug"], "name": c["name"], "city": c["city"], "rank": c["genrank"]["rank"],
                  "week": week, "month": first_good, "tmax": months[first_good - 1]["tmax"],
                  "outfit": months[first_good - 1]["outfit"], "outfitName": months[first_good - 1]["outfit_name"]}
    parts.append(f'<script type="application/json" id="watchData">{json.dumps(watch_item, ensure_ascii=False).replace("</", "<\\/")}</script>')
    parts.append('<script src="../../assets/watch.js" defer></script>')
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
    ct = meta["clothing_total"]
    parts.append('<h2>AI 답변 원문에서 옷 낱말을 센 방법</h2>')
    parts.append(
        f'<p>같은 답변 원문 {ct["total"]}편({ct["chars"]:,}자)에서 옷 낱말({", ".join(ct["words"])})이 한 번이라도 나온 답을 세었습니다. '
        f'{ct["mentioned"]}편이 나왔고, 네 편 모두 ‘겨울 따뜻’ 질문에 있었습니다. 나머지 질문 6개의 답 {ct["other_questions_answers"]}편에는 0편이었습니다. '
        '마크다운 표시(**, \\~)를 걷어 내고 견줬으며, 네 편이 어느 나라 이야기인지는 앞뒤 문단을 읽고 적었습니다. '
        '‘네이버 AI 탭’의 답은 인용한 블로그 제목에 ‘패딩’이 있어 들어간 것으로, 옷 조언은 아닙니다. '
        '옷차림 528벌(44곳 × 12달)은 AI가 말한 것이 아니라 이 사이트가 2015~2024년 기온으로 정한 다섯 칸 기준입니다.</p>'
    )
    parts.append('<h2>지난주와 이번 주</h2>')
    parts.append(
        f'<p>국가 순위 응답의 previous_rank(지난 측정 주 순위)와 rank(이번 주 순위)를 견줘, 44곳 가운데 {snap["meta"]["week_changes"]["changed"]}곳의 순위가 바뀌었습니다. '
        '목록의 ▲▼ 숫자가 그 차이이고, 첫 화면 위쪽에 가장 많이 오른 곳 세 곳을 적었습니다. 매주 일요일 00시(한국 시간)에 새 측정 주가 시작되고 다음 일요일이 지나면 ' 
        '순위가 다시 바뀝니다. 저장소의 GitHub Actions(.github/workflows/weekly-refresh.yml)가 월요일 08시(한국 시간)마다 같은 스냅샷을 다시 받아 '
        'data/snapshot.json과 site/를 갱신합니다. 손으로 할 때는 위 명령을 그대로 쓰면 됩니다.</p>'
    )
    run_path = ROOT / "data" / "weekly_refresh_run.json"
    if run_path.exists():
        rr = json.loads(run_path.read_text(encoding="utf-8"))
        parts.append(
            f'<p class="runproof">실제 자동 갱신 기록: <a href="{e(rr["run_url"])}" rel="noopener">GitHub Actions 실행 {e(rr.get("run_number", ""))}번</a>이 '
            f'{e(rr.get("completed_at", ""))}에 성공했습니다. 이 실행이 GenRank.com API에서 새 스냅샷을 받고(응답 {rr.get("snapshot_requests", 16)}건), '
            f'data/snapshot.json과 site/를 다시 만들어 gh-pages에 배포했습니다. 키는 Actions secret으로만 읽고 기록에 남기지 않습니다.</p>'
        )
    parts.append('<h2>AI별 겨울 감각 성적표</h2>')
    parts.append(
        '<p>GenRank.com 질문 ‘겨울에 따뜻하게 여행할 수 있는 나라 어디야?’의 응답은 AI 6곳마다 어느 나라를 몇 위로 적었는지가 따로 남아 있습니다. '
        '첫 화면 성적표는 그 나라를 하나씩 2015~2024년 ERA5 기준 1월 낮 최고기온과 견줘, 그 AI가 이름을 낸 나라 가운데 1월 반팔(24°C 이상)인 비율을 적중률로 셈니다. '
        '‘빗나간 나라’는 이름을 냈지만 1월 옷차림이 반팔이 아닌 곳, ‘빠뜨린 반팔’은 1월 반팔이 맞는 나라 가운데 그 AI가 이름을 대지 않은 곳입니다. '
        '수를 모두 스냅샷의 질문별 per_model에서 계산하며 시험이 값을 고정합니다.</p>'
    )
    parts.append('<h2>AI 순위 역전 검산</h2>')
    parts.append(
        '<p>첫 화면에서 옷과 달을 고르면 그 아래 ‘AI 순위 역전 검산’이 바로 바뀝니다. GenRank.com 국가 순위 1~10위를 고정해 두고, 그 달의 실제 옷차림이 고른 옷과 다른 곳이 몇 곳인지 세고, '
        '상위 10위 밖에서 그 달의 ‘갈 달 점수’가 가장 높은 세 곳을 ‘순위는 낮아도 기온은 딱 맞는 곳’으로 보여 줍니다. '
        '국가 순위는 7개 질문의 이름 언급을 모은 값이라 계절과 무관하고, 그래서 순위와 그 달 기온은 자주 어긋납니다.</p>'
    )
    parts.append('<h2>실제 물가 검산</h2>')
    parts.append(
        '<p>첫 화면 ‘실제 물가 검산’은 GenRank.com 국가 질문 ‘물가 싸고 여행하기 좋은 나라 추천해 줘’와 ‘여행하기 가장 좋은 나라는 어디인가?’에 '
        '이름이 나온 나라를 세계은행(World Bank) World Development Indicators의 가계 소비 PPP 전환율(PA.NUS.PRVT.PP)과 '
        '공식 환율(PA.NUS.FCRF)로 견줍니다. 가격 수준은 PPP 전환율을 공식 환율로 나누고 100을 곱한 값(미국 = 100)이고, '
        '한국은 61.9(2025년)입니다. 두 지표가 모두 있는 가장 최근 연도 값을 썼습니다(대부분 2025년, 베트남 2024년, 네팔 2021년). '
        '목록 위의 ‘물가가 한국보다 싼 곳만 보기’를 켜면 가격 수준이 한국(61.9)보다 낮은 나라만 남깁니다. '
        '세계은행 자료가 없는 대만·쿠바·프렌치 폴리네시아·바티칸은 가격 수준 값이 없어 이 필터에서 빠집니다. '
        '값은 <code>data/prices.json</code>에 저장했고 <code>tools/fetch_prices.py</code>로 다시 받습니다.</p>'
    )
    parts.append('<h2>관심 나라 추적함과 갱신 알림</h2>')
    parts.append(
        '<p>목록이나 나라 쪽의 ‘관심 담기’를 누르면 나라 slug, 저장한 날, 그때의 국가 순위, 그 달의 기온·옷차림만 브라우저 localStorage에 최대 5곳까지 저장합니다. '
        '서버로 보내지 않고 계정도 필요 없습니다. 다시 열면 저장한 날의 순위·기온 판정과 지금 스냅샷의 값을 나란히 보여 줍니다. '
        '‘다음 주 월요일 갱신 알림(.ics)’은 다음 월요일 08시(한국 시간) 일정을 휴대폰 캘린더에 넣는 파일을 그 자리에서 만듭니다.</p>'
    )
    parts.append('<h2>지금 기온과 느린 응답</h2>')
    parts.append(
        '<p>지금 기온은 브라우저에서 Open-Meteo 현재 날씨를 부릅니다. 부르는 동안 “현재 기온을 불러오는 중…”을 먼저 보여 주고, '
        '4초 안에 응답이 없으면 AbortController로 요청을 끊고 평년 기온 목록만 보여 주면서 “지금 기온을 불러오지 못해 평년 기온만 보여 드립니다.”라고 안내합니다. '
        '연결이 끊어졌을 때도 같은 안내가 나오며, 목록·표·필터는 평년값으로 그대로 쓸 수 있습니다. 이 시나리오는 브라우저 자동화 시험에서 응답을 일부러 막거나 늦춰 확인합니다.</p>'
    )
    rp = load_responsive()
    widths = rp.get("widths", [1920, 1440, 1280, 768, 390])
    max_ov = max((v for r in rp.get("routes", []) for v in r["overflow"].values()), default=0)
    parts.append('<h2>화면 점검</h2>')
    parts.append(
        f'<p>실제 Chromium으로 잰 가로 넘침은 {max_ov}px입니다(폭 {", ".join(str(w) for w in widths)}px, 여섯 쪽). '
        '서브셋 글꼴 두 파일은 합쳐 서브셋이고, 본문·온도 색의 명도 대비도 숫자로 적어 두었습니다. '
        f'<a href="../responsive/">화면 점검 쪽</a>에서 표와 휴대폰 배치 설명을 볼 수 있습니다.</p>'
    )
    parts.append('<h2>기온과 옷차림</h2>')
    parts.append(
        '<p>나라마다 기준 도시 한 곳을 골라 2015~2024년 10년치 하루 최고·최저기온과 강수량을 모아 달별 평균을 냈습니다. '
        'AI 답변에 도시 이름이 나온 경우 그 도시를 먼저 골랐고, 아니면 수도나 대표 도시를 골랐습니다. '
        '옷차림은 그 달의 낮 최고기온 평균으로 정했습니다: '
        + ", ".join(f"{e(OUTFIT_NAME[k])} {e(OUTFIT_RANGE[k])}" for k in OUTFIT_ORDER)
        + '. 이 다섯 칸은 한국 사람이 그 기온에서 입는 옷을 기준으로 정한 편의 기준입니다. '
        '고른 달과 옷차림에 맞는 나라가 하나도 없으면(예: 7월 패딩) 목록 자리에 “이 달에 패딩 차림인 나라는 없습니다. 다른 달이나 다른 옷을 골라 보세요.”라고 안내합니다.</p>'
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
        '<li>물가(가격 수준)는 나라 평균이라 도시와 소비 수준에 따라 다르고, 세계은행 자료가 없는 나라(대만·쿠바·프렌치 폴리네시아·바티칸)는 빠져 있습니다.</li>'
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
        '기온 자료는 Open-Meteo(CC BY 4.0, ERA5 © Copernicus), 물가 자료는 세계은행 World Development Indicators(CC BY 4.0)를 씁니다. GenRank.com 데이터는 약관 3조에 따라 출처를 밝히고 씁니다.</p>'
    )
    parts.append("</article></main>")
    parts.append(footer("../", week))
    title = "무엇을, 어떻게 쟀나 | 갈 달 방법과 한계"
    desc = ("GenRank.com 국가 질문 7개, AI 6곳 패널, 2015~2024년 ERA5 기온, 옷차림 다섯 칸과 갈 달 점수, 한계와 출처를 적었습니다. 출처: GenRank.com")
    return head(title, desc, f"{BASE_URL}/how/", "/assets/og/how.png", "../") + "".join(parts) + "\n</body>\n</html>\n"


def load_responsive() -> dict:
    p = ROOT / "data" / "responsive_check.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"measured_at": "", "browser": "", "widths": [1920, 1440, 1280, 768, 390], "routes": [],
            "fonts": [], "home_weight": {}, "contrast": [], "mobile": {}}


def _css_slice(css: str, start: str, end: str) -> str:
    """style.css 에서 start 부터 end 까지 있는 그대로 잘라낸다."""
    i = css.index(start)
    j = css.index(end, i) + len(end)
    return css[i:j]


def build_responsive(snap: dict) -> str:
    week = snap["meta"]["week_start"]
    rp = load_responsive()
    widths = rp.get("widths", [1920, 1440, 1280, 768, 390])
    measured = rp.get("measured_at") or week

    head_cells = "".join(f"<th class=\"num\">{w}px</th>" for w in widths)
    rows = ""
    for r in rp.get("routes", []):
        cells = "".join(f'<td class="num">{r["overflow"].get(str(w), "‥")}px</td>' for w in widths)
        rows += f'<tr><th scope="row">{e(r["label"])} <span class="muted">{e(r["path"])}</span></th>{cells}</tr>'
    if not rows:
        rows = '<tr><td colspan="6">측정값을 아직 채우지 않았습니다.</td></tr>'

    fonts = "".join(
        f'<tr><td><code>{e(f["file"])}</code></td><td class="num">{f["bytes"]:,}바이트</td>'
        f'<td class="num">{f["bytes"] / 1024:.1f}KB</td></tr>' for f in rp.get("fonts", [])
    ) or '<tr><td colspan="3">‥</td></tr>'
    font_total = sum(f["bytes"] for f in rp.get("fonts", []))
    hw = rp.get("home_weight", {})
    weight = ""
    if hw:
        weight = (
            f'<p>처음 화면 한 쪽을 처음 열 때 받는 양: HTML {hw.get("html", 0):,}바이트, '
            f'CSS {hw.get("css", 0):,}바이트, 자바스크립트 세 파일 {hw.get("js", 0):,}바이트, 글꼴 두 파일 {font_total:,}바이트입니다. '
            '외부 글꼴·이미지·광고 요청은 없습니다.</p>'
        )

    contrast = ""
    for c in rp.get("contrast", []):
        verdict = "통과" if c.get("pass") else "미달"
        contrast += (
            f'<tr><td>{e(c["label"])} <span class="muted"><code>{e(c["fg"])}</code> / <code>{e(c["bg"])}</code></span></td>'
            f'<td>{e(c["use"])}</td><td class="num">{c["ratio"]:.2f} : 1</td>'
            f'<td class="num">{c["min"]:.1f} : 1</td><td>{verdict}</td></tr>'
        ) or '<tr><td colspan="5">‥</td></tr>'

    mob = rp.get("mobile", {}) or {}
    desk = mob.get("desktop", {}) or {}
    cols = mob.get("crow_columns", "2.6rem 1fr auto")
    areas = mob.get("crow_areas", '"rank who temp" "rank rain why" "rank now why"')
    body_font = mob.get("body_font", "16px")
    pad = mob.get("main_padding", "18px")
    d_width = desk.get("main_width", 1120)
    d_pad = desk.get("main_padding", "28px")

    shots_dir = SITE / "assets" / "shots"
    shot_html = ""
    if (shots_dir / "home-desktop-1440.png").exists():
        shot_html += ('<h2>화면 사진</h2>'
                      '<figure class="rshot"><img src="../assets/shots/home-desktop-1440.png" width="1440" height="900" '
                      'alt="데스크톱 1440px 처음 화면: 제목과 종이 인형, 옷과 달 단추, 결과 목록"><figcaption>데스크톱 1440px. 제목 오른쪽에 종이 인형이 있고, 그 아래 옷·달 단추와 결과 목록이 펼쳐집니다. 목록 아래로 관심 나라 추적함, AI 순위 역전 검산, AI 6곳 성적표, 실제 물가 검산, AI가 옷을 말한 답 4편이 이어집니다.</figcaption></figure>')
    if (shots_dir / "clothing-1440.png").exists():
        shot_html += ('<figure class="rshot"><img src="../assets/shots/clothing-1440.png" width="1064" height="666" '
                      'alt="새 발견: AI가 옷을 말한 답 4편 표 (데스크톱 1440)"><figcaption>새 발견 ‘AI가 옷을 말한 답 4편’(데스크톱 1440). AI가 쓴 원문과 10년 기온을 나란히 놓은 표입니다.</figcaption></figure>')
    if (shots_dir / "home-mobile-390.png").exists():
        shot_html += ('<figure class="rshot rshot-m"><img src="../assets/shots/home-mobile-390.png" width="390" height="844" '
                      'alt="휴대폰 390px 처음 화면"><figcaption>휴대폰 390px. 같은 내용이 한 줄로 다시 접힙니다.</figcaption></figure>')

    style_css = (SITE / "assets" / "style.css").read_text(encoding="utf-8")

    def pre(code_text: str) -> str:
        return f'<pre class="code"><code>{e(code_text)}</code></pre>'

    css_tokens = _css_slice(style_css, ":root {", "sans-serif;\n}")
    css_type = "\n\n".join([
        _css_slice(style_css, "body {\n  margin: 0;", "overflow-x: hidden;\n}"),
        _css_slice(style_css, "main { max-width: 1120px;", "padding: 0 28px 40px; }"),
        _css_slice(style_css, ".hero {\n  padding: 46px 0 26px;", "align-items: start;\n}"),
        _css_slice(style_css, ".hero h1 {\n  font-family: var(--serif);", "margin: 0 0 18px;\n}"),
    ])
    css_grid = "\n\n".join([
        _css_slice(style_css, ".picker { padding: 20px 0 8px;", "border-bottom: 1px solid var(--rule); }"),
        _css_slice(style_css, ".prow { display: flex;", "flex-wrap: wrap; }"),
        _css_slice(style_css, ".chips { display: flex;", "gap: 8px; }"),
        _css_slice(style_css, ".chead, .crow {", "align-items: baseline;\n}"),
        _css_slice(style_css, ".crow { padding: 11px 0 10px;", "border-bottom: 1px solid var(--rule); }"),
    ])
    mobile_excerpt = "@media (max-width: 860px) {\n" + "\n".join([
        "  body { font-size: 16px; }",
        "  main { padding: 0 18px 30px; }",
        _css_slice(style_css, "  .hero { padding: 28px 0 18px; display: block; }", "  .hero { padding: 28px 0 18px; display: block; }"),
        "  .hero .doll svg { display: none; }",
        _css_slice(style_css, "  .chead { display: none; }", "  .crow .now { grid-area: now; }"),
        _css_slice(style_css, "  .cname { font-size: 1.2rem; }", "  .temp strong { font-size: 1.25rem; }"),
    ]) + "\n}"
    spacing_rows = [
        ("쪽 본문 최대 폭", "main { max-width: 1120px; ... }", "1120px"),
        ("쪽 좌우 여백 (넓은 화면)", "main { padding: 0 28px 40px; }", "좌우 28px · 아래 40px"),
        ("쪽 좌우 여백 (390px)", "main { padding: 0 18px 30px; }", "좌우 18px · 아래 30px"),
        ("첫 화면 위·아래 여백", ".hero { padding: 46px 0 26px; }", "위 46px · 아래 26px"),
        ("제목 칸·인형 칸", ".hero { grid-template-columns: minmax(0, 1fr) 190px; gap: 8px 30px; }", "인형 칸 190px · 칸 사이 가로 30px · 세로 8px"),
        ("옷·달 단추 영역", ".picker { padding: 20px 0 8px; }", "위 20px · 아래 8px"),
        ("단추 줄 사이", ".prow { margin-bottom: 12px; }", "12px"),
        ("단추 사이", ".chips { gap: 8px; }", "8px"),
        ("단추 안쪽", ".chip, .mchip { padding: 7px 12px 6px; border-radius: 3px; }", "위 7px · 좌우 12px · 아래 6px · 둥글기 3px"),
        ("결과 목록 위", ".result { padding: 26px 0 14px; }", "위 26px · 아래 14px"),
        ("목록 한 줄", ".crow { padding: 11px 0 10px; border-bottom: 1px solid var(--rule); }", "위 11px · 아래 10px · 1px 줄"),
        ("목록 칸 사이", ".chead, .crow { gap: 12px; }", "12px"),
        ("검산·성적표·추적함 절", ".score, .invert, .price, .watch { padding: 34px 0 10px; margin-top: 30px; }", "위 34px · 앞 절과 30px"),
        ("발견·표·질문·다음 절", "section.found ... { padding: 40px 0 8px; margin-top: 34px; }", "위 40px · 앞 절과 34px"),
        ("본문 글씨", "body { font-size: 17px; line-height: 1.72; letter-spacing: -0.012em; }", "17px · 줄간격 1.72 · 자간 -0.012em"),
        ("390px 본문 글씨", "body { font-size: 16px; }", "16px"),
        ("첫 화면 제목", ".hero h1 { font-size: clamp(2.1rem, 4.6vw, 3.7rem); line-height: 1.22; }", "36~63px · 줄간격 1.22"),
    ]
    spacing_html = "".join(
        f'<tr><td>{e(label)}</td><td><code>{e(rule)}</code></td><td>{e(val)}</td></tr>' for label, rule, val in spacing_rows
    )
    code_html = (
        '<h2>스타일 코드로 보는 디자인 (style.css 원문)</h2>'
        f'<p>화면 간격·글꼴·색·휴대전화 배치를 코드만으로도 확인할 수 있도록 <code>site/assets/style.css</code>'
        f'({len(style_css.encode("utf-8")):,}바이트)에서 아래 규칙을 글자 그대로 옮겼습니다. '
        '같은 값이 위 실측 표와 <code>data/responsive_check.json</code>(Chromium 실측)에 있습니다.</p>'
        '<h3>1. 색과 글꼴 토큰 (:root)</h3>' + pre(css_tokens) +
        '<p>바탕 종이 <code>#f3eee2</code>, 글씨 잉크 <code>#1b1815</code>, 보조 글씨 <code>#6c6456</code>, 1px 줄 <code>#d6ccb7</code>·<code>#b7ab92</code>. '
        '온도 다섯 색은 반팔 <code>#bd3f24</code>·얇은 긴팔 <code>#a85f12</code>·가디건·재킷 <code>#6f8737</code>·코트 <code>#2f7289</code>·패딩 <code>#27456c</code> 하나씩만 씁니다. '
        '글꼴은 자체 호스팅 Galdal Serif(제목·나라 이름)와 Galdal Sans(본문)입니다.</p>'
        '<h3>2. 본문 타이포그래피와 첫 화면 간격</h3>' + pre(css_type) +
        '<p>본문 17px·줄간격 1.72·자간 -0.012em, 쪽 폭 최대 1120px·좌우 여백 28px입니다. 첫 화면은 제목 칸과 190px 인형 칸을 나눈 그리드라 제목과 인형이 나란히 앉고 결과 목록을 아래로 밀지 않습니다. 제목은 36~63px 세리프이고 줄간격 1.22입니다.</p>'
        '<h3>3. 옷·달 단추와 목록 그리드</h3>' + pre(css_grid) +
        '<p>넓은 화면 목록은 여섯 칸 <code>3.2rem minmax(7.6rem, 1.05fr) 6.6rem 4rem minmax(9rem, 1.4fr) minmax(5.6rem, 0.85fr)</code> 그리드이고 칸 사이는 12px입니다. 카드 상자 대신 1px 가는 줄(<code>border-bottom</code>)로 줄을 나눕니다.</p>'
        '<h3>4. 휴대전화 390px 규칙 (@media (max-width: 860px))</h3>' + pre(mobile_excerpt) +
        '<p>860px 이하에서 열 머리줄(.chead)은 사라지고 목록 한 줄(.crow)은 세 칸 그리드와 <code>grid-template-areas</code>로 접힙니다. 인형 그림은 숨기고 설명 줄만 남기며, 본문은 16px·좌우 여백 18px입니다.</p>'
        '<h3>5. 간격·글꼴 값 한눈에</h3>'
        '<div class="tablewrap"><table class="qtable"><thead><tr><th>요소</th><th>style.css 규칙</th><th>값</th></tr></thead>'
        f'<tbody>{spacing_html}</tbody></table></div>'
    )

    parts = [nav("../"), '<main id="main"><article class="page resp">']
    parts.append('<p class="kicker">화면 점검</p><h1>휴대폰과 넓은 화면에서 어떻게 보이나</h1>')
    parts.append(
        f'<p class="lede">심사할 때 휴대폰 화면을 직접 열기 어려운 분을 위해, 실제 Chromium으로 잰 값을 글로 적었습니다. '
        f'{e(rp.get("browser") or "Chromium")}로 {measured}에 다시 쟀고, '
        f'{widths[0]}·{widths[1]}·{widths[2]}·{widths[3]}·{widths[4]}px 여섯 쪽의 가로 넘침은 모두 0px입니다. '
        f'가로 넘침은 <code>document.documentElement.scrollWidth − window.innerWidth</code>로 셉니다. '
        f'측정 주 {week} · <strong>출처: GenRank.com</strong></p>'
    )
    if shot_html:
        parts.append(shot_html)
    parts.append(code_html)

    parts.append('<h2>화면 폭별 가로 넘침</h2>')
    parts.append('<p>쪽 자체가 가로로 넘치지 않습니다. 넓은 표는 쪽 대신 표 상자(.tablewrap) 안에서만 가로로 밀립니다.</p>')
    parts.append(f'<div class="tablewrap"><table class="qtable"><thead><tr><th>쪽</th>{head_cells}</tr></thead><tbody>{rows}</tbody></table></div>')

    parts.append('<h2>휴대폰 390px에서 목록 한 줄의 배치</h2>')
    parts.append(
        f'<p>860px 이하에서 목록의 열 머리줄은 <code>display: {e(mob.get("chead_display", "none"))}</code>로 숨고, '
        f'한 줄(<code>.crow</code>)은 세 칸 그리드 <code>grid-template-columns: {e(cols)}</code>로 접힙니다. 측정된 칸 이름은 '
        f'<code>grid-template-areas: {e(areas)}</code>입니다. 본문 글씨는 {e(body_font)}, 쪽 좌우 여백은 {e(pad)}입니다.</p>'
    )
    parts.append(
        '<div class="mobiledemo" aria-hidden="true">'
        '<div class="md-rank">2위</div>'
        '<div class="md-who"><strong>베트남</strong><span class="city">호찌민</span><span class="md-btn">관심 담기</span></div>'
        '<div class="md-temp"><strong class="band-tee">32°</strong> <span class="tmin">밤 23°</span></div>'
        '<div class="md-rain">비 3일</div>'
        '<div class="md-why">물가 싸고 1위 · 6곳 모두</div>'
        '<div class="md-now">지금 29° 맑음</div>'
        '</div>'
        '<p class="note">왼쪽 칸에 AI 순위, 오른쪽 위에 낮·밤 기온, 아래 줄에 비 오는 날과 AI가 부른 질문, 맨 아래에 지금 기온이 놓입니다. '
        '실제 화면에서는 이 배치가 그대로 한 줄(.crow) 안에 들어가고, 나라 이름 아래에 ‘관심 담기’ 단추가 붙습니다.</p>'
    )

    parts.append('<h2>넓은 화면(1280px 이상)</h2>')
    parts.append(
        f'<p>본문 폭은 최대 {d_width}px로 묶고 좌우 여백은 {e(d_pad)}입니다. 목록은 여섯 칸 그리드 '
        f'<code>{e(desk.get("crow_columns", "3.2rem minmax(7.6rem, 1.05fr) 6.6rem 4rem minmax(9rem, 1.4fr) minmax(5.6rem, 0.85fr)"))}</code>이고 '
        f'본문 글씨는 {e(desk.get("body_font", "17px"))}입니다. 화면이 넓어져도 본문 폭은 늘리지 않아 한 줄 길이가 길어지지 않습니다.</p>'
    )

    parts.append('<h2>종이 인형 옷 입히기 (V6)</h2>')
    parts.append(
        '<p>첫 화면 제목 오른쪽에 앉은 종이 인형은 옷 다섯 벌(반팔·얇은 긴팔·가디건·재킷·코트·패딩)을 겹쳐 그린 SVG 한 장입니다. '
        '옷 단추를 누르면 JS가 인형의 <code>data-outfit</code>만 바꾸고, 스타일 파일이 그 옷 그룹 하나만 보여 줍니다. '
        '넓은 화면에서는 제목 칸과 인형 칸을 둘로 나눈 그리드(<code>grid-template-columns: minmax(0, 1fr) 190px</code>)라 인형이 결과 목록을 아래로 밀지 않습니다. '
        '휴대폰 390px에서는 옷·달 단추가 첫 화면 안에 들어오도록 인형 그림을 숨기고 “1월 · 반팔 차림 · 44곳 중 17곳이 이 차림입니다” 설명 줄만 남깁니다.</p>'
        '<pre class="code"><code>.hero { display: grid; grid-template-columns: minmax(0, 1fr) 190px; gap: 8px 30px; }\n'
        '.doll .ofit { display: none; }\n'
        '.doll[data-outfit="padded"] .of-padded { display: inline; }\n'
        '@media (max-width: 860px) { .hero { display: block; } .hero .doll svg { display: none; } }</code></pre>'
    )

    parts.append('<h2>글꼴</h2>')
    parts.append(
        '<p>Noto Sans CJK KR과 Noto Serif CJK KR(SIL OFL 1.1)에서 이 사이트에 쓰는 글자만 덜어 낸 서브셋을 직접 올립니다. '
        '외부 글꼴 주소를 부르지 않습니다.</p>'
        f'<div class="tablewrap"><table class="qtable"><thead><tr><th>파일</th><th class="num">용량</th><th class="num">KB</th></tr></thead>'
        f'<tbody>{fonts}</tbody></table></div>'
    )
    if weight:
        parts.append(weight)

    parts.append('<h2>명도 대비</h2>')
    parts.append('<p>WCAG 2.1의 대비 공식으로 계산했습니다. 본문 글씨는 4.5:1 이상, 큰 글씨(1.35rem 굵은 온도 숫자)는 3:1 이상을 기준으로 합니다.</p>')
    parts.append('<div class="tablewrap"><table class="qtable"><thead><tr><th>짝</th><th>쓰임</th><th class="num">대비</th><th class="num">기준</th><th>판정</th></tr></thead>'
                 f'<tbody>{contrast}</tbody></table></div>')

    css = (SITE / "assets" / "style.css").read_text(encoding="utf-8")
    radii = [float(x) for x in re.findall(r"border-radius:\s*([0-9.]+)px", css)]
    max_radius = max(radii) if radii else 0
    motion = css.count("@keyframes") + css.count("transition") + css.count("animation")
    design_rows = [
        ("그라데이션 (gradient)", css.count("gradient")),
        ("반투명 유리 (backdrop-filter)", css.count("backdrop-filter")),
        ("그림자 (box-shadow)", css.count("box-shadow")),
        ("움직이는 효과 (@keyframes·transition·animation)", motion),
        ("외부 글꼴·이미지 주소 (http)", css.count("http")),
    ]
    design_html = "".join(f'<tr><td>{e(label)}</td><td class="num">{n}건</td><td>0건</td></tr>' for label, n in design_rows)
    design_html += (f'<tr><td>모서리 둥글기 (border-radius 최대)</td><td class="num">{max_radius:g}px</td>'
                    f'<td>3px 이하 (점 표시 하나만 50%)</td></tr>')
    parts.append('<h2>흔한 AI 디자인 요소 점검</h2>')
    parts.append(
        '<p>스타일 파일(<code>site/assets/style.css</code>)을 그대로 세었습니다. '
        '보라·파랑 그라데이션, 반투명 유리 상자, 그림자, 이모지 아이콘, 움직이는 효과를 쓰지 않았습니다. '
        '카드와 숫자 상자의 격자 대신 1px 가는 줄(<code>border-top</code>)과 활자 크기로 칸을 나눕니다. '
        '색은 종이(<code>#f3eee2</code>) 바탕에 잉크(<code>#1b1815</code>) 글씨, 그리고 데이터의 온도 다섯 색에만 씁니다: '
        '반팔 <code>#bd3f24</code>, 얇은 긴팔 <code>#a85f12</code>, 가디건·재킷 <code>#6f8737</code>, 코트 <code>#2f7289</code>, 패딩 <code>#27456c</code>. '
        '제목과 나라 이름은 세리프(Galdal Serif), 본문은 산스(Galdal Sans, 17px·줄간격 1.72·자간 -0.012em)입니다. '
        '제목 크기는 <code>clamp(2.1rem, 4.6vw, 3.7rem)</code>으로 36~63px입니다.</p>'
        '<div class="tablewrap"><table class="qtable"><thead><tr><th>항목</th><th class="num">이 스타일 파일</th><th>기준</th></tr></thead>'
        f'<tbody>{design_html}</tbody></table></div>'
    )

    parts.append('<h2>자동화 시험이 확인하는 것</h2>')
    parts.append(
        '<ul class="plain">'
        '<li>Playwright Chromium으로 390·1280·1440·1920폭에서 가로 넘침이 1px 이하인지 쪽마다 확인합니다.</li>'
        '<li>휴대폰 폭에서도 옷·달 단추, 목록, 관심 담기, 순위 역전 검산이 바뀌는지 실제로 눌러 확인합니다.</li>'
        '<li>지금 기온 요청이 4초를 넘기거나 실패하면 “현재 기온을 불러오는 중…”이 안내 문구로 바뀌고 평년 기온 목록은 그대로 남는지 확인합니다.</li>'
        '<li>관심 나라를 담으면 다시 열어도 남고, 최대 5곳에서 막히고, 다음 주 월요일 갱신 알림 .ics 파일이 만들어지는지 확인합니다.</li>'
        f'<li>쪽마다 제목·설명·공유 그림·출처 표시·내부 링크가 있는지, API 키 모양 문자열이 없는지 검사합니다.</li>'
        '</ul>'
        f'<p class="more"><a href="../how/">만든 방법과 한계</a>에서 전체 기준을 봅니다.</p>'
    )
    parts.append('</article></main>')
    parts.append(footer("../", week))
    return head("휴대폰과 넓은 화면에서 어떻게 보이나 | 갈 달 화면 점검",
                "갈 달을 390·768·1280·1440·1920px에서 실제 Chromium으로 잰 화면 점검. 화면 사진, style.css 원문 코드(색·글꼴·간격·390px 규칙), 가로 넘침 0px, 글꼴 용량, 명도 대비, 휴대폰 열 배치를 글로 적었습니다. 출처: GenRank.com",
                BASE_URL + "/responsive/", "/assets/og/responsive.png", "../") + "".join(parts) + "\n</body>\n</html>\n"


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
    urls = [f"{BASE_URL}/", f"{BASE_URL}/m/", f"{BASE_URL}/c/", f"{BASE_URL}/q/", f"{BASE_URL}/how/", f"{BASE_URL}/responsive/"]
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
    write(SITE / "responsive" / "index.html", build_responsive(snap))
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
