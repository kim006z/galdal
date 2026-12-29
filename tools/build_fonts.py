#!/usr/bin/env python3
"""사이트에 실제로 쓰인 글자만 덜어 Noto Serif/Sans CJK KR 서브셋 woff2 를 만든다.

실행: python3 tools/build_fonts.py   (build_site.py 뒤에)
원본 글꼴: /usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf, NotoSansCJKkr-Regular.ttf (SIL OFL 1.1)
"""
from __future__ import annotations

import re
from pathlib import Path

from fontTools import subset

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
OUT = SITE / "assets" / "fonts"
SERIF_SRC = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.ttf"
SANS_SRC = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"

EXTRA = "맑음대체로흐림안개이슬비눈소나기소낙눈뇌우지금현지°·“”‘’…"


def collect_chars() -> str:
    chars = set(" 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz.,%()[]{}<>/\\|-_=+:;!?@#$&*^~'\"`")
    chars |= set(EXTRA)
    for p in list(SITE.rglob("*.html")) + [SITE / "assets" / "app.js", SITE / "assets" / "live.js", SITE / "assets" / "watch.js", SITE / "robots.txt", SITE / "sitemap.xml"]:
        text = p.read_text(encoding="utf-8")
        text = re.sub(r"<[^>]+>", " ", text)
        chars |= set(text)
    chars = {c for c in chars if c.isprintable() and c not in "\n\r\t"}
    return "".join(sorted(chars))


def make(src: str, dst: Path, text: str) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    args = [
        src,
        "--text=" + text,
        "--output-file=" + str(dst),
        "--flavor=woff2",
        "--layout-features=*",
        "--no-hinting",
        "--desubroutinize",
        "--name-IDs=1,2,3,4,6",
    ]
    subset.main(args)


def main() -> int:
    text = collect_chars()
    print("chars", len(text))
    make(SERIF_SRC, OUT / "galdal-serif.woff2", text)
    make(SANS_SRC, OUT / "galdal-sans.woff2", text)
    for f in sorted(OUT.glob("*.woff2")):
        print(f.name, f.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
