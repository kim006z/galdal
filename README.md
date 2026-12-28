# 갈 달

GenRank.com에서 AI 6곳이 추천한 나라 44곳을 실제 기온과 맞춰, 입고 싶은 옷과 달로 여행지를 고르게 해 주는 표입니다. GenRank.com 개발·영상 공모전 2027(개발 트랙) 출품작입니다.

공개 주소: <https://kim006z.github.io/galdal/>

여는 순간: 12월 마지막 주말, 1월에 연차를 내고 해외로 나가려는 사람이 그 달에 뭘 입고 어디로 갈지 정할 때 엽니다. 첫 화면에서 옷차림(반팔, 얇은 긴팔, 가디건·재킷, 코트, 패딩)과 달(1월~12월)을 고르면 그 옷을 입고 갈 수 있는 AI 추천 나라가 나옵니다. 예를 들어 1월에 반팔을 고르면 17곳, 거기에 "비 오는 날이 10일 이하인 곳만"을 더하면 태국, 베트남, 캄보디아, 라오스, 인도, 아랍에미리트, 몰디브, 쿠바 8곳이 남습니다.

## 무엇을 보여 주나

- 옷과 달로 고르는 목록: 나라마다 낮 최고·밤 최저기온, 비 오는 날 수, 이 나라를 1위로 꼽은 GenRank.com 질문, 지난주와 견준 순위 변동(▲▼), 지금 이 순간의 기온(Open-Meteo 현재 날씨, 브라우저에서 바로 부름). 옷과 달을 바꾸면 주소에도 `?outfit=tee&month=1&dry=1`처럼 들어가서 그대로 공유할 수 있습니다.
- 이번 주 변동: 지난 측정 주(2026-12-20)와 비교해 44곳 가운데 31곳의 순위가 바뀌었고, 가장 많이 오른 곳은 모리셔스(85위→57위), 쿠바(72위→54위), 폴란드(55위→43위)입니다. 매주 일요일 새 측정 주가 시작되고 다음 판이 나오면, 이 쪽이 지난 판이면 "새 측정 주가 시작되었습니다" 안내가 뜹니다. 이렇게 주말마다 다시 열어 볼 이유가 있습니다.
- 이번 주 발견: GenRank.com 질문 7개에 AI 6곳이 쓴 답변 원문 42개를 읽어, 달이나 계절(겨울, 건기, 우기 등)을 말한 답변이 20개뿐임을 셌습니다. "역사와 문화 볼거리 많은 나라"는 6곳 중 0곳이 시기를 말했습니다. 그래서 1위 나라도 가는 달이 틀리면 비를 맞습니다. 신혼여행 1위 몰디브(말레)는 1월 비 오는 날 9일, 5월 25일이고, 겨울 따뜻 1위 태국(방콕)은 1월 3일, 9월 27일입니다.
- 이번 주 검산: GenRank.com 질문 "겨울에 따뜻하게 여행할 수 있는 나라 어디야?"에 AI 6곳의 답변이 이름을 낸 14곳 가운데, 1월 낮 최고기온 평균이 24°C를 넘는 곳은 11곳이고 대만(타이베이 19.2°C), 뉴질랜드(오클랜드 22.7°C), 일본(오키나와 나하 19.4°C)은 옷차림이 다릅니다.
- 44곳 × 12개월 표: 줄은 GenRank.com 국가 순위 순, 칸은 달마다의 옷차림과 낮 최고기온입니다. 나라를 누르면 그 나라의 갈 달(기온으로 고른 상위 세 달), 12개월 막대그래프, 달별 "담기" 단추(그 달 15일 저녁 8시 "출국 후보" 일정을 휴대폰 캘린더에 넣는 .ics 파일), "정했으면" 할 일(GenRank.com이 뽑은 예약 플랫폼 1~3위와 항공사 1~3위, 예약 질문 원문), AI 6곳이 이 나라를 부른 질문 7개와 AI별 순위가 나옵니다.
- 월별 쪽(`/m/1/` … `/m/12/`), 나라별 쪽(`/c/태국/` …), 질문별 쪽(`/q/…/`), 방법 쪽(`/how/`)이 각각 따로 열립니다. 쪽마다 제목, 설명, 공유 그림(og:image), GenRank.com 원문 링크, 측정 주가 붙습니다.
- 달을 정한 뒤에는 GenRank.com이 뽑은 여행사·예약 플랫폼(1위 여기어때)과 항공사(1위 Singapore Airlines)로 이어집니다.

