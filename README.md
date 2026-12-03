# 대학 입찰 대시보드

상반기 입찰 분석 대시보드입니다. claude.ai 아티팩트 "상반기 입찰 분석"(https://claude.ai/artifact/KsmPU2AXdXDHqToGkfhzyL)에서 가져왔습니다.
`dashboard/index.html` **파일 하나만** 브라우저로 열면 됩니다(서버·다른 파일 불필요). 미리보기나 다운로드로 이 파일만 열어도 원래 화면이 나옵니다.

- **보기:** `dashboard/index.html` (자동 생성 파일, CSS·데이터·글꼴이 모두 들어 있음. 직접 고치지 않음)
- **고치기:** `dashboard/src/` 안의 파일을 고친 뒤 아래 명령으로 `index.html`을 다시 만듭니다.

```bash
python3 scripts/build_dashboard.py
```

탭: 연간 로드맵 · 공고 매칭 · 참여 공고 · 연속사업 타깃 · 수행실적 · 운영 지침

## 폴더 구조

```
dashboard/
├─ index.html            ← 자동 생성(보기용 한 파일). src/를 고친 뒤 빌드
└─ src/                  ← 편집용 원본
   ├─ index.html         화면 구조와 동작(JS)
   ├─ fonts/PretendardVariable.woff2
   ├─ css/               아래 순서대로 적용됩니다 (순서가 바뀌면 화면이 달라질 수 있음)
   │  ├─ fonts.css       @font-face
   │  ├─ tokens.css      색·그림자·모서리 토큰 (라이트/다크)
   │  ├─ base.css        기본 요소·표·입력 요소
   │  ├─ layout.css      헤더·탭 줄·본문·탭 전환·기업정보
   │  ├─ components.css  카드·KPI·배지·표·필터·페이지 넘김·팝업 등 공통 부품
   │  ├─ summary.css     공통 수행실적 패널(#psum)·공고 선택 창
   │  ├─ tabs/           탭 전용 스타일 (plan·nara·bids·targets·perf·todo)
   │  └─ edit.css        문구 편집 모드
   └─ data/              화면이 쓰는 데이터
      ├─ match.js        MATCH: 공고 매칭 (나라봇·나라장터 대학 공고)
      ├─ road.js         ROAD: 연간 로드맵용 전년 공고
      └─ perf.js         PERF: 수행실적 (노션 사업 관리 DB)
```

- 데이터 파일은 `const 이름 = {...};` 형식이고 한 줄에 한 건입니다. 수집 스크립트가 이 파일을 덮어쓴 뒤 빌드하면 화면에 반영됩니다.
- 각 CSS 파일 안에서 미디어쿼리(모바일 640px 등)는 한곳에 모여 있습니다.
- "나라장터 실시간 연동" 버튼은 공공데이터포털 입찰공고정보서비스(용역)를 브라우저에서 직접 호출합니다. 인증키는 각자 브라우저(localStorage)에만 저장됩니다.

## 나라장터 실시간 연동 (내 PC)

공공데이터포털은 웹페이지에서 직접 오는 호출을 막습니다(CORS). 그래서 "나라장터 실시간 연동" 버튼은
**내 PC에서 도는 중계 서버로 대시보드를 열었을 때** 동작합니다.

1. PC에 파이썬 3을 설치합니다(https://www.python.org/downloads/, 설치 때 "Add python.exe to PATH" 체크).
2. 저장소 폴더의 **`대시보드 실행.bat`** 을 더블클릭합니다. 브라우저에서 `http://localhost:8765`가 열립니다.
   (맥·리눅스: `python3 scripts/serve_dashboard.py`)
3. 처음 한 번 "인증키 다시 입력"을 눌러 공공데이터포털 **일반 인증키(Decoding)** 를 넣습니다.
   키는 이 PC의 브라우저에만 저장되고, 중계 서버를 거쳐 공공데이터포털로만 전달됩니다.
   (또는 환경 변수 `DATA_GO_KR_KEY`에 넣고 실행하면 입력 없이 바로 씁니다.)
4. "나라장터 실시간 연동"을 누르면 최근 14일 용역 공고 중 대학 교육·해커톤·캠프 공고가 공고 매칭 탭에 합쳐집니다.

오류 안내: 코드 30은 키 미등록(활용신청 승인 전이거나 Encoding 키 사용), 22는 하루 호출 한도 초과입니다.
`index.html` 파일을 그냥 열면 브라우저 차단 때문에 버튼이 실패하고, 그 안내가 화면에 나옵니다.

## 나라장터 공고 수집

`scripts/collect_nara.py`가 공공데이터포털 '조달청_나라장터 입찰공고정보서비스'(용역)에서 기간별 공고를 받아
대시보드 "나라장터 실시간 연동"과 같은 기준(대학·산단 기관, 교육·AI·해커톤·캠프 사업명, 콘텐츠·이러닝·장비 등 제외)으로
추린 뒤 `dashboard/src/data/nara.js`(`const NARA`)로 저장합니다. 표준 라이브러리만 씁니다.

```bash
export DATA_GO_KR_KEY='일반 인증키(Decoding)'
python3 scripts/collect_nara.py --from 2026-01-01 --to 2026-06-30
```

## 정리 이력

- 글꼴: index.html 안의 base64 글꼴(약 15만 자)을 `fonts/`로 분리
- CSS: 두 개의 `<style>` 블록(약 7.3만 자)을 13개 파일로 분리하고 정리
  - 같은 선택자가 여러 번 덧붙은 부분 병합, 흩어진 미디어쿼리 묶음, 항상 덮어써지던 선언 83개 삭제
  - HTML·JS 어디에도 없는 클래스/ID를 쓰는 죽은 선택자 99개 삭제 (예: `#cand`, `#psum .pb-*`, `#t-plan .fn-*`)
  - 항상 정의된 토큰의 쓰이지 않는 대체값 제거 (예: `var(--warn,#d69e2e)` → `var(--warn)`)
- 데이터: index.html 안의 MATCH·ROAD·PERF를 `data/`로 분리
- 편집용 원본은 `dashboard/src/`, 보기용 `dashboard/index.html`은 빌드로 한 파일에 합침 (파일 하나만 열어도 원래 화면)
- 검증: 6개 탭 × 라이트/다크 × PC/모바일 24개 화면에서 모든 요소의 계산된 스타일과 스크린샷 픽셀이 원본과 동일

## 남은 정리 거리

- JS가 만드는 인라인 `style`(약 77곳)과 이를 이기기 위한 `!important`(65개): 렌더링 코드 수정이 필요해 따로 진행
- 문구 편집 모드·운영 지침 탭의 고유 색(하드코딩)은 의도된 개별 색이라 토큰화하지 않음
