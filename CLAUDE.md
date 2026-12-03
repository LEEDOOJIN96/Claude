# 작업 규칙

- 모든 응답, 진행 상황 메시지, 실행 작업(명령) 설명은 한국어로 씁니다.
- 커밋 메시지도 한국어로 씁니다.

# 프로젝트 메모

- 보기용 `dashboard/index.html`은 자동 생성 파일입니다. 편집은 `dashboard/src/`에서 하고 `python3 scripts/build_dashboard.py`로 다시 만듭니다.
- 나라장터 공고 수집: `DATA_GO_KR_KEY` 환경 변수(공공데이터포털 일반 인증키 Decoding)를 두고 `python3 scripts/collect_nara.py --from YYYY-MM-DD --to YYYY-MM-DD`를 실행합니다. 결과는 `dashboard/src/data/nara.js`입니다.
- 대시보드의 "나라장터 실시간 연동" 버튼은 브라우저에서 API를 직접 부르므로 공공데이터포털의 CORS 정책 때문에 실패합니다. 데이터 반영은 수집 스크립트 → 빌드 경로로 합니다.
