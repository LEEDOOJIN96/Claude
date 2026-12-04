#!/usr/bin/env python3
"""대시보드 실행 + 나라장터 API 중계 서버 (내 PC에서 실행)

  python scripts/serve_dashboard.py          → 브라우저에서 http://localhost:8765 가 열립니다

- 대시보드(dashboard/index.html)를 보여 주고, "나라장터 실시간 연동" 버튼의 요청을
  /api/nara 로 받아 공공데이터포털(apis.data.go.kr)에 대신 전달합니다.
  공공데이터포털은 웹페이지에서 직접 오는 호출을 막기 때문에(CORS) 이 중계가 필요합니다.
- 인증키는 두 가지 중 편한 방법으로 넣습니다.
    1) 대시보드의 "인증키 다시 입력"에 입력 → 이 PC의 브라우저에만 저장, 이 서버를 거쳐 공공데이터포털로만 전달
    2) 환경 변수 DATA_GO_KR_KEY 에 넣고 실행 → 화면에서 따로 입력할 필요 없음
- 이 PC(127.0.0.1)에서만 접속할 수 있고, 로그에 인증키를 남기지 않습니다. 표준 라이브러리만 씁니다.
"""
import argparse, http.server, json, os, re, socket, sys, tempfile, threading, time, urllib.error, urllib.parse, urllib.request, webbrowser

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'dashboard'))
API = 'https://apis.data.go.kr/1230000/'
# 서비스별 후보 주소. 인증키가 통하는 주소를 골라 기억하고 계속 씁니다(활용신청한 버전이 사람마다 다를 수 있음).
#   bid  = 입찰공고정보서비스(용역)   spec = 사전규격정보서비스(용역)   plan = 발주계획현황서비스(용역)
ENDPOINTS = {
    'bid': ([os.environ['NARA_ENDPOINT']] if os.environ.get('NARA_ENDPOINT') else []) + [
        API + 'ad/BidPublicInfoService02/getBidPblancListInfoServc02', API + 'ad/BidPublicInfoService/getBidPblancListInfoServc'],
    'spec': [API + 'ao/HrcspSsstndrdInfoService/getPublicPrcureThngInfoServc',
             API + 'ao/HrcspSsstndrdInfoService02/getPublicPrcureThngInfoServc02'],
    'plan': [API + 'ao/OrderPlanSttusService/getOrderPlanSttusListServc',
             API + 'ao/OrderPlanSttusService02/getOrderPlanSttusListServc02'],
}
# 계약과정통합공개서비스: 나라장터 통합검색 상세화면처럼 발주계획-사전규격-입찰공고-개찰(낙찰)-계약을 공고번호로 이어 줌.
# 요청 변수 이름이 버전마다 달라 후보 조합을 차례로 시도하고, 응답에 그 번호가 실제로 들어 있는 조합을 기억해 계속 씀.
CHAIN_EPS = [API + 'ao/CntrctProcssIntgOpenService/getCntrctProcssIntgOpenServc',
             API + 'ao/CntrctProcssIntgOpenService02/getCntrctProcssIntgOpenServc02',
             API + 'ad/CntrctProcssIntgOpenService/getCntrctProcssIntgOpenServc',
             API + 'ad/CntrctProcssIntgOpenService02/getCntrctProcssIntgOpenServc02']
CHAIN_NAMES = {'DD': ['orderPlanNo', 'orderPlanUntyNo'], 'BP': ['orderPlanNo', 'orderPlanUntyNo'],
               'BD': ['bfSpecRgstNo'], 'BK': ['bidNtceNo']}
CHAIN_OK = {}  # 번호 종류 → (주소, 변수 이름, inqryDiv)
CHAIN_FAIL = set()  # 모든 조합이 안 된 번호 종류(호출 낭비를 막으려고 서버를 다시 켤 때까지 건너뜀)
CHOSEN = {k: v[0] for k, v in ENDPOINTS.items()}
ENDPOINT = CHOSEN['bid']
ALLOWED = {'pageNo', 'numOfRows', 'inqryDiv', 'inqryBgnDt', 'inqryEndDt', 'type',
           'bidNtceNo', 'bidNtceNm', 'ntceInsttNm', 'dminsttNm',                 # 입찰공고
           'bfSpecRgstNo', 'prdctClsfcNoNm', 'rlDminsttNm', 'orderInsttNm',      # 사전규격
           'orderBgnYm', 'orderEndYm', 'bizNm', 'orderPlanUntyNo'}              # 발주계획
