"""data/snapshot.json 과 도구 함수의 불변 조건을 검사한다."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from countries import COUNTRIES, OUTFITS, outfit_for, round_half  # noqa: E402
from build_data import comfort_score, month_rain_days  # noqa: E402
from build_site import inversion, winter_scorecard  # noqa: E402

SNAP = json.loads((ROOT / "data" / "snapshot.json").read_text(encoding="utf-8"))
COUNTRIES_DATA = SNAP["countries"]
BY_SLUG = {c["slug"]: c for c in COUNTRIES_DATA}
QUESTIONS = SNAP["questions"]
QUESTION_BY_SLUG = {q["slug"]: q for q in QUESTIONS}
WEEK = "2026-12-27"


def test_meta_week_and_attribution():
    meta = SNAP["meta"]
    assert meta["week_start"] == WEEK
    assert meta["previous_week"] == "2026-12-20"
    assert meta["attribution"] == "출처: GenRank.com"
    assert meta["methodology_version"] == "7.3"
    assert meta["climate_period"] == "2015~2024"
    assert "Open-Meteo" in meta["climate_source"]


def test_country_count_and_unique_slugs():
    assert len(COUNTRIES_DATA) == 44
    assert len({c["slug"] for c in COUNTRIES_DATA}) == 44
    assert len({c["name"] for c in COUNTRIES_DATA}) == 44


def test_countries_sorted_by_genrank_rank():
    ranks = [c["genrank"]["rank"] for c in COUNTRIES_DATA]
    assert ranks == sorted(ranks)
    assert len(set(ranks)) == len(ranks)


def test_every_country_has_twelve_months():
    for c in COUNTRIES_DATA:
        months = c["climate"]["months"]
        assert [m["month"] for m in months] == list(range(1, 13)), c["slug"]


def test_temperature_ranges_are_plausible():
    for c in COUNTRIES_DATA:
        for m in c["climate"]["months"]:
            assert -30 <= m["tmax"] <= 50, (c["slug"], m["month"], m["tmax"])
            assert -40 <= m["tmin"] <= 35, (c["slug"], m["month"], m["tmin"])
            assert m["tmin"] < m["tmax"], (c["slug"], m["month"])


def test_outfit_matches_temperature_band():
    for c in COUNTRIES_DATA:
        for m in c["climate"]["months"]:
            code, name = outfit_for(m["tmax"])
            assert m["outfit"] == code
            assert m["outfit_name"] == name


def test_rain_days_within_month_length():
    days = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    for c in COUNTRIES_DATA:
        for m in c["climate"]["months"]:
            assert 0 <= m["rain_days"] <= days[m["month"] - 1]


def test_good_months_are_three_distinct_months():
    for c in COUNTRIES_DATA:
        good = c["good_months"]
        assert len(good) == 3
        assert len(set(good)) == 3
        assert all(1 <= x <= 12 for x in good)


def test_good_months_are_top_scored():
    for c in COUNTRIES_DATA:
        top = sorted(c["climate"]["months"], key=lambda m: (-m["score"], m["month"]))[:3]
        assert set(c["good_months"]) == {m["month"] for m in top}


def test_every_country_has_question_evidence():
    for c in COUNTRIES_DATA:
        assert len(c["questions"]) >= 1
        for q in c["questions"]:
            assert 1 <= q["best_rank"] <= 40
            assert 1 <= q["models_named"] <= 6
            assert q["url"].startswith("https://www.genrank.com/ko-kr/q/")


def test_seven_questions_active_country_category():
    assert len(QUESTIONS) == 7
    slugs = set(QUESTION_BY_SLUG)
    assert "travel-countries-best-general-5" in slugs  # 겨울 따뜻
    assert "countries-visit-ko" in slugs
    for q in QUESTIONS:
        assert q["week_start"] == WEEK
        assert q["text"] and q["label"]
        assert q["url"] == f"https://www.genrank.com/ko-kr/q/{q['slug']}"


def test_question_items_are_ranked_and_known_countries():
    for q in QUESTIONS:
        assert q["n_countries"] == len(q["items"])
        ranks = [it["best_rank"] for it in q["items"]]
        assert ranks == sorted(ranks)
        for it in q["items"]:
            assert it["slug"] in BY_SLUG
            assert 1 <= it["models_named"] <= 6
            assert len(it["per_model"]) == it["models_named"]


def test_question_named_models_have_ranks_per_model():
    for q in QUESTIONS:
        for it in q["items"]:
            for model, rank in it["per_model"].items():
                assert model and isinstance(rank, int) and rank >= 1


def test_non_country_entities_are_filtered_out():
    names = {c["name"] for c in COUNTRIES_DATA}
    for bad in ("Grab", "파파고", "Google 번역기", "유럽", "동유럽", "서유럽", "발트 3국"):
        assert bad not in names


def test_country_category_ranking_links_are_valid():
    for c in COUNTRIES_DATA:
        assert c["genrank"]["url"] == f"https://www.genrank.com/ko-kr/e/{c['slug']}"
        assert c["genrank"]["score"] > 0


def test_winter_question_january_fact():
    winter = QUESTION_BY_SLUG["travel-countries-best-general-5"]
    assert winter["n_countries"] == 14
    tee = [it for it in winter["items"] if BY_SLUG[it["slug"]]["climate"]["months"][0]["outfit"] == "tee"]
    other = [it for it in winter["items"] if it not in tee]
    assert len(tee) == 11
    assert {it["name"] for it in other} == {"대만", "뉴질랜드", "일본"}
    for it in other:
        tmax = BY_SLUG[it["slug"]]["climate"]["months"][0]["tmax"]
        assert 19 <= tmax <= 23


def test_january_tee_and_dry_fact():
    jan_tee = [c for c in COUNTRIES_DATA if c["climate"]["months"][0]["outfit"] == "tee"]
    jan_dry = [c for c in jan_tee if c["climate"]["months"][0]["rain_days"] <= 10]
    assert len(jan_tee) == 17
    assert len(jan_dry) == 8


def test_monthly_counts_sum_to_country_total():
    for m in SNAP["monthly"]:
        total = sum(len(v) for v in m["counts"].values())
        assert total == 44
        assert set(m["counts"]) == {o[0] for o in OUTFITS}


def test_monthly_counts_match_countries():
    for i, m in enumerate(SNAP["monthly"]):
        for code, slugs in m["counts"].items():
            assert set(slugs) == {c["slug"] for c in COUNTRIES_DATA if c["climate"]["months"][i]["outfit"] == code}


def test_models_panel_is_six_with_full_weight():
    assert len(SNAP["models"]) == 6
    total = sum(m["weight"] for m in SNAP["models"])
    assert abs(total - 1.0) < 1e-6
    names = [m["name"] for m in SNAP["models"]]
    assert "네이버 AI 브리핑" in names and "네이버 AI 탭" in names


def test_booking_and_airlines_blocks():
    assert SNAP["booking"]["items"][0]["name"] == "여기어때"
    assert len(SNAP["booking"]["items"]) == 10
    assert SNAP["airlines"]["items"][0]["name"] == "Singapore Airlines"
    assert SNAP["booking"]["week_start"] == WEEK


def test_country_cities_have_valid_coordinates():
    for c in COUNTRIES_DATA:
        assert -90 <= c["lat"] <= 90
        assert -180 <= c["lon"] <= 180
        assert c["city"]
    assert BY_SLUG["태국"]["city"] == "방콕"
    assert BY_SLUG["일본"]["city"] == "오키나와 나하"


def test_country_table_covers_every_named_country():
    named = {it["slug"] for q in QUESTIONS for it in q["items"]}
    assert named == set(BY_SLUG)


def test_season_mention_stats():
    total = SNAP["meta"]["season_total"]
    assert total["mentioned"] == 20 and total["total"] == 42
    by = {q["label"]: q["season"] for q in QUESTIONS}
    assert by["겨울 따뜻"]["mentioned"] == 6
    assert by["역사와 문화"]["mentioned"] == 0
    assert by["신혼여행"]["mentioned"] == 5
    assert by["효도여행"]["mentioned"] == 2
    for q in QUESTIONS:
        assert q["season"]["total"] == 6
        assert len(q["season"]["models"]) == q["season"]["mentioned"]


def test_week_changes_facts():
    wc = SNAP["meta"]["week_changes"]
    assert wc["changed"] == 31 and wc["total"] == 44
    assert wc["next_week"] == "2027-01-03"
    assert [m["name"] for m in wc["risers"]] == ["모리셔스", "쿠바", "폴란드"]
    assert wc["risers"][0]["prev"] == 85 and wc["risers"][0]["rank"] == 57 and wc["risers"][0]["delta"] == 28
    for m in wc["risers"]:
        assert BY_SLUG[m["slug"]]["genrank"]["previous_rank"] == m["prev"]
        assert BY_SLUG[m["slug"]]["genrank"]["rank"] == m["rank"]


def test_booking_questions_available_for_next_steps():
    qs = SNAP["booking"]["questions"]
    assert any("항공권" in q["text"] for q in qs)
    assert all(q["url"].startswith("https://www.genrank.com/ko-kr/q/") for q in qs)


# ---- 도구 함수 ----


def test_outfit_boundaries():
    assert outfit_for(24.0)[0] == "tee"
    assert outfit_for(23.9)[0] == "long"
    assert outfit_for(20.0)[0] == "long"
    assert outfit_for(19.9)[0] == "jacket"
    assert outfit_for(14.0)[0] == "jacket"
    assert outfit_for(5.0)[0] == "coat"
    assert outfit_for(4.9)[0] == "padded"
    assert outfit_for(-12.0)[0] == "padded"


def test_round_half_rounds_up():
    assert round_half(0.5) == 1
    assert round_half(2.5) == 3
    assert round_half(2.4) == 2


def test_month_rain_days_uses_month_length():
    assert month_rain_days(1.0, 2) == 28
    assert month_rain_days(1.0, 1) == 31
    assert month_rain_days(0.0, 7) == 0


def test_comfort_score_prefers_mild_and_dry():
    assert comfort_score(24, 2) > comfort_score(24, 12)
    assert comfort_score(24, 2) > comfort_score(4, 2)
    assert comfort_score(24, 2) > comfort_score(40, 2)
    assert comfort_score(24, 1) == comfort_score(24, 4)


def test_cities_table_has_44_entries():
    assert len(COUNTRIES) == 44
    assert len({c[2] for c in COUNTRIES}) == 44


@pytest.mark.parametrize("slug", ["태국", "일본", "대만", "브라질-없음"])
def test_lookup_unknown_country_is_absent(slug):
    if slug == "브라질-없음":
        assert slug not in BY_SLUG
    else:
        assert slug in BY_SLUG


# ---- V3: 새 도구의 수치를 고정한다 ----


def test_winter_scorecard_per_model_facts():
    sc = winter_scorecard(SNAP)
    assert sc["question"]["slug"] == "travel-countries-best-general-5"
    assert sc["warm_total"] == 11
    assert sc["total_hit"] == 31 and sc["total_named"] == 38
    rows = sc["rows"]
    assert [r["name"] for r in rows] == [
        "GPT-6 Luna", "네이버 AI 탭", "네이버 AI 브리핑", "Gemini 3.5 Flash-Lite", "Claude Haiku 5.5", "구글 AI 개요",
    ]
    by_name = {r["name"]: r for r in rows}
    assert (by_name["GPT-6 Luna"]["named"], by_name["GPT-6 Luna"]["hit"]) == (5, 5)
    assert (by_name["네이버 AI 탭"]["named"], by_name["네이버 AI 탭"]["hit"]) == (4, 4)
    assert (by_name["네이버 AI 브리핑"]["named"], by_name["네이버 AI 브리핑"]["hit"]) == (5, 4)
    assert (by_name["Gemini 3.5 Flash-Lite"]["named"], by_name["Gemini 3.5 Flash-Lite"]["hit"]) == (5, 4)
    assert (by_name["Claude Haiku 5.5"]["named"], by_name["Claude Haiku 5.5"]["hit"]) == (9, 7)
    assert (by_name["구글 AI 개요"]["named"], by_name["구글 AI 개요"]["hit"]) == (10, 7)
    assert round(by_name["GPT-6 Luna"]["rate"]) == 100
    assert round(by_name["Claude Haiku 5.5"]["rate"]) == 78
    assert round(by_name["구글 AI 개요"]["rate"]) == 70
    assert abs(by_name["GPT-6 Luna"]["avg"] - 30.04) < 1e-9
    assert abs(by_name["구글 AI 개요"]["avg"] - 26.15) < 1e-9
    assert [m["name"] for m in by_name["Claude Haiku 5.5"]["miss"]] == ["대만", "일본"]
    assert [m["name"] for m in by_name["구글 AI 개요"]["miss"]] == ["대만", "뉴질랜드", "일본"]
    assert [m["name"] for m in by_name["GPT-6 Luna"]["miss"]] == []
    assert by_name["GPT-6 Luna"]["missed_warm"] == 6
    assert by_name["Claude Haiku 5.5"]["missed_warm"] == 4
    assert by_name["구글 AI 개요"]["missed_warm"] == 4
    # 성적표의 근거는 스냅샷의 per_model 뿐이다
    winter = QUESTION_BY_SLUG["travel-countries-best-general-5"]
    assert sum(r["named"] for r in rows) == sum(it["models_named"] for it in winter["items"])


def test_inversion_january_tee_facts():
    inv = inversion(COUNTRIES_DATA, 1, "tee")
    assert inv["top10_fit"] == 6
    assert [c["name"] for c in inv["top10_miss"]] == ["일본", "이탈리아", "대만", "스페인"]
    assert [c["genrank"]["rank"] for c in inv["top10_miss"]] == [1, 4, 5, 8]
    assert [c["name"] for c in inv["hidden"]] == ["아랍에미리트", "라오스", "인도"]
    assert [round(c["climate"]["months"][0]["score"], 1) for c in inv["hidden"]] == [99.8, 94.6, 91.5]
    assert inv["pool"] == 17


def test_inversion_december_tee_and_empty_case():
    inv = inversion(COUNTRIES_DATA, 12, "tee")
    assert inv["top10_fit"] == 6
    assert [c["name"] for c in inv["hidden"]] == ["아랍에미리트", "라오스", "쿠바"]
    assert [round(c["climate"]["months"][11]["score"], 1) for c in inv["hidden"]] == [96.3, 94.6, 90.4]
    empty = inversion(COUNTRIES_DATA, 7, "padded")
    assert empty["top10_fit"] == 0 and empty["pool"] == 0 and empty["hidden"] == []
    dry = inversion(COUNTRIES_DATA, 1, "tee", dry=True)
    assert dry["pool"] == 8
    assert [c["name"] for c in dry["hidden"]] == ["아랍에미리트", "라오스", "인도"]


def test_price_level_snapshot_facts():
    meta = SNAP["meta"]
    assert "World Bank" in meta["price_source"] and "CC BY 4.0" in meta["price_source"]
    assert meta["price_korea"] == {"level": 61.9, "year": 2025}
    have = [c for c in COUNTRIES_DATA if c["price"]]
    assert len(have) == 40
    assert sorted(c["name"] for c in COUNTRIES_DATA if not c["price"]) == ["대만", "바티칸", "쿠바", "프렌치 폴리네시아"]
    assert BY_SLUG["인도"]["price"] == {"level": 22.8, "year": 2025}
    assert BY_SLUG["포르투갈"]["price"] == {"level": 64.9, "year": 2025}
    assert BY_SLUG["스위스"]["price"]["level"] == 128.2
    assert BY_SLUG["아이슬란드"]["price"]["level"] == 129.7
    assert BY_SLUG["베트남"]["price"] == {"level": 29.6, "year": 2024}
    assert BY_SLUG["네팔"]["price"] == {"level": 28.6, "year": 2021}
    # 미국이 100, 한국이 61.9로 가장 비싼 나라가 가장 낮은 나라보다 크다
    assert BY_SLUG["미국"]["price"]["level"] == 100.0


def test_price_question_contrast_facts():
    kor = SNAP["meta"]["price_korea"]["level"]
    cheap = QUESTION_BY_SLUG["travel-countries-best-general-4"]
    best = QUESTION_BY_SLUG["countries-visit-ko"]
    assert len(cheap["items"]) == 21
    cheap_have = [it for it in cheap["items"] if BY_SLUG[it["slug"]]["price"]]
    assert len(cheap_have) == 20
    assert [it["name"] for it in cheap_have if BY_SLUG[it["slug"]]["price"]["level"] > kor] == ["포르투갈"]
    assert len([it for it in cheap_have if BY_SLUG[it["slug"]]["price"]["level"] < kor]) == 19
    assert len(best["items"]) == 18
    best_have = [it for it in best["items"] if BY_SLUG[it["slug"]]["price"]]
    assert len(best_have) == 17
    assert sum(1 for it in best_have if BY_SLUG[it["slug"]]["price"]["level"] > kor) == 14
    assert {it["name"] for it in best_have if BY_SLUG[it["slug"]]["price"]["level"] < kor} == {"태국", "베트남", "튀르키예"}
    # 12월 반팔 17곳 중 물가가 한국보다 싼 곳 10곳 (한 집계 기준을 화면과 함께 고정)
    dec_tee = [c for c in COUNTRIES_DATA if c["climate"]["months"][11]["outfit"] == "tee"]
    assert len(dec_tee) == 17
    assert sum(1 for c in dec_tee if c["price"] and c["price"]["level"] < kor) == 10


def test_clothing_mention_stats():
    meta = SNAP["meta"]
    ct = meta["clothing_total"]
    assert ct["mentioned"] == 4 and ct["total"] == 42
    assert ct["chars"] == 50516
    assert ct["other_questions_mentioned"] == 0 and ct["other_questions_answers"] == 36
    assert "겉옷" in ct["words"] and "옷" in ct["words"]
    by = {q["label"]: q["clothing"] for q in QUESTIONS}
    assert by["겨울 따뜻"]["mentioned"] == 4
    assert by["물가 싸고"]["mentioned"] == 0
    assert sum(q["clothing"]["mentioned"] for q in QUESTIONS) == 4
    for q in QUESTIONS:
        assert q["clothing"]["total"] == 6
        assert len(q["clothing"]["models"]) == q["clothing"]["mentioned"]
    assert by["겨울 따뜻"]["models"] == ["Gemini 3.5 Flash-Lite", "구글 AI 개요", "네이버 AI 탭", "네이버 AI 브리핑"]


def test_clothing_quotes_are_real_sentences():
    from build_data import normalize_quote
    quotes = SNAP["meta"]["clothing_quotes"]
    assert [q["model"] for q in quotes] == ["Gemini 3.5 Flash-Lite", "구글 AI 개요", "네이버 AI 브리핑", "네이버 AI 탭"]
    assert [q["kind"] for q in quotes] == ["옷 조언", "옷 조언", "옷 조언", "인용 제목"]
    assert [q["slug"] for q in quotes] == ["대만", "베트남", "태국", None]
    assert [q["where"] for q in quotes] == ["대만", "베트남 남부(푸꾸옥)", "태국 치앙마이", "인용한 블로그 제목"]
    assert all(q["question_slug"] == "travel-countries-best-general-5" for q in quotes)
    assert normalize_quote("낮에는 29 \\~ 33도") == normalize_quote("낮에는 29~33도")
    # 화면에 쓰는 옷 한마디가 10년 기온과 견줄 수 있는 나라를 가리킨다
    for q in quotes:
        if q["slug"]:
            assert q["slug"] in BY_SLUG
