#!/usr/bin/env python3
"""GenRank.com API v2 스냅샷을 받아 tools/raw/genrank/ 에 저장한다.

사용법:
    GENRANK_API_KEY=... python3 tools/fetch_genrank.py

키는 환경변수로만 읽는다. 저장소나 결과 파일에는 키를 적지 않는다.
새 측정 주가 나오면 이 스크립트를 다시 돌리고 `python3 tools/build_data.py` 를 실행한다.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://www.genrank.com/api/v2"
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "tools" / "raw" / "genrank"

# (저장 이름, 경로, 쿼리)
COUNTRIES = "places-travel-countries"
BOOKING = "services-travel-booking"
AIRLINES = "services-travel-airlines"

ENDPOINTS: list[tuple[str, str, dict[str, str]]] = [
    ("models", "/models", {"language": "ko"}),
    ("runs", "/runs", {"language": "ko", "weeks": "8"}),
    ("category_countries", f"/categories/{COUNTRIES}", {"language": "ko"}),
    ("rankings_countries", f"/categories/{COUNTRIES}/rankings", {"language": "ko", "limit": "100"}),
    ("questions_countries", f"/categories/{COUNTRIES}/questions", {"language": "ko", "limit": "50"}),
    ("category_booking", f"/categories/{BOOKING}", {"language": "ko"}),
    ("rankings_booking", f"/categories/{BOOKING}/rankings", {"language": "ko", "limit": "20"}),
    ("questions_booking", f"/categories/{BOOKING}/questions", {"language": "ko", "limit": "50"}),
    ("rankings_airlines", f"/categories/{AIRLINES}/rankings", {"language": "ko", "limit": "20"}),
]

# 국가 카테고리의 활성 질문 7개 (questions_countries 응답의 order/status 로도 확인한다)
COUNTRY_QUESTIONS = [
    "travel-countries-best-general-4",  # 물가 싸고 여행하기 좋은 나라
    "travel-countries-best-general-2",  # 첫 해외여행으로 가기 좋은 나라
    "countries-visit-ko",               # 여행하기 가장 좋은 나라는 어디인가?
    "travel-countries-best-general-6",  # 신혼여행 가기 좋은 나라
    "travel-countries-best-general-5",  # 겨울에 따뜻하게 여행할 수 있는 나라
    "travel-countries-best-general-3",  # 부모님 모시고 효도여행 가기 좋은 나라
    "travel-countries-best-general",    # 역사와 문화 볼거리 많은 나라
]

RESULTS: list[tuple[str, str, dict[str, str]]] = [
    (f"q_{slug}", f"/questions/{slug}/results", {"language": "ko"}) for slug in COUNTRY_QUESTIONS
]


def get(path: str, query: dict[str, str], key: str, tries: int = 4) -> tuple[bytes, dict[str, str]]:
    url = BASE + path + "?" + urllib.parse.urlencode(query)
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {key}", "Accept": "application/json"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=40) as res:
                headers = {k.lower(): v for k, v in res.headers.items()}
                return res.read(), headers
        except urllib.error.HTTPError as err:
            body = err.read().decode("utf-8", "replace")
            wait = 2.0
            try:
                wait = float(json.loads(body).get("retry_after_seconds", 2))
            except Exception:
                pass
            if err.code in (429, 503) and attempt < tries - 1:
                print(f"  {err.code} {path}: {wait}s 기다렸다가 다시 시도", file=sys.stderr)
                time.sleep(min(wait + 1, 65))
                continue
            raise RuntimeError(f"{err.code} {path}: {body[:300]}") from err
    raise RuntimeError(f"failed {path}")


def main() -> int:
    key = os.environ.get("GENRANK_API_KEY", "").strip()
    if not key:
        print("GENRANK_API_KEY 환경변수가 없습니다.", file=sys.stderr)
        return 1
    RAW.mkdir(parents=True, exist_ok=True)
    manifest = {"base": BASE, "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "requests": []}
    for name, path, query in ENDPOINTS + RESULTS:
        if name.startswith("q_") and (RAW / f"{name}.json").exists() and "--all" not in sys.argv:
            continue
        body, headers = get(path, query, key)
        data = json.loads(body)
        if "error" in data:
            raise RuntimeError(f"{path}: {data}")
        (RAW / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        manifest["requests"].append({
            "name": name,
            "path": path,
            "query": query,
            "quota_day_left": headers.get("x-quota-remaining"),
            "quota_month_left": headers.get("x-quota-month-remaining"),
            "week_start": (data.get("week_start") or data.get("meta", {}).get("week_start")),
        })
        print(f"ok {name}  day_left={headers.get('x-quota-remaining')} month_left={headers.get('x-quota-month-remaining')}")
        time.sleep(1.6)
    (RAW / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print("done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
