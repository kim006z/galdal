#!/usr/bin/env python3
"""배포한 갈 달을 Chromium 으로 직접 조작하며 화면을 녹화한다.

- 1920x1080 뷰포트를 Playwright video 로 녹화 (webm)
- 포인터와 클릭 링, 아래쪽 자막은 녹화용 컨텍스트에만 넣은 오버레이 (앱 파일은 그대로)
- 슬라이드·정적 스크린샷·합성 음성 없음. 실제 클릭과 스크롤만.

실행: python3 tools/record_demo.py   -> media/raw/*.webm, media/recording_log.json
"""
from __future__ import annotations

import json
import os
import random
import shutil
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "media" / "raw"
URL = "https://kim006z.github.io/galdal/"
LIBS = "/workspace/.local/chromium-libs"
FONTCONFIG = "/workspace/.config/fontconfig/fonts.conf"

INIT = r"""
(() => {
  const apply = () => {
    if (!document.body || document.getElementById('gd-cursor')) return;
    const style = document.createElement('style');
    style.textContent = `
      #gd-cursor { position: fixed; left: 0; top: 0; width: 24px; height: 30px; pointer-events: none;
                   z-index: 2147483647; will-change: transform; filter: drop-shadow(0 2px 3px rgba(0,0,0,0.4)); }
      #gd-caption { position: fixed; left: 50%; bottom: 26px; transform: translateX(-50%); max-width: 1620px;
                    box-sizing: border-box; background: rgba(27,24,21,0.90); color: #f3eee2;
                    font-family: "Galdal Sans", "Noto Sans CJK KR", sans-serif; font-size: 30px; line-height: 1.4;
                    letter-spacing: -0.012em; padding: 14px 30px 15px; border-radius: 6px; text-align: center;
                    opacity: 0; transition: opacity 0.2s ease; pointer-events: none; z-index: 2147483646; }
      .gd-ripple { position: fixed; width: 18px; height: 18px; margin-left: -9px; margin-top: -9px; border-radius: 50%;
                   border: 2.5px solid #bd3f24; background: rgba(189,63,36,0.25); pointer-events: none;
                   z-index: 2147483646; animation: gd-rip 0.5s ease-out forwards; }
      @keyframes gd-rip { from { transform: scale(0.5); opacity: 0.95; } to { transform: scale(3.8); opacity: 0; } }
    `;
    document.head.appendChild(style);
    const cur = document.createElement('div');
    cur.id = 'gd-cursor';
    cur.innerHTML = '<svg width="24" height="30" viewBox="0 0 24 30" xmlns="http://www.w3.org/2000/svg">' +
      '<path d="M3 1.5 L3 24.5 L8.6 19.2 L12.2 27.4 L15.8 25.8 L12.3 17.8 L19.8 16.9 Z" ' +
      'fill="#ffffff" stroke="#1b1815" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    document.body.appendChild(cur);
    const cap = document.createElement('div');
    cap.id = 'gd-caption';
    document.body.appendChild(cap);
    let x = 960, y = 520;
    window.addEventListener('mousemove', (e) => {
      x = e.clientX; y = e.clientY;
      cur.style.transform = `translate(${x - 3}px, ${y - 2}px)`;
    }, true);
    document.addEventListener('mousedown', (e) => {
      const r = document.createElement('div');
      r.className = 'gd-ripple';
      r.style.left = e.clientX + 'px'; r.style.top = e.clientY + 'px';
      document.body.appendChild(r);
      setTimeout(() => r.remove(), 520);
    }, true);
    window.__gdCap = (text) => { cap.textContent = text; cap.style.opacity = text ? '1' : '0'; };
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', apply);
  else apply();
  setInterval(apply, 300);
})();
"""


class Rec:
    def __init__(self, page, t0: float):
        self.page = page
        self.t0 = t0
        self.log: list[dict] = []

    def now(self) -> float:
        return round(time.monotonic() - self.t0, 2)

    def mark(self, what: str) -> None:
        self.log.append({"t": self.now(), "event": what})

    def cap(self, text: str) -> None:
        self.page.evaluate("(t) => window.__gdCap && window.__gdCap(t)", text)
        self.mark("cap: " + text[:50])

    def sleep(self, s: float) -> None:
        self.page.wait_for_timeout(int(s * 1000))

    def center(self, selector: str) -> tuple[float, float]:
        box = self.page.locator(selector).first.bounding_box()
        if not box:
            raise RuntimeError("no box for " + selector)
        return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2

    def move(self, x: float, y: float, dur: float = 0.6) -> None:
        steps = 22
        cur = self.page.evaluate("() => { return null; }")
        # 현재 자리에서 이어 옮긴다
        pos = self.pos
        for i in range(1, steps + 1):
            k = i / steps
            e = k * k * (3 - 2 * k)
            mx = pos[0] + (x - pos[0]) * e
            my = pos[1] + (y - pos[1]) * e
            self.page.mouse.move(mx, my)
            self.page.wait_for_timeout(int(dur * 1000 / steps))
        self.pos = (x, y)

    def click(self, selector: str, dur: float = 0.65, after: float = 0.3) -> None:
        x, y = self.center(selector)
        self.move(x, y, dur)
        self.page.mouse.down()
        self.page.wait_for_timeout(70)
        self.page.mouse.up()
        self.page.wait_for_timeout(int(after * 1000))

    def click_xy(self, x: float, y: float, dur: float = 0.6, after: float = 0.4) -> None:
        self.move(x, y, dur)
        self.page.mouse.down()
        self.page.wait_for_timeout(70)
        self.page.mouse.up()
        self.page.wait_for_timeout(int(after * 1000))

    def scroll(self, dy: int, dur: float = 0.9) -> None:
        self.page.mouse.wheel(0, dy)
        self.page.wait_for_timeout(int(dur * 1000))

    def scroll_top(self) -> None:
        self.page.evaluate("() => window.scrollTo(0, 0)")
        self.page.wait_for_timeout(450)


