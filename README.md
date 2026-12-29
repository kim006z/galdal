# 갈 달

GenRank.com에서 AI 6곳이 추천한 나라 44곳을 실제 기온과 맞춰, 입고 싶은 옷과 달로 여행지를 고르게 해 주는 표입니다. GenRank.com 개발·영상 공모전 2027(개발 트랙) 출품작입니다.

공개 주소: <https://kim006z.github.io/galdal/> · 화면 점검 쪽: <https://kim006z.github.io/galdal/responsive/>

여는 순간: 12월 마지막 주말, 1월에 연차를 내고 해외로 나가려는 사람이 그 달에 뭘 입고 어디로 갈지 정할 때 엽니다. 첫 화면에서 옷차림(반팔, 얇은 긴팔, 가디건·재킷, 코트, 패딩)과 달(1월~12월)을 고르면 그 옷을 입고 갈 수 있는 AI 추천 나라가 나옵니다. 예를 들어 1월에 반팔을 고르면 17곳, 거기에 "비 오는 날이 10일 이하인 곳만"을 더하면 태국, 베트남, 캄보디아, 라오스, 인도, 아랍에미리트, 몰디브, 쿠바 8곳이 남습니다.

## 실행 방법

```bash
python3 -m http.server 8000 --directory site            # http://localhost:8000 에서 열기
python3 -m pytest -q                                    # 336개 (자료·쪽 검사)
GALDAL_E2E=1 python3 -m pytest tests/test_e2e.py -q     # 44개 (Playwright Chromium, 합계 380개)
```

E2E 시험은 `/workspace/.local/chromium-libs`의 공유 라이브러리를 씁니다. 다른 기계에서는 `tests/test_e2e.py`의 `LIBS`·`FONTCONFIG` 경로를 그 기계의 것으로 바꾸거나 `playwright install chromium` 뒤 기본값으로 돌리면 됩니다. 새 측정 주 데이터 받기와 정적 쪽 다시 만들기는 아래 ‘자동 갱신’ 절에 있습니다.

## 무엇을 보여 주나

