#!/usr/bin/env python3
"""기준 도시 44곳의 2015~2024년 월별 평년 기후를 Open-Meteo(ERA5 재분석)에서 받는다.

사용법: python3 tools/fetch_climate.py
결과: tools/raw/climate/<slug>.json (월별 합계), data/climate.json 은 build_data.py 가 만든다.
"""
from __future__ import annotations

import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from countries import COUNTRIES  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "tools" / "raw" / "climate"
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
START = "2015-01-01"
END = "2024-12-31"


def fetch(lat: float, lon: float) -> dict:
    query = {
        "latitude": f"{lat}",
        "longitude": f"{lon}",
        "start_date": START,
        "end_date": END,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,sunshine_duration",
        "timezone": "auto",
    }
    url = ARCHIVE + "?" + urllib.parse.urlencode(query)
    req = urllib.request.Request(url, headers={"User-Agent": "galdal-climate-snapshot/1.0"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=90) as res:
                body = json.loads(res.read())
            if body.get("error"):
                raise RuntimeError(body.get("reason", "error"))
            return body
        except Exception as err:  # noqa: BLE001
            if attempt == 5:
                raise
            wait = 62 if "429" in str(err) or "limit" in str(err) else 4
            print("  다시 시도:", err, "wait", wait, file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError("unreachable")


def monthly_summary(daily: dict) -> list[dict]:
    dates = daily["time"]
    tmax = daily["temperature_2m_max"]
    tmin = daily["temperature_2m_min"]
    prcp = daily["precipitation_sum"]
    sun = daily.get("sunshine_duration") or [None] * len(dates)
    buckets: list[dict] = [{"tmax": [], "tmin": [], "prcp": [], "rain": [], "sun": []} for _ in range(12)]
    for i, day in enumerate(dates):
        m = int(day[5:7]) - 1
        b = buckets[m]
        if tmax[i] is None or tmin[i] is None:
            continue
        b["tmax"].append(tmax[i])
        b["tmin"].append(tmin[i])
        p = prcp[i] if prcp[i] is not None else 0.0
        b["prcp"].append(p)
        b["rain"].append(1 if p >= 1.0 else 0)
        if sun[i] is not None:
            b["sun"].append(sun[i] / 3600.0)
    out = []
    for m, b in enumerate(buckets):
        n = len(b["tmax"])
        out.append({
            "month": m + 1,
            "days": n,
            "tmax": round(sum(b["tmax"]) / n, 1),
            "tmin": round(sum(b["tmin"]) / n, 1),
            "precip_mm": round(sum(b["prcp"]) / n, 1),
            "rain_days": round(sum(b["rain"]) / n, 1),
            "sun_h": round(sum(b["sun"]) / len(b["sun"]), 1) if b["sun"] else None,
        })
    return out


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    for name, display, slug, city, lat, lon, note in COUNTRIES:
        path = RAW / f"{slug}.json"
        if path.exists() and "--all" not in sys.argv:
            continue
        data = fetch(lat, lon)
        summary = {
            "country": display,
            "slug": slug,
            "city": city,
            "lat": lat,
            "lon": lon,
            "elevation": data.get("elevation"),
            "timezone": data.get("timezone"),
            "period": f"{START}~{END}",
            "months": monthly_summary(data["daily"]),
        }
        path.write_text(json.dumps(summary, ensure_ascii=False), encoding="utf-8")
        jan = summary["months"][0]
        jul = summary["months"][6]
        print(f"ok {display:14s} {city:14s}  1월 최고 {jan['tmax']:5.1f}  7월 최고 {jul['tmax']:5.1f}  강수일(1월) {jan['rain_days']}")
        time.sleep(4.5)
    print("done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