WORD_KEYS = ('bidNtceNm', 'prdctClsfcNoNm', 'bizNm', 'bidNtceNo', 'bfSpecRgstNo', 'orderPlanUntyNo')


def srch(ep):
    """목록 조회 주소 → '나라장터 검색조건'(PPSSrch) 조회 주소(이름·기관으로 걸러서 받음)."""
    return re.sub(r'(Servc)(\d*)$', r'\1PPSSrch\2', ep)


def env_key():
    k = os.environ.get('DATA_GO_KR_KEY', '').strip()
    return urllib.parse.unquote(k) if '%' in k else k


# 바탕화면 아이콘(pythonw, 창 없음)으로 실행하면 출력 창이 없으므로 기록을 임시 폴더의 파일로 보냅니다.
if sys.stderr is None or sys.stdout is None:
    _f = open(os.path.join(tempfile.gettempdir(), 'dashboard_server.log'), 'a', encoding='utf-8')
    sys.stderr = sys.stderr or _f
    sys.stdout = sys.stdout or _f


def already_running(port):
    """이 PC에서 대시보드 서버가 이미 켜져 있는지(/api/nara/status 응답으로 확인)."""
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/nara/status', timeout=2) as r:
            return 'hasKey' in json.loads(r.read().decode('utf-8'))
    except Exception:
        return False


def log(msg):
    sys.stderr.write(f'[{time.strftime("%H:%M:%S")}] {msg}\n')


def summary(j):
    """응답 요약(인증키는 응답에 들어 있지 않음): 결과코드·메시지·전체 건수."""
    def find(o, k):
        if isinstance(o, dict):
            if k in o:
                return o[k]
            for v in o.values():
                r = find(v, k)
                if r is not None:
                    return r
        return None
    code = find(j, 'resultCode') or find(j, 'returnReasonCode')
    msg = find(j, 'resultMsg') or find(j, 'errMsg') or ''
    total = find(j, 'totalCount')
    if code is None and total is None:
        return '알 수 없는 형식: ' + json.dumps(j, ensure_ascii=False)[:200]
    return f'결과코드 {code} {msg} · 전체 {total}건'


def has_rows(body):
    try:
        b = json.loads(body.decode('utf-8'))['response']['body']
        return int(b.get('totalCount') or 0) > 0
    except Exception:
        return False


def key_error(body):
    """인증키 문제(20·30·31·32) 응답인지."""
    t = body.decode('utf-8', 'replace')
    return bool(re.search(r'"(?:resultCode|returnReasonCode)"\s*:\s*"(?:20|30|31|32)"|<returnReasonCode>(?:20|30|31|32)<', t))