- **AI 6곳 겨울 감각 성적표** (옷·달로 고른 목록 아래): GenRank.com 질문 "겨울에 따뜻하게 여행할 수 있는 나라 어디야?"에 AI 6곳이 **각각** 이름을 낸 나라를 1월 낮 최고기온(2015~2024년 ERA5 평년값)으로 채점합니다. 6곳을 합치면 이름이 나온 14곳 가운데 11곳(79%)이 반팔(24°C 이상)이 맞고, AI마다 적중률은 70~100%로 갈립니다. GPT-6 Luna 5/5(100%) · 네이버 AI 탭 4/4(100%) · 네이버 AI 브리핑 4/5(80%) · Gemini 3.5 Flash-Lite 4/5(80%) · Claude Haiku 5.5 7/9(78%) · 구글 AI 개요 7/10(70%). "빗나간 나라"(예: 대만 19.2°C·일본 오키나와 19.4°C 가디건·재킷, 뉴질랜드 오클랜드 22.7°C 얇은 긴팔)와 "빠뜨린 반팔"(1월 반팔이 맞는 11곳 가운데 그 AI가 이름을 안 낸 수)을 함께 보여 줍니다. 모든 수는 스냅샷의 질문별 `per_model`(어느 AI가 어느 나라를 불렀나)에서 계산하고 시험이 고정합니다.
- **AI 순위 역전 검산** (옷·달을 바꾸면 바로 바뀜): GenRank.com 국가 순위 1~10위를 고정하고, 고른 달에 그 옷차림이 실제로 맞는 곳이 몇 곳인지 셉니다. 예를 들어 1월 반팔이면 상위 10곳 중 6곳만 맞고 일본(1위, 19.4°C 가디건·재킷)·이탈리아(4위, 12.2°C 코트)·대만(5위)·스페인(8위, 13.6°C 코트)은 다릅니다. 반대로 순위는 낮아도 기온이 딱 맞는 곳으로 아랍에미리트(46위, 두바이 24.1°C·비 3일·갈 달 점수 99.8), 라오스(17위, 94.6), 인도(28위, 뭄바이 29.3°C·비 0일·91.5)를 보여 줍니다. 국가 순위는 7개 질문의 이름 언급을 모은 값이라 계절과 무관하고, 그래서 순위와 그 달 기온이 자주 어긋납니다.
- **내 관심 나라 추적함** (localStorage, 최대 5곳): 목록·나라 쪽의 "관심 담기" 토글을 누르면 그 나라의 저장 날짜, 당시 국가 순위, 그 달의 기온·옷차림만 이 브라우저에 저장합니다. 다시 열 때 "저장 2026-12-29 57위 → 지금 54위 (▲3 올랐습니다)"처럼 순위와 기온 판정을 지금 값과 견줘 보여 주고, "다음 주 월요일 갱신 알림(.ics)"을 누르면 다음 월요일 08시(한국 시간) 일정이 든 캘린더 파일을 받습니다. 서버 전송·계정 없음.
- 옷과 달로 고르는 목록: 나라마다 낮 최고·밤 최저기온, 비 오는 날 수, 이 나라를 1위로 꼽은 GenRank.com 질문, 지난주와 견준 순위 변동(▲▼), 지금 이 순간의 기온(Open-Meteo 현재 날씨, 브라우저에서 바로 부름). 옷과 달을 바꾸면 주소에도 `?outfit=tee&month=1&dry=1`처럼 들어가서 그대로 공유할 수 있습니다. 고른 달과 옷차림에 맞는 나라가 없으면(예: 7월 패딩) 목록 자리에 "이 달에 패딩 차림인 나라는 없습니다. 다른 달이나 다른 옷을 골라 보세요."라고 안내합니다.
- 지금 기온의 로딩·실패 처리: 요청하는 동안 "현재 기온을 불러오는 중…"을 먼저 보여 주고, `AbortController`로 **4초 타임아웃**을 겁니다. 응답이 없거나 연결이 끊기면 "지금 기온을 불러오지 못해 평년 기온만 보여 드립니다. (4초 안에 응답이 없었습니다 / 연결이 끊어졌거나 응답 오류)" 안내와 함께 평년 기온 목록·필터를 그대로 씁니다. 첫 화면·월별 쪽·나라 쪽 모두 같고, Playwright E2E 시험이 응답을 일부러 막거나 늦춰 확인합니다.
- 이번 주 변동: 지난 측정 주(2026-12-20)와 비교해 44곳 가운데 31곳의 순위가 바뀌었고, 가장 많이 오른 곳은 모리셔스(85위→57위), 쿠바(72위→54위), 폴란드(55위→43위)입니다. 매주 일요일 새 측정 주가 시작되고 다음 판이 나오면, 이 쪽이 지난 판이면 "새 측정 주가 시작되었습니다" 안내가 뜹니다.
- 이번 주 발견: GenRank.com 질문 7개에 AI 6곳이 쓴 답변 원문 42개를 읽어, 달이나 계절(겨울, 건기, 우기 등)을 말한 답변이 20개뿐임을 셌습니다. "역사와 문화 볼거리 많은 나라"는 6곳 중 0곳이 시기를 말했습니다. 신혼여행 1위 몰디브(말레)는 1월 비 오는 날 9일, 5월 25일이고, 겨울 따뜻 1위 태국(방콕)은 1월 3일, 9월 27일입니다.
- 이번 주 검산: "겨울에 따뜻하게 여행할 수 있는 나라" 질문에 이름이 나온 14곳의 AI 순위·이름 낸 AI·1월 낮 최고기온·옷차림 표.
- 44곳 × 12개월 표: 줄은 GenRank.com 국가 순위 순, 칸은 달마다의 옷차림과 낮 최고기온입니다. 나라를 누르면 그 나라의 갈 달(기온으로 고른 상위 세 달), 12개월 막대그래프, 달별 "담기" 단추(그 달 15일 저녁 8시 "출국 후보" 일정을 휴대폰 캘린더에 넣는 .ics 파일), "정했으면" 할 일(GenRank.com이 뽑은 예약 플랫폼 1~3위와 항공사 1~3위, 예약 질문 원문), AI 6곳이 이 나라를 부른 질문 7개와 AI별 순위가 나옵니다.
- 월별 쪽(`/m/1/` … `/m/12/`), 나라별 쪽(`/c/태국/` …), 질문별 쪽(`/q/…/`), 방법 쪽(`/how/`), 화면 점검 쪽(`/responsive/`)이 각각 따로 열립니다. 쪽마다 제목, 설명, 공유 그림(og:image), GenRank.com 원문 링크, 측정 주가 붙습니다.
- 달을 정한 뒤에는 GenRank.com이 뽑은 여행사·예약 플랫폼(1위 여기어때)과 항공사(1위 Singapore Airlines)로 이어집니다.