화면에는 "출처: GenRank.com"과 측정 주(2026-12-27)가 모든 쪽에 표시됩니다.

## 어떻게 쟀나

1. GenRank.com API v2에서 ‘국가’ 카테고리(places-travel-countries)의 국가 순위, 질문 7개, 질문별 결과(6곳의 답변에 나온 나라와 순위), 예약 플랫폼·항공사 순위를 받아 `data/snapshot.json`으로 저장했습니다 (측정 주 2026-12-27, 방법론 7.3).
2. 질문 7개의 답변에 이름이 나온 나라 44곳을 골랐습니다. 나라마다 기준 도시 한 곳을 정했고(AI 답변에 도시가 나오면 그 도시, 아니면 수도나 대표 도시), Open-Meteo의 ERA5 재분석 자료로 2015~2024년 하루 최고·최저기온과 강수량을 모아 달별 평년값을 냈습니다.
3. 옷차림은 그 달의 낮 최고기온 평균으로 다섯 칸입니다: 반팔 24°C 이상, 얇은 긴팔 20~23°C, 가디건·재킷 14~19°C, 코트 5~13°C, 패딩 5°C 미만.
4. 갈 달 점수 = 100 − |낮 최고 − 24| × 1.6 − (비 오는 날 − 4) × 1.9. 상위 세 달을 ‘기온으로 고른 갈 달’로 표시합니다. 비 오는 날은 하루 강수량 1mm 이상인 날의 달 평균 일수입니다.

한계는 `/how/`에 적었습니다. 나라마다 한 도시만 쟀고(미국은 괌, 일본은 오키나와), ERA5는 격자 25km 재분석이라 섬나라와 가랑비에서 실제 관측과 다를 수 있으며, 기온은 10년 평년값이지 특정 해의 날씨가 아닙니다. GenRank.com 국가 순위는 7개 질문의 답변에 나온 이름을 세어 매긴 순위이지 관광객 수가 아닙니다.

## 쓴 GenRank.com API 경로

`GET /api/v2/categories/places-travel-countries` · `/rankings?language=ko&limit=100` · `/questions?language=ko&limit=50` · `GET /api/v2/questions/{slug}/results?language=ko` (질문 7개: `travel-countries-best-general`, `-2`, `-3`, `-4`, `-5`, `-6`, `countries-visit-ko`) · `GET /api/v2/categories/services-travel-booking/rankings` · `GET /api/v2/categories/services-travel-airlines/rankings` · `GET /api/v2/models` · `GET /api/v2/runs`

API 키는 환경변수 `GENRANK_API_KEY`로만 읽고 저장소·화면·배포 파일 어디에도 남기지 않습니다. 사이트의 기온·순위는 전부 스냅샷에서 나오고, 브라우저는 Open-Meteo의 현재 기온만 부릅니다(실패하면 “지금 기온을 불러오지 못해 평년 기온만 보여 드립니다”를 띄우고 평년 기온은 그대로 둡니다).

## 새 측정 주가 나오면

```bash
export GENRANK_API_KEY='볼트에 저장된 GENRANK_API_KEY'   # 값은 저장소에 적지 않는다
python3 tools/fetch_genrank.py --all      # GenRank.com API v2 스냅샷 받기 (분당 30건 제한을 지켜 천천히 부름)
python3 tools/fetch_climate.py            # 기후 평년값 (처음 한 번만. 이미 받은 파일은 건너뜀)
python3 tools/build_data.py               # data/snapshot.json 만들기
python3 tools/build_site.py               # site/ 정적 쪽 68장 만들기
python3 tools/build_og.py && python3 tools/build_fonts.py
```

GenRank.com의 한국 지수는 일요일 00시(한국 시간)에 새 측정 주가 시작되고, 그 주의 측정이 끝나면 `/runs?language=ko`가 `completed`를 돌려줍니다. 스냅샷을 다시 받으면 순위와 이름을 낸 AI 수가 바뀌고, 기온 평년값은 그대로입니다.

