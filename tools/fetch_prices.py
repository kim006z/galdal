#!/usr/bin/env python3
"""세계은행(World Bank) World Development Indicators 에서 나라별 가계 소비 가격 수준을 받아
data/prices.json 으로 저장한다.

가격 수준(price level) = 가계 소비 PPP 전환율(PA.NUS.PRVT.PP) ÷ 공식 환율(PA.NUS.FCRF) × 100.
미국 = 100. 두 지표가 모두 있는 가장 최근 연도의 값을 쓴다.

API 키가 필요 없다. 실행: python3 tools/fetch_prices.py
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from countries import ISO3  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "prices.json"
BASE = "https://api.worldbank.org/v2/country/{codes}/indicator/{ind}?format=json&date=2015:2025&per_page=20000"

INDICATORS = {
    "PA.NUS.PRVT.PP": "PPP conversion factor, households and NPISHs Final consumption expenditure (LCU per international $)",
    "PA.NUS.FCRF": "Official exchange rate (LCU per US$, period average)",
}


def fetch(ind: str, codes: list[str]) -> list[dict]:
    url = BASE.format(codes=";".join(codes), ind=ind)
    req = urllib.request.Request(url, headers={"User-Agent": "galdal-price-level/1.0 (https://kim006z.github.io/galdal/)"})
    with urllib.request.urlopen(req, timeout=90) as res:
        data = json.load(res)
    if not isinstance(data, list) or len(data) < 2 or not isinstance(data[1], list):
        raise RuntimeError(f"unexpected response for {ind}: {str(data)[:200]}")
    return data[1]


def main() -> int:
    codes = sorted(set(ISO3.values()) | {"KOR"})  # 기준 한국 포함. 대만·바티칸·프렌치 폴리네시아는 세계은행 목록에 없어 뺀다
    series: dict[str, dict[str, dict[int, float]]] = {}
    for ind in INDICATORS:
        rows = fetch(ind, codes)
        by_code: dict[str, dict[int, float]] = {}
        for r in rows:
            code = r.get("countryiso3code")
            val = r.get("value")
            if code and val is not None:
                by_code.setdefault(code, {})[int(r["date"])] = float(val)
        series[ind] = by_code
        time.sleep(1)  # 세계은행 API 예절: 요청 사이에 잠깐 쉰다

    countries: dict[str, dict] = {}
    for code in codes:
        ppp = series["PA.NUS.PRVT.PP"].get(code, {})
        fx = series["PA.NUS.FCRF"].get(code, {})
        years = sorted(set(ppp) & set(fx))
        if not years:
            continue
        y = years[-1]
        countries[code] = {
            "level": round(ppp[y] / fx[y] * 100, 1),
            "year": y,
            "ppp_private": round(ppp[y], 4),
            "fx": round(fx[y], 4),
        }

    out = {
        "source": "World Bank World Development Indicators API v2 (CC BY 4.0)",
        "url": "https://data.worldbank.org/indicator/PA.NUS.PRVT.PP",
        "indicators": INDICATORS,
        "method": "가격 수준 = PA.NUS.PRVT.PP ÷ PA.NUS.FCRF × 100 (미국 = 100). 두 지표가 모두 있는 가장 최근 연도 값.",
        "fetched_at": date.today().isoformat(),
        "korea": {"code": "KOR", **countries.get("KOR", {})},
        "countries": countries,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("prices", len(countries), "countries, korea", out["korea"], "->", OUT, OUT.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
