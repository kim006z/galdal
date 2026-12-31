#!/usr/bin/env python3
"""GenRank.com 스냅샷(tools/raw/genrank)과 기후 평년(tools/raw/climate)을 합쳐
data/snapshot.json 하나로 만든다.

실행: python3 tools/build_data.py
"""
from __future__ import annotations

import json
import re
import sys
import time
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from countries import COUNTRIES, ISO3, MONTHS, OUTFITS, outfit_for, round_half  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "tools" / "raw" / "genrank"
CLIMATE = ROOT / "tools" / "raw" / "climate"
PRICES = ROOT / "data" / "prices.json"
OUT = ROOT / "data" / "snapshot.json"

GENRANK = "https://www.genrank.com"
KO = GENRANK + "/ko-kr"

MODEL_LABELS = {
    "openai/gpt-6-luna": "GPT-6 Luna",
    "serpapi/naver-ai-overview": "네이버 AI 브리핑",
    "anthropic/claude-haiku-5.5": "Claude Haiku 5.5",
    "google/gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
    "serpapi/google-ai-overview": "구글 AI 개요",
    "serpapi/naver-ai-mode": "네이버 AI 탭",
}

QUESTION_LABELS = {
    "travel-countries-best-general-5": "겨울 따뜻",
    "travel-countries-best-general-4": "물가 싸고",
    "travel-countries-best-general-3": "효도여행",
    "travel-countries-best-general-2": "첫 해외여행",
    "travel-countries-best-general-6": "신혼여행",
    "travel-countries-best-general": "역사와 문화",
    "countries-visit-ko": "가장 좋은 나라",
}
QUESTION_ORDER = [
    "travel-countries-best-general-5",
    "travel-countries-best-general-4",
    "travel-countries-best-general-3",
    "travel-countries-best-general-2",
    "travel-countries-best-general-6",
    "travel-countries-best-general",
    "countries-visit-ko",
]

MONTH_DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

# AI 답변 원문에서 시기(달, 계절, 건기·우기, 시즌)를 말했는지 세는 정규식
SEASON_RE = re.compile(r"(\d{1,2}\s*월|겨울|여름|봄|가을|건기|우기|시즌|성수기|비수기|단풍|벚꽃|연중|사계절)")

# AI 답변 원문에서 옷(복장)을 말했는지 세는 정규식. 낱말 그대로만 센다.
CLOTHING_RE = re.compile(r"(옷|반팔|긴팔|패딩|코트|가디건|자켓|재킷|겉옷)")

# 옷 낱말이 나온 답 4편에서, 그 문장이 어느 나라 이야기인지와 확인한 문장을 적어 둔다.
# quote 는 답변 원문에 그대로 들어 있는 문장(조각)이어야 한다.
CLOTHING_CONTEXT = {
    ("travel-countries-best-general-5", "google/gemini-3.5-flash-lite"): {
        "where": "대만",
        "slug": "대만",
        "quote": "두꺼운 패딩을 벗어던지고 가벼운 자켓이나 가디건 차림으로 여행할 수 있으며",
        "kind": "옷 조언",
    },
    ("travel-countries-best-general-5", "serpapi/google-ai-overview"): {
        "where": "베트남 남부(푸꾸옥)",
        "slug": "베트남",
        "quote": "남부 쪽은 겨울에도 비교적 온화해 가벼운 옷차림이 가능합니다",
        "kind": "옷 조언",
    },
    ("travel-countries-best-general-5", "serpapi/naver-ai-overview"): {
        "where": "태국 치앙마이",
        "slug": "태국",
        "quote": "낮에는 29~33도 정도로 따뜻하지만 아침저녁으로는 쌀쌀하여 겉옷이 필요합니다",
        "kind": "옷 조언",
    },
    ("travel-countries-best-general-5", "serpapi/naver-ai-mode"): {
        "where": "인용한 블로그 제목",
        "slug": None,
        "quote": "패딩 벗고 떠나자!",
        "kind": "인용 제목",
    },
}


def normalize_quote(text: str) -> str:
    """마크다운 이스케이프(\\~)와 굵은글씨(**), 곧은따옴표를 걷어 내고 견준다."""
    text = text.replace("\\~", "~").replace("**", "")
    text = text.replace("&quot;", '"').replace("“", '"').replace("”", '"')
    text = re.sub(r"\s*~\s*", "~", text)
    return re.sub(r"\s+", " ", text).strip()


def load(name: str) -> dict:
    return json.loads((RAW / f"{name}.json").read_text(encoding="utf-8"))


