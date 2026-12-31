# 갈 달 V7 제출 준비 메모 (2026-12-31 21:20 KST, 브랜치 `v7-prep`)

6차 채점(2027-01-01 00:00 KST 시작)은 `main` `98c8501` / `gh-pages` `469c515`(V6)를 읽습니다. 이 브랜치의 작업은 아직 `main`·`gh-pages`에 올리지 않았고, GenRank.com 제출 폼도 다시 누르지 않았습니다.

## 1. V6 시연 영상 (실제 화면 녹화, 공개 업로드 완료)

- 파일: `media/galdal-demo-v6.mp4` — 1920×1080, H.264(yuv420p), 25fps, 81.12초, 7,070,133바이트, 무음(합성 음성 없음).
- 녹화: `tools/record_demo_v6.py`가 배포 라이브 `https://kim006z.github.io/galdal/`을 Playwright Chromium으로 실제 클릭·스크롤하며 녹화(`media/recording_log_v6.json`). 도입 로딩 흰 화면 0.85초만 잘라냄.
- YouTube 공개: <https://youtu.be/z7oQ75R_AZY> — 제목 "갈 달 V6 | 종이 인형 옷 입히기·AI가 옷을 말한 답 4편·물가 필터 (GenRank.com 공모전 2027 개발 트랙)", 채널 유자(@유자-k3d), 1280×720 커스텀 썸네일(`media/thumbnail-v6-1280x720.png`), 아동용 아님, 공개.
- 영상 흐름: 첫 화면(0:00) → 종이 인형 반팔→가디건·재킷→패딩→반팔(0:08, 12월 기준 17/5/2곳) → 1월+반팔 17곳(0:21) → 세계은행 물가 필터 10곳(0:24) → 관심 담기 3곳과 목록 바로 아래 추적함 비교·.ics(0:30) → AI가 옷을 말한 답 4편 원문 대조 표(0:43) → 태국 상세 12개월 막대와 GenRank.com 질문 원문 링크(0:53) → 휴대전화 390px 화면(1:05, 라이브 페이지를 390×844 창에서 실제로 연 화면) → 출처(1:19).
- 프레임 검수: 0.4·11.7·25.2·35.6·47.6·54.1·65.1·74.1초 프레임을 직접 열어 잘림·깨짐·빈 화면 없음 확인.
- 증빙: `work/receipts/galdal-v6-youtube-watch-20261231.png`, `work/receipts/galdal-v6-yt-thumb.jpg`.
- 이전 V4 영상(126.1초, <https://youtu.be/Lhj5FQFwNOY>)은 그대로 공개 상태입니다.

## 2. 디자인과 만듦새 보강 (7.8 → 10.0 겨냥)

- `README.md` 맨 앞에 `## 화면과 스타일 코드 (디자인 근거)` 절 추가: `home-desktop-1440.png`·`clothing-1440.png`·`home-mobile-390.png` 사진 3장 + `site/assets/style.css` 원문 코드 블록 4개(`:root` 색·글꼴 토큰, body·main·.hero 타이포그래피와 간격, 옷·달 단추와 `.chead, .crow` 6칸 그리드, `@media (max-width: 860px)` 390px 규칙) + 간격·글꼴 표.
- `/responsive/` 쪽(생성원 `tools/build_site.py` `build_responsive`) 맨 위에 화면 사진 3장(휴대폰 390 사진 포함)과 "스타일 코드로 보는 디자인 (style.css 원문)" 절(코드 블록 4개 + 간격·글꼴 표 17행) 추가. `site/assets/shots/clothing-1440.png` 추가, `tools/screenshots.py` 복사 목록에 포함.
- 코드 블록은 `style.css`에서 문자열 그대로 잘라낸 것이라 파일과 어긋나면 시험이 잡습니다(`tests/test_site.py::test_responsive_page_quotes_style_css_verbatim`, `test_readme_puts_design_evidence_up_front`).
- 시험: 자료·쪽 346개 + Playwright E2E 49개 = **395개 통과**(`python3 -m pytest -q`, `GALDAL_E2E=1 python3 -m pytest tests/test_e2e.py -q`).

## 3. 7차 제출 체크리스트 (2027-01-01 00:00 KST 6차 채점 확인 직후)

1. 6차 채점 점수·코멘트를 `docs/review_v2.md`에 기록하고, 약한 항목을 `docs/form-description.txt`에 반영(영상 링크를 <https://youtu.be/z7oQ75R_AZY>로, AI 도구 고지는 시험 395개로, 디자인 문단에 스타일 코드·화면 사진 위치 추가).
2. `v7-prep`를 `main`에 병합해 커밋을 만들고 `gh-pages`로 재배포한 뒤, 라이브 `https://kim006z.github.io/galdal/`과 `/responsive/`에서 인형·옷 4편·코드 블록·화면 사진을 확인하고 그 커밋 해시를 제출 폼에 적는다.
3. GenRank.com 개발 트랙 제출 폼(참가번호 0284)에 다시 제출하고 결과 화면·채점 시작 시각을 캡처해 `work/receipts/`에 남기고 `work/events/applied.md`·`work/contest-hub/archive/entries.json` 원장을 갱신한다.
