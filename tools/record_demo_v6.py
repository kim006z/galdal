#!/usr/bin/env python3
"""배포한 갈 달 V6를 Chromium 으로 실제 클릭·스크롤하며 화면을 녹화한다.

- 1920x1080 뷰포트를 Playwright video 로 녹화 (webm)
- 포인터와 클릭 링, 아래쪽 자막은 녹화용 컨텍스트에만 넣은 오버레이 (앱 파일은 그대로)
- 슬라이드·정적 스크린샷·합성 음성 없음. 실제 클릭과 스크롤만.
- 휴대전화 390px 구간은 라이브 페이지를 390x844 iframe 안에서 실제로 띄워 보여 준다.

실행: python3 tools/record_demo_v6.py   -> media/raw-v6/*.webm, media/recording_log_v6.json
"""
from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "media" / "raw-v6"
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
                    font-family: "Galdal Sans", "Noto Sans CJK KR", sans-serif; font-size: 29px; line-height: 1.4;
                    letter-spacing: -0.012em; padding: 14px 30px 15px; border-radius: 6px; text-align: center;
                    opacity: 0; transition: opacity 0.2s ease; pointer-events: none; z-index: 2147483646; }
      .gd-ripple { position: fixed; width: 18px; height: 18px; margin-left: -9px; margin-top: -9px; border-radius: 50%;
                   border: 2.5px solid #bd3f24; background: rgba(189,63,36,0.25); pointer-events: none;
                   z-index: 2147483646; animation: gd-rip 0.5s ease-out forwards; }
      @keyframes gd-rip { from { transform: scale(0.5); opacity: 0.95; } to { transform: scale(3.8); opacity: 0; } }
      #gd-stage { position: fixed; inset: 0; background: #1b1815; z-index: 2147483640; display: none;
                  align-items: center; justify-content: center; flex-direction: column; gap: 18px; }
      #gd-stage.on { display: flex; }
      #gd-stage .glabel { color: #d6ccb7; font-family: "Galdal Sans", sans-serif; font-size: 19px; letter-spacing: 0.12em; }
      #gd-stage .glabel strong { color: #f3eee2; font-weight: 400; }
      #gd-stage .gphone { width: 414px; height: 868px; box-sizing: border-box; padding: 12px; border-radius: 46px;
                          background: #0d0c0b; box-shadow: 0 0 0 1px #3a342b; }
      #gd-stage iframe { display: block; width: 390px; height: 844px; border: 0; border-radius: 34px; background: #f3eee2; }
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

STAGE_JS = r"""
(url) => {
  let s = document.getElementById('gd-stage');
  if (!s) {
    s = document.createElement('div');
    s.id = 'gd-stage';
    s.innerHTML = '<div class="glabel">휴대전화 <strong>390px</strong> · 같은 주소를 390px 창에서 실제로 연 화면</div>' +
      '<div class="gphone"><iframe id="gd-mframe" src="' + url + '" width="390" height="844" scrolling="no"></iframe></div>';
    document.body.appendChild(s);
  }
  s.classList.add('on');
  return new Promise((resolve) => {
    const f = document.getElementById('gd-mframe');
    if (f.dataset.ready === '1') { resolve(true); return; }
    f.addEventListener('load', () => { f.dataset.ready = '1'; setTimeout(() => resolve(true), 600); }, { once: true });
  });
}
"""