def fetch(ep, key, params):
    """(HTTP 코드, 본문, 요약) — 연결 실패는 3번까지 다시 시도."""
    url = ep + '?' + urllib.parse.urlencode({'serviceKey': key, **params})
    last = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                code, body = r.status, r.read()
            break
        except urllib.error.HTTPError as e:
            code, body = e.code, e.read()
            break
        except (urllib.error.URLError, TimeoutError, ConnectionError, socket.timeout) as e:
            last = e
            time.sleep(1 + attempt)
    else:
        err = f'공공데이터포털 연결 실패: {getattr(last, "reason", last)}'
        return 502, json.dumps({'error': err}, ensure_ascii=False).encode('utf-8'), err
    try:
        info = f'HTTP {code} · ' + summary(json.loads(body.decode('utf-8')))
    except (ValueError, UnicodeDecodeError):
        info = f'HTTP {code} · JSON 아님: ' + re.sub(r'\s+', ' ', body.decode('utf-8', 'replace'))[:200]
    return code, body, info


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def log_message(self, fmt, *args):  # 인증키가 로그에 남지 않게 가림
        msg = re.sub(r'serviceKey=[^&\s"]*', 'serviceKey=***', fmt % args)
        log(msg)

    def cross(self):
        """claude.ai 앱 화면처럼 다른 주소에서 온 요청인지(이 PC 화면이 아닌지)."""
        o = self.headers.get('Origin')
        return bool(o) and not re.match(r'^https?://(localhost|127\.0\.0\.1)(:\d+)?$', o)

    def cors(self):
        # 앱(claude.ai) 화면이 이 PC의 중계 서버를 부를 수 있게 허용. 다른 주소에서 온 요청에는
        # 환경 변수 인증키를 쓰지 않으므로(화면이 보낸 키만 전달) 다른 사이트가 키를 빌려 쓸 수 없습니다.
        if self.headers.get('Origin'):
            self.send_header('Access-Control-Allow-Origin', self.headers['Origin'])
            self.send_header('Vary', 'Origin')

    def do_OPTIONS(self):
        self.send_response(204)
        self.cors()
        self.send_header('Access-Control-Allow-Methods', 'GET')
        self.send_header('Access-Control-Allow-Headers', '*')
        self.send_header('Access-Control-Allow-Private-Network', 'true')
        self.send_header('Access-Control-Max-Age', '600')
        self.end_headers()

    def send_json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.cors()
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        if u.path == '/api/nara/status':
            return self.send_json(200, {'hasKey': bool(env_key()) and not self.cross(), 'endpoint': CHOSEN})
        if u.path == '/api/nara':
            return self.relay(urllib.parse.parse_qs(u.query))
        return super().do_GET()

    def relay(self, q):
        key = (q.get('serviceKey') or [''])[0].strip() or ('' if self.cross() else env_key())
        if '%' in key:
            key = urllib.parse.unquote(key)
        if not key:
            return self.send_json(400, {'error': '인증키가 없습니다. 화면에서 입력하거나 DATA_GO_KR_KEY를 설정하세요.'})
        params = {k: v[0] for k, v in q.items() if k in ALLOWED}
        params.setdefault('type', 'json')
        svc = (q.get('svc') or ['bid'])[0]
        if svc == 'chain':
            return self.chain(key, (q.get('no') or [''])[0].strip())
        if svc not in ENDPOINTS:
            return self.send_json(400, {'error': f'알 수 없는 서비스: {svc}'})
        order = [CHOSEN[svc]] + [e for e in ENDPOINTS[svc] if e != CHOSEN[svc]]
        use_srch = (q.get('op') or [''])[0] == 'srch'  # 대시보드 버튼은 이름 검색으로 범위를 좁혀 받음
        best = None  # (점수, 주소, 코드, 본문): 결과 있음 3 > 인증키는 통과 2 > 그 밖 1
        for ep in order:
            url_ep = srch(ep) if use_srch else ep
            code, body, info = fetch(url_ep, key, params)
            word = ''.join(f' [{params[k]}]' for k in WORD_KEYS if params.get(k))
            log(f'  ↳ {url_ep.rsplit("/", 1)[-1]}{word}: {info}')
            score = 3 if code == 200 and has_rows(body) else 1 if key_error(body) or code >= 400 else 2
            if best is None or score > best[0]:
                best = (score, ep, code, body)
            if score >= 2:  # 인증키가 통한 주소면 0건이어도 그대로 씀
                break
        if best[0] >= 2:
            CHOSEN[svc] = best[1]
        result = best[2:]
        self.pass_through(*result)

    def chain(self, key, no):
        """공고번호 하나로 계약과정 전체(발주계획·사전규격·입찰공고·개찰)를 받음. 응답에 그 번호가 있어야 성공으로 봄."""
        m = re.match(r'^R\d\d([A-Z]{2})\d{6,12}$', no)
        if not m or m.group(1) not in CHAIN_NAMES:
            return self.send_json(400, {'error': f'공고번호 형식이 아닙니다: {no}'})
        kind = m.group(1)
        if kind in CHAIN_FAIL and kind not in CHAIN_OK:
            return self.send_json(200, {'error': '계약과정통합공개서비스에서 이 번호 종류로 조회하는 방법을 찾지 못함(중계 서버 기록 확인)'})
        tries = ([CHAIN_OK[kind]] if kind in CHAIN_OK else []) + [
            (ep, nm, dv) for ep in CHAIN_EPS for nm in CHAIN_NAMES[kind] for dv in ('', '1', '2', '3', '4')]
        auth_only = True
        last = None
        for ep, nm, dv in tries:
            params = {'pageNo': '1', 'numOfRows': '100', 'type': 'json', nm: no}
            if dv:
                params['inqryDiv'] = dv
            code, body, info = fetch(ep, key, params)
            log(f'  ↳ 계약과정 {ep.rsplit("/", 1)[-1]} {nm}={no} inqryDiv={dv or "-"}: {info}')
            if code == 502:
                return self.send_json(502, json.loads(body.decode('utf-8')))
            if not key_error(body):
                auth_only = False
            if code == 200 and no in body.decode('utf-8', 'replace'):
                CHAIN_OK[kind] = (ep, nm, dv)
                return self.pass_through(code, body)
            last = (code, body)
            if kind in CHAIN_OK and (ep, nm, dv) == CHAIN_OK[kind] and not key_error(body):
                # 늘 되던 조합이 결과 없음 → 아직 이어진 단계가 없는 것으로 봄
                return self.send_json(200, {'response': {'header': {'resultCode': '00'}, 'body': {'items': [], 'totalCount': 0}}})
        CHAIN_FAIL.add(kind)
        if auth_only:
            return self.send_json(200, {'error': '계약과정통합공개서비스 인증키 미등록(공공데이터포털 활용신청 필요) (코드 30)'})
        return self.send_json(200, {'response': {'header': {'resultCode': '00'}, 'body': {'items': [], 'totalCount': 0}},
                                    'note': '어느 조합에서도 이 번호가 나오지 않음'})

    def pass_through(self, code, body):
        try:
            json.loads(body.decode('utf-8'))
        except (ValueError, UnicodeDecodeError):
            text = re.sub(r'\s+', ' ', body.decode('utf-8', 'replace'))[:200]
            m = re.search(r'<returnAuthMsg>([^<]*)</returnAuthMsg>.*?<returnReasonCode>([^<]*)<', text)
            msg = f'{m.group(1)} (코드 {m.group(2)})' if m else f'JSON이 아닌 응답(HTTP {code}): {text}'
            return self.send_json(502, {'error': msg})
        self.send_response(code)
        self.cors()
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)