화면에는 "출처: GenRank.com"과 측정 주(2026-12-27)가 모든 쪽에 표시됩니다.

## 화면 점검 (휴대폰·반응형) 수치

`/responsive/` 쪽에 같은 내용을 표와 글로 적었고, 측정값은 `tools/measure_responsive.py`가 실제 Chromium으로 재어 `data/responsive_check.json`에 남깁니다.

- 가로 넘침: 1920·1440·1280·768·390px 다섯 폭 × 여섯 쪽(처음, 월별, 나라, 질문, 방법, 화면 점검) 모두 **0px** (`document.documentElement.scrollWidth − window.innerWidth`). 넓은 표는 쪽이 아니라 표 상자(.tablewrap) 안에서만 가로로 밀립니다.
- 휴대폰 390px 열 배치: 860px 이하에서 열 머리줄(.chead)은 `display: none`, 목록 한 줄(.crow)은 `grid-template-columns: 41.6px 159.5px 132.9px`(2.6rem 1fr auto)와 `grid-template-areas: "rank who temp" "rank rain why" "rank now why"`로 접힙니다. 왼쪽에 AI 순위, 오른쪽 위에 낮·밤 기온, 아래 줄에 비 오는 날과 AI가 부른 질문, 맨 아래 지금 기온, 나라 이름 아래 "관심 담기" 단추. 본문 글씨 16px, 쪽 좌우 여백 18px. 성적표 표는 모바일에서 이름·적중률·1월 반팔·빗나간 나라·빠뜨린 반팔이 카드처럼 줄바꿈됩니다.
- 넓은 화면(1280px 이상): 본문 최대 폭 1120px, 좌우 여백 28px, 목록 여섯 칸 그리드, 본문 글씨 17px.
- 글꼴: Noto Sans/Serif CJK KR 서브셋 자체 호스팅 `galdal-sans.woff2` 58,372바이트(57.0KB) + `galdal-serif.woff2` 116,236바이트(113.5KB), 합계 174,608바이트(170.5KB). 외부 글꼴·이미지 요청 0.
- 처음 화면 무게: HTML 187,172바이트, CSS 22,161바이트, JS 세 파일 31,612바이트.
- 명도 대비(WCAG 2.1): 본문 잉크/종이 15.27:1, 보조 글씨 5.05:1, 온도 다섯 색 4.65·4.21·3.49·4.66·8.42:1(큰 글씨 3:1 기준, 얇은 긴팔 색을 #a85f12로 어둡게 조정), 옷차림 꼬리표 5.34~9.03:1. 모든 짝이 기준을 넘습니다(최저 3.49:1).

## 어떻게 쟀나

1. GenRank.com API v2에서 ‘국가’ 카테고리(places-travel-countries)의 국가 순위, 질문 7개, 질문별 결과(6곳의 답변에 나온 나라와 순위), 예약 플랫폼·항공사 순위를 받아 `data/snapshot.json`으로 저장했습니다 (측정 주 2026-12-27, 방법론 7.3, 2026-12-29 다시 받음).
2. 질문 7개의 답변에 이름이 나온 나라 44곳을 골랐습니다. 나라마다 기준 도시 한 곳을 정했고(AI 답변에 도시가 나오면 그 도시, 아니면 수도나 대표 도시), Open-Meteo의 ERA5 재분석 자료로 2015~2024년 하루 최고·최저기온과 강수량을 모아 달별 평년값을 냈습니다.
3. 옷차림은 그 달의 낮 최고기온 평균으로 다섯 칸입니다: 반팔 24°C 이상, 얇은 긴팔 20~23°C, 가디건·재킷 14~19°C, 코트 5~13°C, 패딩 5°C 미만.
4. 갈 달 점수 = 100 − |낮 최고 − 24| × 1.6 − (비 오는 날 − 4) × 1.9. 상위 세 달을 ‘기온으로 고른 갈 달’로 표시합니다. 비 오는 날은 하루 강수량 1mm 이상인 날의 달 평균 일수입니다.
5. AI별 겨울 감각 성적표: 질문 ‘겨울 따뜻’의 응답에서 AI마다 이름을 낸 나라만 모아(per_model) 1월 반팔 비율을 적중률로 셉니다. 역전 검산: 국가 순위 1~10위의 그 달 옷차림 일치 수와, 상위 10위 밖에서 그 달 갈 달 점수가 높은 세 곳.

한계는 `/how/`에 적었습니다. 나라마다 한 도시만 쟀고(미국은 괌, 일본은 오키나와), ERA5는 격자 25km 재분석이라 섬나라와 가랑비에서 실제 관측과 다를 수 있으며, 기온은 10년 평년값이지 특정 해의 날씨가 아닙니다. GenRank.com 국가 순위는 7개 질문의 답변에 나온 이름을 세어 매긴 순위이지 관광객 수가 아닙니다. 관심 나라와 알림 일정은 브라우저 localStorage에만 저장됩니다.

## 쓴 GenRank.com API 경로

`GET /api/v2/categories/places-travel-countries` · `/rankings?language=ko&limit=100` · `/questions?language=ko&limit=50` · `GET /api/v2/questions/{slug}/results?language=ko` (질문 7개: `travel-countries-best-general`, `-2`, `-3`, `-4`, `-5`, `-6`, `countries-visit-ko`) · `GET /api/v2/categories/services-travel-booking/rankings` · `GET /api/v2/categories/services-travel-airlines/rankings` · `GET /api/v2/models` · `GET /api/v2/runs`

API 키는 환경변수 `GENRANK_API_KEY`로만 읽고 저장소·화면·배포 파일 어디에도 남기지 않습니다. 사이트의 기온·순위는 전부 스냅샷에서 나오고, 브라우저는 Open-Meteo의 현재 기온만 부릅니다.

## 자동 갱신 (실제 실행 기록)

- GitHub Actions `weekly-refresh.yml`이 매주 월요일 08시(한국 시간, cron `0 23 * * 0` UTC)에 GenRank.com API v2 16건을 다시 받아 `data/snapshot.json`과 `site/` 69쪽을 만들고 main에 커밋한 뒤 gh-pages로 배포합니다.
- **2026-12-29 20:26(한국 시간) 실제 실행 성공**: <https://github.com/kim006z/galdal/actions/runs/52510506102> (workflow_dispatch, run #1, 성공). 로그에서 API 16건 모두 `ok`(하루 한도 1000→984), `countries 44 questions 7`, `pages 69`, main 커밋 `92fee28 weekly refresh`, gh-pages 강제 푸시 `b0c8db5...5039487` 확인. 비밀값 `GENRANK_API_KEY`는 2026-12-29 11:15 사용자가 저장소 Actions secret에 등록했습니다. 기록은 `data/weekly_refresh_run.json`, 방법 쪽에도 링크로 적었습니다.
- 새 측정 주 데이터를 손으로 받을 때:

```bash
export GENRANK_API_KEY='볼트에 저장된 GENRANK_API_KEY'   # 값은 저장소에 적지 않는다
python3 tools/fetch_genrank.py --all      # GenRank.com API v2 스냅샷 받기 (분당 30건 제한을 지켜 천천히 부름)
python3 tools/fetch_climate.py            # 기후 평년값 (처음 한 번만. 이미 받은 파일은 건너뜀)
python3 tools/build_data.py               # data/snapshot.json 만들기
python3 tools/build_site.py               # site/ 정적 쪽 69장 만들기
python3 tools/build_fonts.py && python3 tools/build_og.py
python3 tools/measure_responsive.py && python3 tools/build_site.py   # 화면 점검 수치 갱신
```

## 실행과 시험

```bash
python3 -m http.server 8000 --directory site      # http://localhost:8000
python3 -m pytest -q                              # 336개 (자료·쪽 검사)
GALDAL_E2E=1 python3 -m pytest tests/test_e2e.py -q  # 44개 (Playwright Chromium으로 실제 화면 조작)
```

합계 380개가 통과합니다. E2E 시험은 390·1280·1440·1920폭 가로 넘침, 성적표·역전 검산의 필터 반응, 관심 나라 저장·재방문 비교·최대 5곳 제한·빼기·.ics 알림 다운로드, 지금 기온의 로딩 문구와 4초 타임아웃·네트워크 실패 폴백, 휴대폰 조작, 화면 점검 쪽을 확인합니다. `/workspace/.local/chromium-libs`의 공유 라이브러리를 쓰고, 다른 기계에서는 `LIBS`·`FONTCONFIG` 경로를 바꾸거나 `playwright install chromium` 뒤 기본값으로 돌리면 됩니다.

## 폴더

```
tools/fetch_genrank.py        GenRank.com API v2 스냅샷 받기
tools/fetch_climate.py        기준 도시 44곳의 ERA5 월별 평년값 받기 (Open-Meteo)
tools/countries.py            나라 44곳, 기준 도시와 좌표, 옷차림 다섯 칸
tools/build_data.py           스냅샷과 기후를 data/snapshot.json 하나로
tools/build_site.py           site/ 정적 쪽 69장, sitemap, robots (성적표·역전 검산·관심함·화면 점검 쪽 포함)
tools/build_og.py             쪽마다 공유 그림 66장 (1200x630)
tools/build_fonts.py          Noto Serif/Sans CJK KR에서 쓴 글자만 덜어 woff2 로
tools/measure_responsive.py   폭별 가로 넘침·글꼴 용량·명도 대비를 재어 data/responsive_check.json 으로
tools/screenshots.py          README·화면 점검 쪽에 쓰는 화면 사진 (media/screenshots, site/assets/shots)
tools/shots.py                화면 확인용 (로컬 서버와 브라우저)
tools/record_demo.py          시연 영상 녹화 스크립트
site/                         배포하는 정적 사이트 (gh-pages 브랜치 루트)
data/snapshot.json            화면의 모든 GenRank.com 수치와 기온
data/responsive_check.json    화면 점검 실측값
data/weekly_refresh_run.json  weekly-refresh 실제 실행 기록 (run URL)
tests/                        pytest 380개
docs/                         공모전 제출 설명, 모의심사 기록, GenRank API 문서 사본
tools/raw/                    받은 원본 응답 (저장소에는 올리지 않음. fetch 스크립트가 다시 받는다)
```

## 화면

데스크톱 1440폭과 휴대폰 390폭에서 실제 Chromium으로 찍은 사진입니다. 같은 설명을 글로는 `/responsive/` 쪽에 적었습니다.

![처음 화면 (데스크톱 1440): 제목 아래 AI 6곳 겨울 감각 성적표](media/screenshots/home-desktop-1440.png)

![AI 6곳 겨울 감각 성적표 (데스크톱 1440)](media/screenshots/score-desktop-1440.png)

![AI 6곳 겨울 감각 성적표 (휴대폰 390)](media/screenshots/score-mobile-390.png)

![처음 화면 (휴대폰 390)](media/screenshots/home-mobile-390.png)

![AI 순위 역전 검산 (데스크톱 1440, 12월 반팔)](media/screenshots/invert-section-1440.png)

![내 관심 나라 추적함 (데스크톱 1440, 3곳 담은 모습)](media/screenshots/watch-desktop-1440.png)

![이번 주 발견: AI 답변 42개 중 시기를 말한 답변 20개](media/screenshots/season-1440.png)

![AI가 뽑은 나라 44곳, 열두 달 기온](media/screenshots/matrix-1440.png)

![태국 쪽 (데스크톱)](media/screenshots/country-desktop-1440.png)

![태국 쪽 (휴대폰 390)](media/screenshots/country-mobile-390.png)

![겨울 따뜻 질문 쪽](media/screenshots/question-desktop-1440.png)

![화면 점검 쪽 (데스크톱)](media/screenshots/responsive-desktop-1440.png)

![화면 점검 쪽 (휴대폰 390)](media/screenshots/responsive-mobile-390.png)

시연 영상 V4(126.1초, 1920x1080, H.264, 공개): <https://youtu.be/Lhj5FQFwNOY> · 이전 V3 영상(108.8초): <https://youtu.be/6ie31PtFY3g> · 썸네일 `media/thumbnail-1350x900.png` · 영상 원본 `media/galdal-demo.mp4`

## 만든 도구

코드, 데이터 수집 스크립트, 시험, 화면 설계와 문구, 공유 그림, 시연 영상 녹화 스크립트는 AI 코딩 도구 Claude(Pickle 에이전트)로 만들었습니다. 작품의 기획과 방향, 데이터 선택, 제출 결정은 참가자 김정현이 했습니다.

글꼴은 Noto Sans CJK KR과 Noto Serif CJK KR(둘 다 SIL OFL 1.1)을 필요한 글자만 덜어 쓰고, 기온 자료는 Open-Meteo(CC BY 4.0, ERA5 © Copernicus)를 씁니다. GenRank.com 데이터는 이용약관 3조에 따라 출처를 밝히고 씁니다. 출처: GenRank.com.