class Rec:
    def __init__(self, page, t0: float):
        self.page = page
        self.t0 = t0
        self.log: list[dict] = []
        self.pos = (960.0, 560.0)

    def now(self) -> float:
        return round(time.monotonic() - self.t0, 2)

    def mark(self, what: str) -> None:
        self.log.append({"t": self.now(), "event": what})

    def cap(self, text: str) -> None:
        self.page.evaluate("(t) => window.__gdCap && window.__gdCap(t)", text)
        self.mark("cap: " + text[:70])

    def sleep(self, s: float) -> None:
        self.page.wait_for_timeout(int(s * 1000))

    def center(self, selector: str) -> tuple[float, float]:
        box = self.page.locator(selector).first.bounding_box()
        if not box:
            raise RuntimeError("no box for " + selector)
        return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2

    def move(self, x: float, y: float, dur: float = 0.55) -> None:
        steps = 20
        pos = self.pos
        for i in range(1, steps + 1):
            k = i / steps
            e = k * k * (3 - 2 * k)
            mx = pos[0] + (x - pos[0]) * e
            my = pos[1] + (y - pos[1]) * e
            self.page.mouse.move(mx, my)
            self.page.wait_for_timeout(int(dur * 1000 / steps))
        self.pos = (x, y)

    def scroll_to(self, selector: str, offset: float = -120, dur: float = 0.7) -> None:
        loc = self.page.locator(selector).first
        if loc.count() == 0:
            raise RuntimeError("no element for scroll: " + selector)
        target = loc.evaluate(
            "(el, off) => Math.max(0, el.getBoundingClientRect().top + window.scrollY + off)", offset
        )
        self.scroll_y(target, dur)

    def scroll_y(self, target: float, dur: float = 0.7) -> None:
        start = self.page.evaluate("() => window.scrollY")
        steps = max(8, int(dur * 30))
        for i in range(1, steps + 1):
            k = i / steps
            e = k * k * (3 - 2 * k)
            self.page.evaluate("(y) => window.scrollTo(0, y)", start + (target - start) * e)
            self.page.wait_for_timeout(int(dur * 1000 / steps))

    def click(self, selector: str, dur: float = 0.55, after: float = 0.35) -> None:
        x, y = self.center(selector)
        self.move(x, y, dur)
        self.page.mouse.down()
        self.page.wait_for_timeout(70)
        self.page.mouse.up()
        self.page.wait_for_timeout(int(after * 1000))

    def click_xy(self, x: float, y: float, dur: float = 0.45, after: float = 0.35) -> None:
        self.move(x, y, dur)
        self.page.mouse.down()
        self.page.wait_for_timeout(70)
        self.page.mouse.up()
        self.page.wait_for_timeout(int(after * 1000))

    def click_watch(self, slug: str) -> None:
        btn = self.page.locator(f'#rows li.crow[data-slug="{slug}"] .watchbtn')
        box = btn.bounding_box()
        if not box:
            raise RuntimeError("no watch button for " + slug)
        self.click_xy(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, dur=0.4, after=0.25)


