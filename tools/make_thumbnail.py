#!/usr/bin/env python3
"""유튜브 썸네일 1350x900 을 만든다: media/thumbnail-1350x900.png"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SNAP = json.loads((ROOT / "data" / "snapshot.json").read_text(encoding="utf-8"))
OUT = ROOT / "media" / "thumbnail-1350x900.png"

W, H = 1350, 900
PAPER = "#f3eee2"
INK = "#1b1815"
MUTED = "#6c6456"
RULE = "#b7ab92"
BAND = {"tee": "#bd3f24", "long": "#c8781f", "jacket": "#6f8737", "coat": "#2f7289", "padded": "#27456c"}
SOFT = {"tee": "#f1d4c7", "long": "#f4e1c4", "jacket": "#e3e7c6", "coat": "#d2e2e8", "padded": "#d3dae8"}
BAND_TEXT = {"tee": "#8c2c18", "long": "#824f0f", "jacket": "#4b5d22", "coat": "#1f5266", "padded": "#1b3357"}
SERIF = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf"
SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"


def f(path: str, size: int):
    return ImageFont.truetype(path, size)


def main() -> int:
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 12], fill=INK)

    d.text((64, 48), "갈 달", font=f(SERIF, 54), fill=INK)
    d.text((230, 66), "AI가 뽑은 나라, 기온으로 고른 갈 달", font=f(SANS, 24), fill=MUTED)
    right = "GenRank.com 공모전 2027 · 개발 트랙"
    d.text((W - 64 - d.textlength(right, font=f(SANS, 24)), 66), right, font=f(SANS, 24), fill=MUTED)

    d.text((64, 150), "AI가 뽑은 여행지,", font=f(SERIF, 112), fill=INK)
    d.text((64, 282), "옷차림으로 고른 갈 달", font=f(SERIF, 112), fill=INK)

    # 칩 두 개
    x, y = 64, 474
    d.rounded_rectangle([x, y, x + 190, y + 56], radius=6, fill=INK)
    d.ellipse([x + 16, y + 22, x + 30, y + 36], fill="#bd3f24", outline=PAPER)
    d.text((x + 40, y + 10), "반팔", font=f(SANS, 30), fill=PAPER)
    x2 = x + 206
    d.rounded_rectangle([x2, y, x2 + 96, y + 56], radius=6, fill=INK)
    d.text((x2 + 24, y + 10), "1월", font=f(SANS, 30), fill=PAPER)

    d.text((64, 556), "1월에 반팔 입고 갈 수 있는", font=f(SERIF, 64), fill=INK)
    d.text((64, 634), "AI 추천 나라 17곳", font=f(SERIF, 64), fill=INK)
    d.text((64, 722), "비 오는 날 10일 이하만 고르면 태국, 베트남, 캄보디아, 라오스, 인도, 아랍에미리트, 몰디브, 쿠바 8곳", font=f(SANS, 25), fill=MUTED)

    # 태국 열두 달 띠
    thai = next(c for c in SNAP["countries"] if c["slug"] == "태국")
    bx, by, bw = 64, 792, 88
    for i, m in enumerate(thai["climate"]["months"]):
        x0 = bx + i * (bw + 8)
        d.rounded_rectangle([x0, by, x0 + bw, by + 32], radius=3, fill=BAND[m["outfit"]])
        d.text((x0 + 8, by + 4), f"{m['month']}월 {round(m['tmax'])}°", font=f(SANS, 15), fill="#ffffff")

    d.text((64, 846), "출처: GenRank.com · 측정 주 2026-12-27 · ERA5 2015~2024 · kim006z.github.io/galdal", font=f(SANS, 22), fill=MUTED)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT, optimize=True)
    print("saved", OUT, OUT.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