def month_rain_days(frac: float, month: int) -> int:
    return round_half(frac * MONTH_DAYS[month - 1])


def comfort_score(tmax: float, rain_days: int) -> float:
    """여행하기 좋은 달 점수. 낮 최고 24°C 안팎일수록, 비 오는 날이 적을수록 높다."""
    temp_pen = abs(tmax - 24.0) * 1.6
    if tmax < 8 or tmax > 36:
        temp_pen += 20
    rain_pen = max(0, rain_days - 4) * 1.9
    return round(100 - temp_pen - rain_pen, 1)


def main() -> int:
    models = load("models")
    runs = load("runs")
    ranks_countries = load("rankings_countries")
    cat_countries = load("category_countries")
    questions_countries = load("questions_countries")
    ranks_booking = load("rankings_booking")
    ranks_airlines = load("rankings_airlines")
    questions_booking = load("questions_booking")
    manifest = json.loads((RAW / "manifest.json").read_text(encoding="utf-8"))
    prices = json.loads(PRICES.read_text(encoding="utf-8")) if PRICES.exists() else None

    week_start = ranks_countries["week_start"]
    prev_week = ranks_countries["previous_week"]
    latest_run = next((r for r in runs["runs"] if r["scope"] == "national" and r["status"] == "completed"), None)

    # 국가 이름·slug·식별자
    rank_by_slug = {r["slug"]: r for r in ranks_countries["rankings"]}
    display = {c[2]: c[1] for c in COUNTRIES}
    city_of = {c[2]: c for c in COUNTRIES}

    # 질문별 답변 요약
    questions = []
    country_questions: dict[str, list[dict]] = {c[2]: [] for c in COUNTRIES}
    for slug in QUESTION_ORDER:
        q = load(f"q_{slug}")
        text = q["question"]["text"]
        q_week = q.get("week_start")
        models_order = [m["model_id"] for m in q.get("models", [])] or list(MODEL_LABELS)
        per_entity: dict[str, dict] = {}
        for resp in q["responses"]:
            mid = resp["model_id"]
            for ent in resp.get("entities", []):
                key = ent["slug"]
                if key not in per_entity:
                    per_entity[key] = {
                        "slug": key, "id": ent["id"], "genrank_name": ent["name"],
                        "best_rank": ent["rank"], "models_named": 0, "per_model": {},
                    }
                row = per_entity[key]
                row["best_rank"] = min(row["best_rank"], ent["rank"])
                row["models_named"] += 1
                row["per_model"][mid] = min(row.get("per_model", {}).get(mid, 99), ent["rank"])
        items = []
        for slug_c in per_entity:
            if slug_c not in display:  # 나라가 아닌 엔티티(Grab, 파파고, 유럽 등)는 뺀다
                continue
            row = per_entity[slug_c]
            r = rank_by_slug.get(slug_c)
            item = {
                "slug": slug_c,
                "name": display[slug_c],
                "genrank_name": row["genrank_name"],
                "best_rank": row["best_rank"],
                "models_named": row["models_named"],
                "per_model": {MODEL_LABELS.get(k, k): v for k, v in sorted(
                    row["per_model"].items(),
                    key=lambda kv: models_order.index(kv[0]) if kv[0] in models_order else 99)},
                "category_rank": r["rank"] if r else None,
                "category_previous_rank": r["previous_rank"] if r else None,
            }
            items.append(item)
            country_questions[slug_c].append({
                "slug": slug, "text": text, "label": QUESTION_LABELS[slug],
                "best_rank": row["best_rank"], "models_named": row["models_named"],
                "per_model": item["per_model"],
                "url": f"{KO}/q/{slug}",
            })
        items.sort(key=lambda x: (x["best_rank"], -x["models_named"], x["name"]))
        season_models = [MODEL_LABELS.get(r["model_id"], r["model_id"]) for r in q["responses"] if SEASON_RE.search(r.get("response_text", ""))]
        clothing_hits = [r for r in q["responses"] if CLOTHING_RE.search(r.get("response_text", ""))]
        clothing_models = [MODEL_LABELS.get(r["model_id"], r["model_id"]) for r in clothing_hits]
        questions.append({
            "slug": slug,
            "season": {"mentioned": len(season_models), "total": len(q["responses"]), "models": season_models},
            "clothing": {"mentioned": len(clothing_models), "total": len(q["responses"]), "models": clothing_models},
            "label": QUESTION_LABELS[slug],
            "text": text,
            "week_start": q_week,
            "url": f"{KO}/q/{slug}",
            "n_countries": len(items),
            "models": [{"id": m["model_id"], "name": MODEL_LABELS.get(m["model_id"], m["name"]),
                        "api_name": m["name"], "weight": m["weight"]} for m in q.get("models", [])],
            "items": items,
        })

    # AI 답변 42편의 글자 수와, 옷 낱말이 나온 답 4편의 문장 확인
    clothing_chars = 0
    clothing_quotes = []
    for slug in QUESTION_ORDER:
        q_raw = load(f"q_{slug}")
        for resp in q_raw["responses"]:
            text = resp.get("response_text", "")
            clothing_chars += len(text)
            if not CLOTHING_RE.search(text):
                continue
            ctx = CLOTHING_CONTEXT.get((slug, resp["model_id"]))
            assert ctx is not None, (slug, resp["model_id"])
            assert normalize_quote(ctx["quote"]) in normalize_quote(text), (slug, resp["model_id"])
            clothing_quotes.append({
                "question_slug": slug,
                "question_label": QUESTION_LABELS[slug],
                "model_id": resp["model_id"],
                "model": MODEL_LABELS.get(resp["model_id"], resp["model_id"]),
                "where": ctx["where"],
                "slug": ctx["slug"],
                "quote": ctx["quote"],
                "kind": ctx["kind"],
            })
    # 옷 조언을 먼저, 인용 제목을 뒤에
    clothing_quotes.sort(key=lambda x: (0 if x["kind"] == "옷 조언" else 1, QUESTION_ORDER.index(x["question_slug"])))

    # 국가별 기후 + AI 근거
    countries = []
    for genrank_name, disp, slug, city, lat, lon, note in COUNTRIES:
        clim = json.loads((CLIMATE / f"{slug}.json").read_text(encoding="utf-8"))
        months = []
        for m in clim["months"]:
            rain = month_rain_days(m["rain_days"], m["month"])
            code, oname = outfit_for(m["tmax"])
            months.append({
                "month": m["month"],
                "tmax": m["tmax"], "tmin": m["tmin"],
                "rain_days": rain, "precip_mm": m["precip_mm"], "sun_h": m["sun_h"],
                "outfit": code, "outfit_name": oname,
                "score": comfort_score(m["tmax"], rain),
            })
        r = rank_by_slug[slug]
        good = [m["month"] for m in sorted(months, key=lambda x: (-x["score"], x["month"]))[:3]]
        qlist = sorted(country_questions[slug], key=lambda q: (-q["models_named"], q["best_rank"]))
        countries.append({
            "slug": slug,
            "name": disp,
            "genrank_name": genrank_name,
            "city": city,
            "city_note": note,
            "lat": lat, "lon": lon,
            "genrank": {
                "id": r["id"], "rank": r["rank"], "score": r["score"],
                "previous_rank": r["previous_rank"],
                "url": f"{KO}/e/{slug}",
            },
            "climate": {"period": clim["period"], "elevation": clim.get("elevation"), "months": months},
            "good_months": good,
            "questions": qlist,
            "price": ({"level": prices["countries"][ISO3[slug]]["level"], "year": prices["countries"][ISO3[slug]]["year"]}
                      if prices and slug in ISO3 and ISO3[slug] in prices["countries"] else None),
        })
    countries.sort(key=lambda c: c["genrank"]["rank"])

    # 지난주와 이번 주 순위 변동 (측정 주마다 다시 찾아올 이유)
    moves = []
    for c in countries:
        prev = c["genrank"]["previous_rank"]
        cur = c["genrank"]["rank"]
        if prev is not None and prev != cur:
            moves.append({"slug": c["slug"], "name": c["name"], "prev": prev, "rank": cur, "delta": prev - cur})
    risers = sorted([m for m in moves if m["delta"] > 0], key=lambda m: -m["delta"])[:3]
    fallers = sorted([m for m in moves if m["delta"] < 0], key=lambda m: m["delta"])[:3]
    week_changes = {"changed": len(moves), "total": len(countries), "risers": risers, "fallers": fallers,
                    "next_week": (date.fromisoformat(week_start) + timedelta(days=7)).isoformat()}

    # 월별 통계 (검산 문장에 쓴다)
    monthly = []
    for mi in range(12):
        counts = {code: [] for code, *_ in OUTFITS}
        for c in countries:
            mo = c["climate"]["months"][mi]
            counts[mo["outfit"]].append(c["slug"])
        monthly.append({"month": mi + 1, "counts": counts,
                        "warmest": sorted(((c["climate"]["months"][mi]["tmax"], c["slug"]) for c in countries), reverse=True)[:5]})

    booking_cat = ranks_booking["category"]
    airlines_cat = ranks_airlines["category"]
    snapshot = {
        "meta": {
            "built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "week_start": week_start,
            "previous_week": prev_week,
            "methodology_version": ranks_countries["methodology_version"],
            "latest_run": {"week_start": latest_run["week_start"], "completed_questions": latest_run["questions_completed"],
                           "completed_at": latest_run["completed_at"]} if latest_run else None,
            "genrank_base": GENRANK,
            "genrank_ko": KO,
            "attribution": "출처: GenRank.com",
            "language": "ko",
            "climate_period": "2015~2024",
            "climate_source": "ERA5 재분석 (Open-Meteo Historical Weather API)",
            "climate_license": "Open-Meteo 데이터 (CC BY 4.0, ERA5 © Copernicus)",
            "price_source": prices["source"] if prices else None,
            "price_url": prices["url"] if prices else None,
            "price_method": prices["method"] if prices else None,
            "price_fetched_at": prices["fetched_at"] if prices else None,
            "price_korea": {"level": prices["korea"]["level"], "year": prices["korea"]["year"]} if prices else None,
            "api_paths": [
                "/api/v2/categories/places-travel-countries",
                "/api/v2/categories/places-travel-countries/rankings",
                "/api/v2/categories/places-travel-countries/questions",
                "/api/v2/questions/{slug}/results (국가 질문 7개)",
                "/api/v2/categories/services-travel-booking/rankings",
                "/api/v2/categories/services-travel-airlines/rankings",
                "/api/v2/models", "/api/v2/runs",
            ],
            "snapshot_requests": len(manifest.get("requests", [])),
            "week_changes": week_changes,
            "season_total": {"mentioned": sum(q["season"]["mentioned"] for q in questions), "total": sum(q["season"]["total"] for q in questions)},
            "clothing_total": {
                "mentioned": sum(q["clothing"]["mentioned"] for q in questions),
                "total": sum(q["clothing"]["total"] for q in questions),
                "chars": clothing_chars,
                "other_questions_mentioned": sum(q["clothing"]["mentioned"] for q in questions if q["slug"] != "travel-countries-best-general-5"),
                "other_questions_answers": sum(q["clothing"]["total"] for q in questions if q["slug"] != "travel-countries-best-general-5"),
                "words": ["옷", "반팔", "긴팔", "패딩", "코트", "가디건", "자켓", "재킷", "겉옷"],
            },
            "clothing_quotes": clothing_quotes,
        },
        "models": [{"id": m["model_id"], "name": MODEL_LABELS.get(m["model_id"], m["name"]),
                    "api_name": m["name"], "provider": m["provider"], "weight": m["weight"]}
                   for m in models["models"]],
        "outfits": [{"code": c, "name": n, "range": r} for c, n, r, _, _ in OUTFITS],
        "countries": countries,
        "questions": questions,
        "monthly": monthly,
        "booking": {
            "category": {"key": booking_cat["key"], "name": booking_cat["name_ko"],
                         "url": f"{KO}/c/{booking_cat['key']}"},
            "week_start": ranks_booking["week_start"],
            "items": [{"rank": x["rank"], "name": x["name"], "slug": x["slug"], "url": f"{KO}/e/{x['slug']}"}
                      for x in ranks_booking["rankings"][:10]],
            "questions": [{"slug": q["slug"], "text": q["text"], "url": f"{KO}/q/{q['slug']}"}
                          for q in questions_booking["questions"][:7]],
        },
        "airlines": {
            "category": {"key": airlines_cat["key"], "name": airlines_cat["name_ko"],
                         "url": f"{KO}/c/{airlines_cat['key']}"},
            "week_start": ranks_airlines["week_start"],
            "items": [{"rank": x["rank"], "name": x["name"], "slug": x["slug"], "url": f"{KO}/e/{x['slug']}"}
                      for x in ranks_airlines["rankings"][:10]],
        },
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1), encoding="utf-8")
    print("countries", len(countries), "questions", len(questions), "->", OUT, OUT.stat().st_size, "bytes")
    for c in countries[:3] + countries[-2:]:
        print(c["name"], c["city"], "good", c["good_months"], [m["outfit_name"] for m in c["climate"]["months"]])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