def main() -> int:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True, exist_ok=True)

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

        page.goto(URL, wait_until="load", timeout=45000)
        page.wait_for_timeout(1400)
        rec.mark(f"loaded {rec.now()}s")
        rec.sleep(0.4)

        # 1. 첫 화면
        rec.cap("갈 달 V6. GenRank.com에서 AI 6곳이 추천한 나라 44곳에 10년 기온으로 옷 528벌을 입혀 봤습니다.")
        rec.sleep(3.8)

        # 2. 종이 인형 옷 입히기 (반팔 → 가디건·재킷 → 패딩 → 반팔)
        dx, dy = rec.center("#doll svg")
        rec.move(dx, dy + 40, 0.6)
        rec.cap("첫 화면 오른쪽, 옷 다섯 벌을 겹쳐 그린 종이 인형이 있습니다.")
        rec.sleep(1.6)
        rec.click('.chip[data-outfit="jacket"]', after=0.45)
        rec.cap("가디건·재킷을 누르면 인형이 갈아입고, 12월 기준 44곳 중 5곳이 이 차림이라고 알려 줍니다.")
        rec.sleep(2.4)
        rec.click('.chip[data-outfit="padded"]', after=0.45)
        rec.cap("패딩을 누르면 패딩 차림. 12월에 패딩이 맞는 나라는 44곳 중 2곳뿐입니다.")
        rec.sleep(2.3)
        rec.click('.chip[data-outfit="tee"]', after=0.45)
        rec.cap("다시 반팔을 누르면 44곳 중 17곳. 인형이 지금 고른 옷의 결과 개수를 말해 줍니다.")
        rec.sleep(2.2)

        # 3. 1월 + 반팔 + 물가 필터
        rec.click('.mchip[data-month="1"]', after=0.45)
        rec.cap("1월로 바꾸면 1월 반팔 17곳이 나옵니다.")
        rec.sleep(1.8)
        rec.click('label.drybox:has(#priceFilter)', after=0.45)
        rec.cap("‘물가가 한국보다 싼 곳만 보기(세계은행)’를 켜면 10곳만 남습니다.")
        rec.sleep(2.2)
        rec.scroll_to("#result", -96, 0.7)
        rec.move(520, 520, 0.5)
        rec.cap("베트남·태국·인도네시아… 한국보다 물가가 싼 나라만 추립니다.")
        rec.sleep(1.8)

        # 4. 관심 담기 → 목록 바로 아래 추적함
        rec.cap("목록에서 ‘관심 담기’를 누르면…")
        rec.sleep(0.7)
        for slug in ("베트남", "태국", "인도네시아"):
            rec.click_watch(slug)
        rec.sleep(0.5)
        rec.scroll_to("#watch", -70, 0.8)
        rec.cap("목록 바로 아래 ‘내 관심 나라 추적함’에 쌓이고, 저장한 날의 순위·기온을 지금 값과 견줘 ‘→ 지금’으로 보여 줍니다.")
        rec.sleep(3.0)
        wx, wy = rec.center("#watchList li.watchitem")
        rec.move(wx + 220, wy + 14, 0.5)
        rec.sleep(0.5)
        ix, iy = rec.center("#watchIcs")
        rec.move(ix, iy, 0.5)
        rec.cap("다음 주 월요일 갱신 알림도 캘린더 파일(.ics)로 받습니다.")
        rec.sleep(1.8)

        # 5. AI가 옷을 말한 답 4편
        rec.scroll_to("#clothing", -58, 0.85)
        rec.move(900, 300, 0.5)
        rec.cap("새 발견. AI 6곳이 쓴 나라 추천 답 42편 50,516자에서 ‘뭘 입을지’를 말한 답은 4편뿐이었습니다.")
        rec.sleep(3.0)
        tx, ty = rec.center(".clothingtable tbody tr:nth-child(1) td.cquote")
        rec.move(tx, ty, 0.5)
        rec.cap("네 문장을 원문 그대로 싣고 10년 기온과 대조했습니다. 대만·베트남 남부는 맞고, 치앙마이는 우리가 잰 도시가 아닙니다.")
        rec.sleep(3.4)

        # 6. 나라 상세 페이지
        rec.scroll_to("#result", -110, 0.8)
        rec.cap("다시 목록에서 나라를 눌러 봅니다.")
        rec.sleep(0.7)
        cx, cy = rec.center('#rows li.crow[data-slug="태국"] .cname')
        rec.click_xy(cx, cy, dur=0.45, after=0.4)
        page.wait_for_load_state("load", timeout=45000)
        page.wait_for_timeout(1100)
        rec.mark("country page loaded")
        rec.cap("나라 상세. 기온으로 고른 갈 달 12월·1월·2월과 열두 달 기온 막대가 나옵니다.")
        rec.sleep(3.0)
        rec.scroll_to("text=AI 6곳이 이 나라를 부른 질문", -120, 0.85)
        rec.cap("AI 6곳이 이 나라를 부른 질문마다 ‘GenRank.com 질문’ 원문 링크가 붙어 있습니다.")
        rec.sleep(2.6)
        rec.scroll_to("text=GenRank.com에서 태국 페이지 보기", -640, 0.8)
        rec.cap("맨 아래 ‘GenRank.com에서 태국 페이지 보기’로 원문을 확인합니다.")
        rec.sleep(2.4)

        # 7. 휴대전화 390px (라이브 페이지를 390x844 iframe 에서 실제로 연다)
        page.goto(URL + "?outfit=tee&month=1", wait_until="load", timeout=45000)
        page.wait_for_timeout(1100)
        page.evaluate(STAGE_JS, URL + "?outfit=tee&month=1")
        rec.mark("mobile stage ready")
        rec.cap("휴대전화 390px. 같은 주소를 390px 창에서 실제로 연 화면입니다.")
        rec.sleep(2.8)
        rec.cap("인형 그림 대신 설명 줄만 남기고, 옷·달 단추가 첫 화면 안에 들어옵니다.")
        rec.sleep(2.2)

        def mscroll(target_sel: str, offset: float, dur: float) -> None:
            tx = page.evaluate(
                """([sel, off]) => { const d = document.getElementById('gd-mframe').contentDocument;
                     const el = d.querySelector(sel); if (!el) return 0;
                     return Math.max(0, el.getBoundingClientRect().top + d.documentElement.scrollTop + off); }""",
                [target_sel, offset],
            )
            steps = max(10, int(dur * 30))
            for i in range(1, steps + 1):
                k = i / steps
                e = k * k * (3 - 2 * k)
                page.evaluate("(y) => document.getElementById('gd-mframe').contentWindow.scrollTo(0, y)", tx * e)
                page.wait_for_timeout(int(dur * 1000 / steps))

        mscroll("#result", -60, 1.0)
        rec.cap("목록 한 줄은 세 칸 그리드로 접히고, 가로 넘침은 0px입니다.")
        rec.sleep(2.6)
        mscroll("#watch", -30, 0.9)
        rec.cap("관심 나라 추적함까지 휴대전화에서 그대로 이어집니다.")
        rec.sleep(2.4)

        # 8. 처음으로
        page.evaluate("() => { const s = document.getElementById('gd-stage'); if (s) s.remove(); }")
        page.goto(URL, wait_until="load", timeout=45000)
        page.wait_for_timeout(1100)
        rec.move(960, 620, 0.4)
        rec.cap("출처: GenRank.com · AI가 뽑은 여행지, 옷차림으로 고른 갈 달.")
        rec.sleep(2.8)
        rec.cap("")
        rec.sleep(0.6)

        total = rec.now()
        rec.mark(f"end {total}s")
        ctx.close()
        browser.close()

    webms = sorted(OUT.glob("*.webm"))
    log = {"url": URL, "total": total, "video": str(webms[-1]) if webms else None, "events": rec.log}
    (ROOT / "media" / "recording_log_v6.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
    print("total", total, "video", webms)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
