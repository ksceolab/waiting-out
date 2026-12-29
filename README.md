# 웨이팅 걸어놓고

웨이팅을 건 식당과 남은 팀 수를 넣으면, 기다리는 동안 다녀올 곳과 걸어가는 길, 일어날 시각을 알려 줍니다. 지금은 서울 성수, 홍대, 신사·압구정에서 씁니다.

GenRank.com 개발·영상 공모전 2027 개발 부문 출품작입니다.

## 왜 만들었나
최근 4주(2026년 12월 6일~27일 주) 세 지역의 맛집·카페 질문에 나온 AI 답 408편을 세었습니다. 112편이 웨이팅을 말했지만, 몇 분 기다리는지 말한 답은 0편이었습니다. AI마다 차이도 컸습니다. 웨이팅을 말한 답이 Gemini는 68편 중 41편, 네이버 AI탭은 68편 중 0편이었습니다. 답에 "웨이팅", "대기 줄", "오픈런" 같은 말이 있는지 센 값입니다(`scripts/waiting_build.py`의 `WAIT`).

줄을 포기하고 다른 집을 찾는 서비스가 아니라, **기다리기로 한 사람**이 그 시간을 쓰게 돕습니다.

## 페이지
- 첫 화면: 남은 팀 수로 계산하는 도구, AI마다 웨이팅을 말한 비율, AI가 줄 선다고 한 식당 목록
- `p/`: AI가 추천한 식당마다 한 쪽. AI 몇 곳이 답 몇 편에서 말했는지, 줄 이야기가 나온 주, 걸어서 다녀올 곳
- `q/`: GenRank 질문마다 한 쪽. `r/`: 동네마다 한 쪽
- 쪽마다 제목, 설명, 공유 그림이 다르고, GenRank.com 자료 옆에는 그 식당이나 질문의 GenRank.com 주소와 측정한 주를 적습니다.
- `scripts/waiting_pages.py`가 `scripts/waiting_page.html`과 `waiting/data.json`으로 만듭니다. 첫 화면 말고는 배포할 때마다 새로 만들어서 저장소에 없습니다.

## 시간 계산
1. 웨이팅 앱에 예상 시간이 뜨면 그 시간을 씁니다.
2. 남은 팀 수를 다시 넣으면 그동안 줄어든 속도로 계산합니다.
3. 전에 이 식당에서 기다린 기록이 있으면 그 속도로 계산합니다. "식당에 들어갔어요"를 누르거나 남은 팀 수를 다시 넣으면 기록이 생기고, 브라우저(localStorage)에만 남습니다. 서버로 보내지 않고, 화면에서 지울 수 있습니다.
4. 셋 다 없으면 `식사 시간 ÷ 테이블 수`로 한 팀에 걸리는 시간을 어림합니다. 자리가 꽉 찬 식당은 한 테이블이 비어야 다음 팀이 들어가기 때문입니다.
   - 식사 시간 34분: 통계청 2024년 생활시간조사의 점심 시간([보도](https://www.segye.com/newsView/20250728509117))
   - 테이블 22개: 매출 5억 원 이상 음식점 평균. 전체 일반음식점은 12.1개([2021 외식업체 식재료 구매현황 보고서](https://www.krei.re.kr/attach/pdf/e1832dc4-d1ae-49a9-88e2-40917b1d2faf.pdf), 표 2-21-1). 사용자가 테이블 수를 넣으면 그 값을 씁니다.
   - 식당마다 다르므로 어림값입니다.

기다리는 시간이 짧으면 가까운 한 곳, 길면 더 먼 곳이나 두 곳을 잇는 길을 권합니다. AI 서비스 여러 곳이 말한 카페일수록 앞에 옵니다. 사람들의 평가 순위가 아닙니다.

목록에서 한 곳을 고르면 일어날 시각과 걸어가는 길이 나옵니다. 장소 한 줄 설명은 `scripts/waiting_about.py`에 있습니다. AI 답에 나온 내용을 줄인 것(`FROM_AI`)과 검색해서 확인한 것(`SEARCHED`), 널리 알려진 것(`KNOWN`)으로 나눠 두었습니다.

## 문제가 생겼을 때
- 식당 목록이 늦거나(3초) 받지 못하면 알려 주고, 다시 받기 버튼을 보여 줍니다.
- 검색한 식당이 없으면 가까운 역을 기준으로 찾게 합니다.
- 걷는 길을 받지 못하면 직선 거리로 어림했다고 알리고, 지도를 못 불러오면 네이버 지도로 안내합니다.
- 다녀올 시간이 모자라면 식당 근처에 있으라고 알립니다.

웨이팅 앱의 정보는 자동으로 가져오지 않습니다. 사용자가 직접 넣습니다.

## 실행
화면만 볼 때(Python 3.12, 공유 그림에 Pillow와 Noto Sans KR 글꼴 필요):

    pip install pillow
    python scripts/waiting_pages.py
    python -m http.server 4175 --directory waiting

자료를 새로 받을 때는 `.env.example`을 `.env`로 복사해 키를 넣고 차례로 실행합니다.

    python scripts/waiting_fetch.py
    python scripts/waiting_osm.py
    python scripts/waiting_build.py
    python scripts/waiting_pages.py

다른 주소에 올릴 때는 환경 변수 `SITE_URL`에 그 주소를 넣습니다.

GitHub Actions가 매주 월요일에 같은 일을 하고 다시 배포합니다. 저장소 비밀 값 `GENRANK_API_KEY`가 필요합니다. 자료가 모자라면 멈추고 전주 화면을 그대로 둡니다.

## 쓰는 자료
- GenRank API v2: `/runs`, `/categories/{category}/questions`, `/questions/{slug}/results`. 식당과 카페 이름, 몇 곳의 AI 서비스가 말했는지, 웨이팅을 말한 답의 수를 만듭니다. 답변 원문은 저장소에 싣지 않습니다. 출처: [GenRank.com](https://www.genrank.com)
- 가게 위치와 지도: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL. `waiting/data.json`의 위치 자료도 이 조건을 따릅니다.
- 걷는 길: [FOSSGIS OSRM](https://routing.openstreetmap.de/about.html). 식당과 장소의 좌표만 보내고, 사용자의 위치는 묻지 않습니다.
- 지도 화면: [Leaflet](https://leafletjs.com) 1.9.4

## AI 도구 사용
기획, 코드, 문구를 만드는 데 Claude Code(Claude Opus 5.6)를 썼습니다.
