# 작업 규칙

- 모든 응답, 진행 상황 메시지, 실행 작업(명령) 설명은 한국어로 씁니다.
- 커밋 메시지도 한국어로 씁니다.

# 프로젝트 메모

- 보기용 `dashboard/index.html`은 자동 생성 파일입니다. 편집은 `dashboard/src/`에서 하고 `python3 scripts/build_dashboard.py`로 다시 만듭니다.
- 나라장터 공고 수집: `DATA_GO_KR_KEY` 환경 변수(공공데이터포털 일반 인증키 Decoding)를 두고 `python3 scripts/collect_nara.py --from YYYY-MM-DD --to YYYY-MM-DD`를 실행합니다. 결과는 `dashboard/src/data/nara.js`입니다.
- "나라장터 실시간 연동" 버튼은 공공데이터포털 CORS 정책 때문에 파일로 직접 열면 실패합니다. `scripts/serve_dashboard.py`(윈도: `대시보드 실행.bat`)로 열면 /api/nara 중계를 거쳐 동작합니다. 윈도에서는 `scripts/setup_windows.py`로 바탕화면 아이콘·자동 실행을 만들 수 있습니다.
- 사용자 키는 `…BidPublicInfoService02/getBidPblancListInfoServc02`에서만 통하고(다른 주소는 코드 30), 14일·200건 조회는 코드 07(입력범위값 초과)로 거절돼 건수·기간을 나눠 받습니다.
- 실시간 연동은 매일 쓰는 증분 방식입니다: 지난번에 빠짐없이 받은 시각(localStorage `g2b-api-since`) 1시간 전부터 지금까지 새로 올라온 발주계획·사전규격·본공고만 이름 검색(PPSSrch)으로 과업 낱말별로 받습니다(처음 3일, 최대 14일). 발주계획·사전규격 공고의 단계 변화는 공고명 낱말이 아니라 계약과정통합공개서비스(나라장터 통합검색 상세화면과 같은 연결)로 공고번호를 이어 찾습니다(중계 서버 `svc=chain&no=공고번호`, 요청 변수 조합은 응답에 그 번호가 있는 것을 자동으로 골라 기억). 이 서비스는 공공데이터포털 활용신청이 따로 필요합니다. 정정공고 일정도 고치고, 낱말 하나가 실패(코드 07 등)해도 나머지는 반영하며 그 기간은 다음에 다시 받습니다. 마감·개찰은 일시가 지나면 화면이 스스로 바꿉니다. 결과는 브라우저 localStorage(`g2b-added`, `g2b-status`)에 저장하고, 앱(아티팩트)에서는 공유 DB `g2b/status` 문서와 `g2bAdded/<공고번호>` 문서에 저장해 조직 전체가 봅니다(`ArtifactData`로 읽을 수 있음). 단계 표시는 원래 공고번호 접두어(R26DD 발주계획, R26BD 사전규격, R26BK 본공고)로 정해지므로 이 갱신 없이는 바뀌지 않습니다.
- 해외 클라우드 세션에서는 apis.data.go.kr 연결이 자주 끊깁니다. 실제 호출 시험은 사용자 PC에서 합니다.