def free_port(start):
    for p in range(start, start + 20):
        with socket.socket() as s:
            try:
                s.bind(('127.0.0.1', p))
                return p
            except OSError:
                continue
    sys.exit('사용할 수 있는 포트가 없습니다.')


def main():
    ap = argparse.ArgumentParser(description='대시보드 실행 + 나라장터 API 중계')
    ap.add_argument('--port', type=int, default=8765)
    ap.add_argument('--no-browser', action='store_true', help='브라우저를 자동으로 열지 않음')
    a = ap.parse_args()
    if not os.path.exists(os.path.join(ROOT, 'index.html')):
        sys.exit('dashboard/index.html이 없습니다. 먼저 python scripts/build_dashboard.py 를 실행하세요.')
    if already_running(a.port):  # 이미 켜져 있으면 새로 띄우지 않고 브라우저만 엽니다
        print(f'이미 실행 중입니다: http://localhost:{a.port}/')
        if not a.no_browser:
            webbrowser.open(f'http://localhost:{a.port}/')
        return
    port = free_port(a.port)
    srv = http.server.ThreadingHTTPServer(('127.0.0.1', port), Handler)
    url = f'http://localhost:{port}/'
    print(f'대시보드: {url}   (끝내려면 이 창에서 Ctrl+C)')
    print('조회 주소: 입찰공고·사전규격·발주계획(용역) — 인증키가 통하는 주소를 자동으로 고릅니다')
    print('인증키: ' + ('환경 변수 DATA_GO_KR_KEY 사용' if env_key() else '화면의 "인증키 다시 입력"에 넣어 주세요'))
    if not a.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print('\n종료합니다.')


if __name__ == '__main__':
    main()
