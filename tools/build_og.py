#!/usr/bin/env python3
"""쪽마다 공유 그림(og:image, 1200x630)을 만든다. site/assets/og/*.png

실행: python3 tools/build_og.py
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SNAP = ROOT / "data" / "snapshot.json"
OUT = ROOT / "site" / "assets" / "og"

W, H = 1200, 630
PAPER = "#f3eee2"
INK = "#1b1815"
MUTED = "#6c6456"
RULE = "#d6ccb7"
BAND = {"tee": "#bd3f24", "long": "#a85f12", "jacket": "#6f8737", "coat": "#2f7289", "padded": "#27456c"}
SOFT = {"tee": "#f1d4c7", "long": "#f4e1c4", "jacket": "#e3e7c6", "coat": "#d2e2e8", "padded": "#d3dae8"}
BAND_TEXT = {"tee": "#8c2c18", "long": "#824f0f", "jacket": "#4b5d22", "coat": "#1f5266", "padded": "#1b3357"}
SERIF = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf"
SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
MONTHS = ["1월", "2월", "3월", "4월", "5월", "6월", "7월", "8월", "9월", "10월", "11월", "12월"]


def font(path: str, size: int):
    return ImageFont.truetype(path, size)


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt, max_w: int) -> list[str]:
    words = text.split(" ")
    lines: list[str] = []
    cur = ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=fnt) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def base() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=INK)
    d.text((72, 46), "갈 달", font=font(SERIF, 38), fill=INK)
    d.text((72, H - 66), "출처: GenRank.com · 측정 주 2026-12-27", font=font(SANS, 22), fill=MUTED)
    r = "kim006z.github.io/galdal"
    d.text((W - 72 - d.textlength(r, font=font(SANS, 22)), H - 66), r, font=font(SANS, 22), fill=MUTED)
    return img, d


def save(img: Image.Image, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    img.save(OUT / name, optimize=True)


def band_legend(d: ImageDraw.ImageDraw, x: int, y: int) -> None:
    names = [("tee", "반팔"), ("long", "얇은 긴팔"), ("jacket", "가디건·재킷"), ("coat", "코트"), ("padded", "패딩")]
    cx = x
    for code, name in names:
        d.rectangle([cx, y, cx + 16, y + 16], fill=BAND[code])
        d.text((cx + 24, y - 4), name, font=font(SANS, 22), fill=MUTED)
        cx += 24 + int(d.textlength(name, font=font(SANS, 22))) + 26


def main() -> int:
    snap = json.loads(SNAP.read_text(encoding="utf-8"))
    week = snap["meta"]["week_start"]
    countries = snap["countries"]

    # home
    img, d = base()
    f1 = font(SERIF, 86)
    d.text((72, 150), "AI가 뽑은 여행지,", font=f1, fill=INK)
    d.text((72, 252), "옷차림으로 고른 갈 달", font=f1, fill=INK)
    d.text((72, 388), "GenRank.com에서 AI 6곳이 추천한 나라 44곳을 2015~2024년 실제 기온으로", font=font(SANS, 28), fill=MUTED)
    d.text((72, 428), "입고 싶은 옷과 달을 고르면 갈 수 있는 나라가 나옵니다.", font=font(SANS, 28), fill=MUTED)
    band_legend(d, 72, 520)
    save(img, "home.png")

    # months
    for i in range(12):
        m = i + 1
        lst = [c for c in countries if c["climate"]["months"][i]["outfit"] == "tee"]
        dry = [c for c in lst if c["climate"]["months"][i]["rain_days"] <= 10]
        img, d = base()
        d.text((72, 118), f"열두 달 · {MONTHS[i]}", font=font(SANS, 26), fill=MUTED)
        d.text((72, 164), f"{MONTHS[i]}에 반팔 입고", font=font(SERIF, 82), fill=INK)
        d.text((72, 264), f"갈 수 있는 나라 {len(lst)}곳", font=font(SERIF, 82), fill=INK)
        d.text((72, 392), f"비 오는 날 10일 이하만 보면 {len(dry)}곳 · AI 추천 나라 44곳을 기온으로", font=font(SANS, 28), fill=MUTED)
        names = "  ".join(f"{c['name']} {round(c['climate']['months'][i]['tmax'])}°" for c in sorted(lst, key=lambda c: -c["climate"]["months"][i]["tmax"])[:4])
        d.text((72, 470), names, font=font(SERIF, 34), fill=INK)
        save(img, f"m{m}.png")

    # countries
    for c in countries:
        months = c["climate"]["months"]
        img, d = base()
        d.text((72, 118), f"나라 · GenRank.com 국가 순위 {c['genrank']['rank']}위", font=font(SANS, 26), fill=MUTED)
        name_size = 120 if len(c["name"]) <= 4 else (96 if len(c["name"]) <= 7 else 76)
        d.text((72, 152), c["name"], font=font(SERIF, name_size), fill=INK)
        d.text((72, 316), f"기준 도시 {c['city']} · 기온으로 고른 갈 달", font=font(SANS, 28), fill=MUTED)
        good = ", ".join(MONTHS[m - 1] for m in c["good_months"])
        d.text((72, 356), good, font=font(SERIF, 62), fill=INK)
        # 12달 띠
        x0, y0, cw = 72, 480, 82
        for i, mo in enumerate(months):
            x = x0 + i * (cw + 6)
            h = max(18, int((mo["tmax"] + 10) * 2.2))
            d.rectangle([x, y0 + 90 - h, x + cw, y0 + 90], fill=BAND[mo["outfit"]])
            d.text((x + 8, y0 + 94), MONTHS[i], font=font(SANS, 18), fill=MUTED)
            d.text((x + 8, y0 + 90 - h - 24), f"{round(mo['tmax'])}", font=font(SANS, 18), fill=INK)
        save(img, f"c-{c['slug']}.png")

    # questions
    by_slug = {c["slug"]: c for c in countries}
    for q in snap["questions"]:
        img, d = base()
        d.text((72, 118), "GenRank.com 질문 · 국가", font=font(SANS, 26), fill=MUTED)
        fq = font(SERIF, 58)
        lines = wrap(d, "“" + q["text"] + "”", fq, W - 144)
        y = 164
        for line in lines[:3]:
            d.text((72, y), line, font=fq, fill=INK)
            y += 76
        tee = sum(1 for it in q["items"] if by_slug[it["slug"]]["climate"]["months"][0]["outfit"] == "tee")
        d.text((72, max(392, y + 10)), f"AI 6곳이 이름을 낸 나라 {q['n_countries']}곳 · 그중 1월에 반팔인 곳 {tee}곳", font=font(SANS, 30), fill=MUTED)
        d.text((72, 520), f"질문 7개와 실제 기온을 나란히 보는 표 · 측정 주 {week}", font=font(SANS, 24), fill=MUTED)
        save(img, f"q-{q['slug']}.png")

    # how
    img, d = base()
    d.text((72, 118), "방법", font=font(SANS, 26), fill=MUTED)
    d.text((72, 164), "무엇을, 어떻게 쟀나", font=font(SERIF, 86), fill=INK)
    d.text((72, 300), "GenRank.com 국가 질문 7개 · AI 6곳 패널 · 2015~2024 ERA5 기온", font=font(SANS, 28), fill=MUTED)
    d.text((72, 346), "옷차림 다섯 칸과 갈 달 점수, 한계와 출처", font=font(SANS, 28), fill=MUTED)
    band_legend(d, 72, 500)
    save(img, "how.png")

    # responsive (화면 점검)
    img, d = base()
    d.text((72, 118), "화면 점검", font=font(SANS, 26), fill=MUTED)
    d.text((72, 164), "휴대폰과 넓은 화면에서", font=font(SERIF, 78), fill=INK)
    d.text((72, 260), "어떻게 보이나", font=font(SERIF, 78), fill=INK)
    d.text((72, 382), "390·768·1280·1440·1920px 실제 Chromium 측정 · 가로 넘침 0px", font=font(SANS, 28), fill=MUTED)
    d.text((72, 428), "휴대폰 목록 세 칸 배치 · 글꼴 용량 · 명도 대비를 글로 적음", font=font(SANS, 28), fill=MUTED)
    band_legend(d, 72, 520)
    save(img, "responsive.png")

    print("og images", len(list(OUT.glob("*.png"))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