def main() -> int:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True, exist_ok=True)
    random.seed(20261228)

    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = LIBS
    env["FONTCONFIG_FILE"] = FONTCONFIG

    t0 = time.monotonic()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage", "--force-color-profile=srgb"], env=env)
        ctx = browser.new_context(
            viewport={"width": 1920, "height": 1080}, device_scale_factor=1,
            record_video_dir=str(OUT), record_video_size={"width": 1920, "height": 1080},
        )
        ctx.add_init_script(INIT)
        page = ctx.new_page()
        rec = Rec(page, t0)
        rec.pos = (960.0, 620.0)

        page.goto(URL, wait_until="networkidle", timeout=45000)
        page.wait_for_timeout(500)
        rec.mark(f"loaded {rec.now()}s")
        rec.sleep(0.8)

        # 1. 첫 화면
        rec.cap("GenRank.com에서 AI 6곳이 추천한 나라 44곳을 2015~2024년 실제 기온으로 맞췄습니다.")
        rec.sleep(4.6)
        rec.move(560, 590, 0.8)
        rec.cap("지금은 12월. 반팔을 입고 갈 수 있는 나라는 17곳입니다.")
        rec.sleep(4.4)

        # 2. 달 바꾸기: 7월
        rec.click('.mchip[data-month="7"]', after=0.5)
        rec.cap("달을 7월로 바꾸면 반팔인 나라가 37곳으로 늘어납니다.")
        rec.sleep(4.0)

        # 3. 1월 + 비 필터
        rec.click('.mchip[data-month="1"]', after=0.4)
        rec.cap("1월 반팔은 17곳. 여기에 비 오는 날이 10일 이하인 곳만 보기를 켜면 8곳이 남습니다.")
        rec.click("#dryFilter", after=0.5)
        rec.sleep(4.6)

        # 4. 코트, 패딩
        rec.click("#dryFilter", after=0.3)  # 필터 끄기
        rec.move(900, 560, 0.5)
        rec.click('.chip[data-outfit="coat"]', after=0.5)
        rec.cap("코트를 고르면 1월의 유럽과 동아시아가 나옵니다. 로마 12°C, 이스탄불 9°C, 파리 8°C.")
        rec.sleep(4.2)
        rec.click('.chip[data-outfit="padded"]', after=0.5)
        rec.click('.chip[data-outfit="tee"]', after=0.3)
        rec.click('.mchip[data-month="1"]', after=0.3)
        rec.click('.chip[data-outfit="tee"]', after=0.3)
        # 12월로 되돌리기
        rec.click('.mchip[data-month="12"]', after=0.4)
        rec.cap("다시 12월 반팔로 돌아와서, 이번 주 AI 추천을 기온으로 검산해 봅니다.")
        rec.sleep(2.2)

        # 5. 검산 섹션
        rec.scroll(860, 1.0)
        rec.cap("GenRank.com이 '겨울에 따뜻하게 여행할 수 있는 나라'로 꼽은 14곳입니다.")
        rec.sleep(2.6)
        rec.move(760, 660, 0.6)
        rec.cap("1월 낮 최고기온이 24°C를 넘어 반팔이 맞는 곳은 11곳. 대만과 일본 오키나와는 19°C로 가디건·재킷이 맞습니다.")
        rec.scroll(330, 0.9)
        rec.sleep(3.4)

        # 6. 12개월 표
        rec.cap("AI가 뽑은 나라 44곳을 열두 달 기온 표로 놓았습니다. 칸 색은 옷차림, 숫자는 낮 최고기온 평균입니다.")
        rec.scroll(900, 1.1)
        rec.sleep(2.6)
        rec.move(700, 600, 0.7)
        rec.scroll(520, 1.0)
        rec.sleep(2.2)

        # 7. 태국 1월 칸 클릭 -> 나라 쪽
        cell = page.locator('table.almanac tbody tr').nth(2).locator('td.mc').nth(0).locator('a')
        cell.scroll_into_view_if_needed()
        page.wait_for_timeout(400)
        box = cell.bounding_box()
        page.mouse.move(box["x"] + 4, box["y"] + 8)  # 먼저 표 안으로
        rec.pos = (box["x"] + 4, box["y"] + 8)
        rec.cap("표에서 태국 1월 칸을 누르면 그 나라의 쪽으로 갑니다.")
        rec.sleep(1.4)
        rec.click_xy(box["x"] + box["width"] / 2, box["y"] + 11, dur=0.5, after=0.4)
        page.wait_for_load_state("networkidle", timeout=45000)
        page.wait_for_timeout(600)

        # 8. 나라 쪽
        rec.cap("태국. 기온으로 고른 갈 달은 12월, 1월, 2월입니다. 기준 도시는 방콕.")
        rec.sleep(4.6)
        rec.scroll(520, 1.0)
        rec.cap("열두 달 기온과 옷차림, 갈 달 점수를 표로 보고, AI 6곳이 이 나라를 부른 질문 7개와 AI별 순위를 봅니다.")
        rec.sleep(2.0)
        rec.scroll(760, 1.0)
        rec.sleep(3.0)
        rec.scroll(360, 0.8)
        rec.sleep(1.6)

        # 9. 질문 쪽
        qlink = page.locator('.qevi .ql a').first
        qbox = qlink.bounding_box()
        rec.move(qbox["x"] + 80, qbox["y"] + 14, 0.7)
        rec.cap("질문을 누르면 AI 6곳이 이름을 낸 나라 14곳의 순위와 1월 기온이 나란히 보입니다.")
        rec.sleep(1.6)
        page.mouse.click(qbox["x"] + 80, qbox["y"] + 14)
        page.wait_for_load_state("networkidle", timeout=45000)
        page.wait_for_timeout(600)
        rec.scroll(300, 0.8)
        rec.sleep(3.8)

        # 10. 방법 쪽
        rec.scroll_top()
        hb = page.locator('.masthead nav a[href*="how/"]').bounding_box()
        rec.move(hb["x"] + hb["width"] / 2, hb["y"] + hb["height"] / 2, 0.7)
        rec.cap("어떻게 쟀는지, 기준 도시 44곳, 옷차림 기준, 갈 달 점수와 한계를 방법 쪽에 적었습니다.")
        page.mouse.click(hb["x"] + hb["width"] / 2, hb["y"] + hb["height"] / 2)
        page.wait_for_load_state("networkidle", timeout=45000)
        page.wait_for_timeout(500)
        rec.sleep(3.6)
        rec.scroll(620, 1.0)
        rec.sleep(2.0)

        # 11. 월별 쪽
        rec.scroll_top()
        mb = page.locator('.masthead nav a[href*="m/"]').bounding_box()
        rec.move(mb["x"] + mb["width"] / 2, mb["y"] + mb["height"] / 2, 0.7)
        page.mouse.click(mb["x"] + mb["width"] / 2, mb["y"] + mb["height"] / 2)
        page.wait_for_load_state("networkidle", timeout=45000)
        page.wait_for_timeout(500)
        rec.cap("달마다 쪽도 따로 있습니다. 1월에 갈 만한 나라 44곳을 옷차림별로 봅니다.")
        rec.sleep(2.0)
        first = page.locator('table.monthtable tbody a').first
        fb = first.bounding_box()
        rec.move(fb["x"] + fb["width"] / 2, fb["y"] + fb["height"] / 2, 0.6)
        page.mouse.click(fb["x"] + fb["width"] / 2, fb["y"] + fb["height"] / 2)
        page.wait_for_load_state("networkidle", timeout=45000)
        page.wait_for_timeout(500)
        rec.sleep(3.2)
        rec.scroll(520, 1.0)
        rec.sleep(2.0)

        # 12. 처음으로
        rec.scroll_top()
        wb = page.locator('.wordmark').bounding_box()
        rec.move(wb["x"] + wb["width"] / 2, wb["y"] + wb["height"] / 2, 0.7)
        page.mouse.click(wb["x"] + wb["width"] / 2, wb["y"] + wb["height"] / 2)
        page.wait_for_load_state("networkidle", timeout=45000)
        page.wait_for_timeout(600)
        rec.cap("출처: GenRank.com. AI가 뽑은 여행지, 옷차림으로 고른 갈 달.")
        rec.sleep(4.0)
        rec.cap("")
        rec.sleep(0.8)

        total = rec.now()
        rec.mark(f"end {total}s")
        ctx.close()
        browser.close()

    webms = sorted(OUT.glob("*.webm"))
    log = {"url": URL, "total": total, "video": str(webms[-1]) if webms else None, "events": rec.log}
    (ROOT / "media" / "recording_log.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    print("total", total, "video", webms)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