저장소에는 같은 일을 매주 월요일 08시(한국 시간)에 자동으로 하는 GitHub Actions 작업(`.github/workflows/weekly-refresh.yml`)이 들어 있습니다. 저장소 Settings → Secrets and variables → Actions에 `GENRANK_API_KEY`를 넣으면 그때부터 저절로 돌고, Actions 화면의 "Run workflow"로 지금 바로 돌릴 수도 있습니다.

## 실행과 시험

```bash
python3 -m http.server 8000 --directory site      # http://localhost:8000
python3 -m pytest -q                              # 322개 (자료·쪽 검사)
GALDAL_E2E=1 python3 -m pytest tests/test_e2e.py -q  # 33개 (Playwright Chromium으로 실제 화면 조작)
```

E2E 시험은 `/workspace/.local/chromium-libs`의 공유 라이브러리를 씁니다. 다른 기계에서는 `LIBS`와 `FONTCONFIG` 경로를 그 기계의 것으로 바꾸거나 `playwright install chromium` 뒤 기본값으로 돌리면 됩니다. GitHub Actions(ci.yml)는 자료·쪽 검사만 돌립니다.

## 폴더

```
tools/fetch_genrank.py   GenRank.com API v2 스냅샷 받기
tools/fetch_climate.py   기준 도시 44곳의 ERA5 월별 평년값 받기 (Open-Meteo)
tools/countries.py       나라 44곳, 기준 도시와 좌표, 옷차림 다섯 칸
tools/build_data.py      스냅샷과 기후를 data/snapshot.json 하나로
tools/build_site.py      site/ 정적 쪽 68장, sitemap, robots
tools/build_og.py        쪽마다 공유 그림 65장 (1200x630)
tools/build_fonts.py     Noto Serif/Sans CJK KR에서 쓴 글자만 덜어 woff2 로
tools/shots.py           화면 확인용 (로컬 서버와 브라우저)
site/                    배포하는 정적 사이트 (gh-pages 브랜치 루트)
data/snapshot.json       화면의 모든 GenRank.com 수치와 기온
tests/                   pytest 355개
docs/                    공모전 제출 설명, 모의심사 기록, GenRank API 문서 사본
tools/raw/               받은 원본 응답 (저장소에는 올리지 않음. fetch 스크립트가 다시 받는다)
```

## 화면

데스크톱 1440폭과 휴대폰 390폭에서 직접 찍은 사진입니다. 휴대폰에서는 목록 행이 세 칸으로 접히고, 12개월 표는 가로로 밀어 봅니다. 두 폭 모두 가로 넘침이 0이고 콘솔 오류와 실패한 요청이 없다는 것을 `tools/check_live.py`와 e2e 시험이 확인합니다.

![처음 화면 (데스크톱 1440)](media/screenshots/home-desktop-1440.png)

![처음 화면 (휴대폰 390)](media/screenshots/home-mobile-390.png)

![이번 주 발견: AI 답변 42개 중 시기를 말한 답변 20개](media/screenshots/season-1440.png)

![AI가 뽑은 나라 44곳, 열두 달 기온](media/screenshots/matrix-1440.png)

![태국 쪽 (데스크톱)](media/screenshots/country-desktop-1440.png)

![태국 쪽 (휴대폰 390)](media/screenshots/country-mobile-390.png)

![겨울 따뜻 질문 쪽](media/screenshots/question-desktop-1440.png)

시연 영상(108.8초, 1920x1080): <https://youtu.be/6ie31PtFY3g> · 썸네일 `media/thumbnail-1350x900.png` · 영상 원본 `media/galdal-demo.mp4`

## 만든 도구

코드, 데이터 수집 스크립트, 시험, 화면 설계와 문구, 공유 그림, 시연 영상 녹화 스크립트는 AI 코딩 도구 Claude(Pickle 에이전트)로 만들었습니다. 작품의 기획과 방향, 데이터 선택, 제출 결정은 참가자 김정현이 했습니다.

글꼴은 Noto Sans CJK KR과 Noto Serif CJK KR(둘 다 SIL OFL 1.1)을 필요한 글자만 덜어 쓰고, 기온 자료는 Open-Meteo(CC BY 4.0, ERA5 © Copernicus)를 씁니다. GenRank.com 데이터는 이용약관 3조에 따라 출처를 밝히고 씁니다. 출처: GenRank.com.
