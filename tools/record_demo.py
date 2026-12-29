#!/usr/bin/env python3
"""배포한 갈 달(V4)을 Chromium 으로 직접 조작하며 화면을 녹화한다.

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
        self.pos = (960.0, 620.0)

    def now(self) -> float:
        return round(time.monotonic() - self.t0, 2)

    def mark(self, what: str) -> None:
        self.log.append({"t": self.now(), "event": what})

    def cap(self, text: str) -> None:
        self.page.evaluate("(t) => window.__gdCap && window.__gdCap(t)", text)
        self.mark("cap: " + text[:60])

    def sleep(self, s: float) -> None:
        self.page.wait_for_timeout(int(s * 1000))

    def center(self, selector: str) -> tuple[float, float]:
        box = self.page.locator(selector).first.bounding_box()
        if not box:
            raise RuntimeError("no box for " + selector)
        return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2

    def move(self, x: float, y: float, dur: float = 0.6) -> None:
        steps = 22
        pos = self.pos
        for i in range(1, steps + 1):
            k = i / steps
            e = k * k * (3 - 2 * k)
            mx = pos[0] + (x - pos[0]) * e
            my = pos[1] + (y - pos[1]) * e
            self.page.mouse.move(mx, my)
            self.page.wait_for_timeout(int(dur * 1000 / steps))
        self.pos = (x, y)

    def scroll_to(self, selector: str, offset: float = -120) -> None:
        """요소를 화면 위쪽(offset 만큼 위)으로 스크롤한다."""
        self.page.evaluate(
            """([sel, off]) => { const el = document.querySelector(sel); if (el) window.scrollTo(0, el.getBoundingClientRect().top + window.scrollY + off); }""",
            [selector, offset],
        )
        self.page.wait_for_timeout(700)

    def click(self, selector: str, dur: float = 0.65, after: float = 0.35) -> None:
        x, y = self.center(selector)
        self.move(x, y, dur)
        self.page.mouse.down()
        self.page.wait_for_timeout(70)
        self.page.mouse.up()
        self.page.wait_for_timeout(int(after * 1000))

    def click_xy(self, x: float, y: float, dur: float = 0.5, after: float = 0.4) -> None:
        self.move(x, y, dur)
        self.page.mouse.down()
        self.page.wait_for_timeout(70)
        self.page.mouse.up()
        self.page.wait_for_timeout(int(after * 1000))

    def scroll(self, dy: int, dur: float = 0.9) -> None:
        self.page.mouse.wheel(0, dy)
        self.page.wait_for_timeout(int(dur * 1000))


def main() -> int:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True, exist_ok=True)
    random.seed(20261229)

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

        page.goto(URL, wait_until="networkidle", timeout=45000)
        page.wait_for_timeout(500)
        rec.mark(f"loaded {rec.now()}s")
        rec.sleep(0.8)

        # 1. 첫 화면과 겨울 감각 성적표
        rec.cap("GenRank.com에서 AI 6곳이 추천한 나라 44곳을 2015~2024년 실제 기온으로 맞췄습니다.")
        rec.sleep(3.4)
        rec.scroll_to("#winterScore", -70)
        rec.move(760, 640, 0.7)
        rec.cap("새 도구. AI 6곳 겨울 감각 성적표. '겨울 따뜻'이라 답한 나라를 1월 기온으로 채점했습니다.")
        rec.sleep(4.4)
        rec.cap("GPT-6 Luna 5/5, 네이버 AI 탭 4/4는 100%. 구글 AI 개요는 7/10으로 70%입니다.")
        rec.sleep(4.2)
        rec.cap("빗나간 나라는 대만 19.2°C, 일본 오키나와 19.4°C, 뉴질랜드 22.7°C. 빠뜨린 반팔 수도 함께 봅니다.")
        rec.sleep(4.4)

        # 2. 옷·달 고르기
        rec.scroll_to("#outfitChips", -220)
        rec.cap("옷과 달을 고르면 그 옷을 입고 갈 수 있는 AI 추천 나라가 나옵니다. 1월을 눌러 봅니다.")
        rec.sleep(2.0)
        rec.click('.mchip[data-month="1"]', after=0.5)
        rec.cap("1월 반팔 17곳. '비 오는 날이 10일 이하'를 켜면 8곳이 남습니다.")
        rec.click("#dryFilter", after=0.5)
        rec.sleep(4.0)
        rec.click("#dryFilter", after=0.4)
        rec.sleep(0.8)

        # 3. 관심 담기
        rec.scroll_to("#rows", -20)
        rec.cap("목록에서 관심 담기를 누르면 이 브라우저에 최대 5곳까지 저장됩니다.")
        rec.sleep(1.2)
        for i in (0, 1):
            row_i = page.locator("#rows li.crow").nth(i)
            row_i.scroll_into_view_if_needed()
            page.wait_for_timeout(300)
            wb = row_i.locator(".watchbtn").bounding_box()
            rec.click_xy(wb["x"] + wb["width"] / 2, wb["y"] + wb["height"] / 2, dur=0.6, after=0.5)
        rec.sleep(2.2)

        # 4. AI 순위 역전 검산
        rec.scroll_to("#invert", -60)
        rec.cap("AI 순위 역전 검산. 1월 반팔이면 AI 상위 10곳 중 6곳만 맞고, 일본 1위·이탈리아 4위·대만 5위·스페인 8위는 다릅니다.")
        rec.sleep(5.2)
        rec.cap("반대로 순위는 낮아도 기온이 딱 맞는 곳은 아랍에미리트 46위 24.1°C·점수 99.8, 라오스 17위, 인도 28위입니다.")
        rec.sleep(4.8)

        # 5. 내 관심 나라 추적함
        rec.scroll_to("#watch", -60)
        rec.cap("내 관심 나라 추적함. 저장한 날의 순위와 기온 판정을 지금 값과 견줘 보여 줍니다.")
        rec.sleep(4.4)
        x, y = rec.center("#watchIcs")
        rec.move(x, y, 0.7)
        rec.cap("다음 주 월요일 갱신 알림도 캘린더 파일(.ics)로 받습니다.")
        rec.sleep(3.6)

        # 6. 달을 바꾸면 역전 검산도 바뀐다
        rec.scroll_to("#outfitChips", -220)
        rec.click('.mchip[data-month="7"]', after=0.5)
        rec.scroll_to("#invertTitle", -200)
        rec.cap("달을 7월로 바꾸면 역전 검산이 바로 바뀝니다. 7월 반팔이면 AI 상위 10곳 모두가 맞습니다.")
        rec.sleep(3.6)
        rec.scroll_to("#outfitChips", -220)
        rec.click('.mchip[data-month="1"]', after=0.5)
        rec.sleep(0.6)

        # 7. 나라 쪽: 몰디브
        rec.scroll_to("#rows", -10)
        row = page.locator('#rows li.crow[data-slug="몰디브"]')
        row.scroll_into_view_if_needed()
        page.wait_for_timeout(400)
        box = row.locator(".cname").bounding_box()
        rec.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, 0.6)
        rec.cap("나라를 누르면 기온으로 고른 갈 달과 12개월 표가 나옵니다.")
        rec.sleep(1.4)
        rec.click_xy(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, dur=0.4, after=0.5)
        page.wait_for_load_state("networkidle", timeout=45000)
        page.wait_for_timeout(500)
        rec.cap("몰디브. 기온으로 고른 갈 달은 12월, 1월, 2월입니다. 여기서도 관심 담기를 누를 수 있습니다.")
        rec.sleep(3.6)
        b = page.locator("#watchCountry").bounding_box()
        rec.move(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2, 0.6)
        rec.click_xy(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2, dur=0.3, after=0.6)
        rec.cap("관심 나라에 담았습니다. 처음 화면 추적함에서 다시 견줘 봅니다.")
        rec.sleep(3.0)
        rec.scroll(620, 1.0)
        rec.sleep(2.6)

        # 8. 질문 쪽
        rec.scroll_to(".qevi", -30)
        link = page.locator(".qevi .ql a").first
        lb = link.bounding_box()
        rec.move(lb["x"] + 120, lb["y"] + 14, 0.6)
        rec.cap("질문을 누르면 AI 6곳이 이름을 낸 나라의 순위와 1월 기온이 나란히 보입니다.")
        rec.sleep(1.4)
        rec.click_xy(lb["x"] + 120, lb["y"] + 14, dur=0.4, after=0.5)
        page.wait_for_load_state("networkidle", timeout=45000)
        page.wait_for_timeout(500)
        rec.scroll(260, 0.8)
        rec.sleep(3.4)

        # 9. 화면 점검 쪽
        page.goto(URL + "responsive/", wait_until="networkidle", timeout=45000)
        page.wait_for_timeout(400)
        rec.cap("화면 점검 쪽. 1920·1440·1280·768·390px 여섯 쪽 가로 넘침이 모두 0px입니다.")
        rec.sleep(4.6)
        rec.scroll_to("h2:nth-of-type(2)", -120)
        rec.cap("휴대폰 390px 목록 한 줄은 세 칸 그리드로 접힙니다. 글꼴 용량과 명도 대비도 숫자로 적었습니다.")
        rec.sleep(4.4)
        rec.scroll(620, 0.9)
        rec.sleep(2.8)

        # 10. 방법 쪽과 자동 갱신 기록
        page.goto(URL + "how/", wait_until="networkidle", timeout=45000)
        page.wait_for_timeout(400)
        rec.cap("방법 쪽에 계산식과 한계, 주간 자동 갱신의 실제 실행 기록을 적었습니다.")
        rec.sleep(4.2)
        rec.scroll_to(".runproof", -260)
        rec.cap("GitHub Actions weekly-refresh가 실제로 성공한 실행 링크입니다. API 16건을 다시 받아 69쪽을 배포했습니다.")
        rec.sleep(4.6)

        # 11. 처음으로
        page.goto(URL, wait_until="networkidle", timeout=45000)
        page.wait_for_timeout(500)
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
