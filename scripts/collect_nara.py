#!/usr/bin/env python3
"""나라장터 입찰공고(용역) 수집기 — 대시보드 dashboard/src/data/nara.js 생성

공공데이터포털 '조달청_나라장터 입찰공고정보서비스'의 용역 공고 목록을 기간별로 받아,
대시보드 "나라장터 실시간 연동" 버튼과 같은 기준으로 대학 교육·해커톤·캠프 공고만 추립니다.
결과는 MATCH/ROAD와 같은 9칸 행 형식으로 dashboard/src/data/nara.js에 저장합니다.

  행 = [공고일, 수요기관, 공고명, 추정가격, 마감일시, 출처, 공고 링크, 유형, 공고번호]

사용법
  export DATA_GO_KR_KEY='공공데이터포털 일반 인증키(Decoding)'
  python3 scripts/collect_nara.py --from 2026-01-01 --to 2026-06-30

  인증키는 환경 변수로만 읽고 파일·로그에 남기지 않습니다. Encoding 키(%가 들어간 키)를 넣어도 됩니다.
  표준 라이브러리만 씁니다(설치 불필요).
"""
import argparse, datetime as dt, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

BASE = 'https://apis.data.go.kr/1230000/ad/BidPublicInfoService'
# 대시보드(index.html "지금 불러오기")가 쓰는 주소. 응답이 없으면 아래 후보를 차례로 시도합니다.
ENDPOINTS = [BASE + '02/getBidPblancListInfoServcPPSSrch02', BASE + '/getBidPblancListInfoServcPPSSrch']
# 과업 범위 낱말로 공고명을 검색해 받습니다(전체 용역 공고는 하루 1천 건이 넘어 다 받지 않음). 대시보드 버튼과 같은 목록.
WORDS = ['교육', 'AI', '인공지능', '생성형', '에이전트', '해커톤', '캠프', '경진', '챌린지', '바이브', '데이터', '워크숍', '아카데미']

# ── 대시보드 index.html의 필터를 그대로 옮긴 것 (바꿀 때는 두 곳을 같이 바꾸세요) ──
ORG = re.compile(r'대학|산학|산단|과학기술원|교육대|전문대|캠퍼스|평생교육원|대학원|사업단|RISE|LINC|링크|혁신융합|앵커|연구소|KAIST|DGIST|GIST|UNIST|POSTECH', re.I)   # 수요기관이 대학·산단 등
UNM = re.compile(r'RISE|LINC|앵커|혁신융합|대학혁신지원|공유대학|신산업특화선도대학|산학협력|산단|대학', re.I)   # 또는 공고명에 대학 사업명
NM = re.compile(r'AI|인공지능|생성형|에이전트|해커톤|부트캠프|캠프|경진|챌린지|바이브|데이터|교육|워크숍|아카데미', re.I)     # 그리고 공고명에 교육·AI·해커톤 등
EXC = re.compile(r'콘텐츠|컨텐츠|강좌\s*개발|K-?MOOC|영상\s*제작|이러닝|e-?러닝|온라인\s*(교육|강의|과정|강좌|교과|학습)|원격\s*(교육|연수|강의)|비대면\s*(교육|강의|과정)|사이버\s*(교육|강좌)|MOOC|실시간\s*온라인|피지컬\s*AI|Physical\s*AI|Robot|로봇|로보틱스|자율주행|DeepRacer|딕레이서|드론|임베디드|아두이노|라즈베리|하드웨어|IoT|모빌리티|미래자동차|키트|LMS|인증|보안체계|구축|시스템|플랫폼|장비|구매|임대', re.I)   # 제외: 콘텐츠개발·이러닝·장비·구축 등


def kind(name):
    return '해커톤·경진' if re.search(r'해커톤|경진|챌린지', name) else '캠프' if '캠프' in name else '오프라인 교육'


def get_key():
    key = os.environ.get('DATA_GO_KR_KEY', '').strip()
    if not key:
        sys.exit('DATA_GO_KR_KEY 환경 변수가 없습니다. 공공데이터포털 인증키를 넣어 주세요.')
    return urllib.parse.unquote(key) if '%' in key else key


def call(endpoint, key, bgn, end, page, rows, word=''):
    q = urllib.parse.urlencode({'serviceKey': key, 'pageNo': page, 'numOfRows': rows, 'inqryDiv': 1,
                                'inqryBgnDt': bgn.strftime('%Y%m%d0000'), 'inqryEndDt': end.strftime('%Y%m%d2359'),
                                'bidNtceNm': word, 'type': 'json'})
    last = None
    for attempt in range(4):
        try:
            with urllib.request.urlopen(endpoint + '?' + q, timeout=60) as r:
                body = r.read().decode('utf-8')
            break
        except urllib.error.HTTPError as e:
            body = e.read().decode('utf-8', 'replace')
            if e.code < 500:
                break
            last = e
        except (urllib.error.URLError, TimeoutError) as e:
            last = e
        time.sleep(2 ** attempt)
    else:
        raise RuntimeError(f'요청 실패: {last}')
    try:
        j = json.loads(body)
    except json.JSONDecodeError:
        raise RuntimeError('JSON이 아닌 응답: ' + re.sub(r'\s+', ' ', body)[:300])
    if 'OpenAPI_ServiceResponse' in j:
        h = j['OpenAPI_ServiceResponse'].get('cmmMsgHeader', {})
        raise RuntimeError(f"API 오류 {h.get('returnReasonCode')}: {h.get('errMsg')} {h.get('returnAuthMsg', '')}")
    resp = j.get('response', {})
    head = resp.get('header', {})
    if head.get('resultCode') not in ('00', None):
        raise RuntimeError(f"API 오류 {head.get('resultCode')}: {head.get('resultMsg')}")
    b = resp.get('body', {}) or {}
    items = b.get('items') or []
    if isinstance(items, dict):
        items = items.get('item', [])
    if isinstance(items, dict):
        items = [items]
    return items, int(b.get('totalCount') or 0)


def windows(start, end, days):
    d = start
    while d <= end:
        e = min(end, d + dt.timedelta(days=days - 1))
        yield d, e
        d = e + dt.timedelta(days=1)


def to_row(x):
    no = x.get('bidNtceNo')
    nm = str(x.get('bidNtceNm') or '')
    org = str(x.get('dminsttNm') or x.get('ntceInsttNm') or '')
    amt = 0
    for f in ('presmptPrce', 'asignBdgtAmt'):
        try:
            amt = int(float(x.get(f) or 0))
        except ValueError:
            amt = 0
        if amt:
            break
    url = x.get('bidNtceDtlUrl') or f"https://www.g2b.go.kr/link/PNPE027_01/single/?bidPbancNo={no}&bidPbancOrd={x.get('bidNtceOrd') or '000'}"
    return [str(x.get('bidNtceDt') or '')[:10], org, nm, amt or None, str(x.get('bidClseDt') or '')[:16],
            '나라장터', url, kind(nm), no]


def keep(x):
    nm = str(x.get('bidNtceNm') or '')
    org = str(x.get('dminsttNm') or x.get('ntceInsttNm') or '')
    if not x.get('bidNtceNo') or EXC.search(nm):
        return False
    return bool((ORG.search(org) or UNM.search(nm)) and NM.search(nm))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--from', dest='start', required=True, help='공고 게시 시작일 YYYY-MM-DD')
    ap.add_argument('--to', dest='end', required=True, help='공고 게시 종료일 YYYY-MM-DD')
    ap.add_argument('--out', default=os.path.join(os.path.dirname(__file__), '..', 'dashboard', 'src', 'data', 'nara.js'))
    ap.add_argument('--days', type=int, default=7, help='한 번에 조회할 기간(일). 기본 7일')
    ap.add_argument('--rows', type=int, default=100, help='페이지당 건수')
    a = ap.parse_args()
    start, end = dt.date.fromisoformat(a.start), dt.date.fromisoformat(a.end)
    key = get_key()

    endpoint = None
    for ep in ENDPOINTS:
        try:
            call(ep, key, start, start, 1, 1, '교육')
            endpoint = ep
            break
        except RuntimeError as e:
            print(f'  주소 확인 실패 {ep.rsplit("/", 2)[-2]}: {e}', file=sys.stderr)
    if not endpoint:
        sys.exit('사용 가능한 API 주소가 없습니다. 인증키의 활용신청(입찰공고정보서비스) 상태를 확인하세요.')
    print('API:', endpoint)

    seen, raw, kept = set(), 0, {}
    for b, e in windows(start, end, a.days):
        for word in WORDS:
            page, got, total = 1, 0, None
            while True:
                items, total = call(endpoint, key, b, e, page, a.rows, word)
                raw += len(items); got += len(items)
                for x in items:
                    no = x.get('bidNtceNo')
                    ver = (no, x.get('bidNtceOrd'))
                    if ver in seen:
                        continue
                    seen.add(ver)
                    if keep(x):
                        r = to_row(x)
                        prev = kept.get(no)
                        if prev is None or str(x.get('bidNtceOrd') or '') >= prev[1]:  # 같은 공고는 최신 차수만
                            kept[no] = (r, str(x.get('bidNtceOrd') or ''))
                if not items or got >= total:
                    break
                page += 1
        print(f'  {b} ~ {e}: 누적 선별 {len(kept)}건')

    rows = sorted((r for r, _ in kept.values()), key=lambda r: (r[0], r[8]), reverse=True)
    meta = {'at': dt.date.today().isoformat(), 'range': [a.start, a.end], 'endpoint': endpoint,
            'n_raw': raw, 'n_keep': len(rows)}
    out = ['// 나라장터 입찰공고(용역) 수집 결과: scripts/collect_nara.py가 만든 파일입니다. 직접 고치지 마세요.',
           '// 행 = [공고일, 수요기관, 공고명, 추정가격, 마감일시, 출처, 공고 링크, 유형, 공고번호]',
           'const NARA = {']
    out += [f'  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)},' for k, v in meta.items()]
    out.append('  "rows": [')
    out += ['    ' + json.dumps(r, ensure_ascii=False) + (',' if i < len(rows) - 1 else '') for i, r in enumerate(rows)]
    out += ['  ]', '};', '']
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(out))
    print(f'저장: {os.path.normpath(a.out)} · 원본 {raw}건 중 {len(rows)}건 선별')


if __name__ == '__main__':
    main()
