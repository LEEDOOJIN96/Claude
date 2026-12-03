#!/usr/bin/env python3
"""대시보드 빌드: dashboard/src/ → dashboard/index.html (파일 하나로 합치기)

src/index.html이 참조하는 CSS(css/*.css)·데이터(data/*.js)·글꼴(fonts/*.woff2)을
모두 index.html 안에 넣어, 파일 하나만 열어도(미리보기·다운로드·아티팩트) 원래 화면이 나오게 합니다.

  python3 scripts/build_dashboard.py

편집은 dashboard/src/ 에서 하고, 이 스크립트를 다시 실행하세요. dashboard/index.html은 직접 고치지 않습니다.
"""
import base64, os, re, sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'dashboard')
SRC = os.path.join(ROOT, 'src')
OUT = os.path.join(ROOT, 'index.html')
NOTE = '<!-- 자동 생성 파일입니다. dashboard/src/ 를 고친 뒤 python3 scripts/build_dashboard.py 로 다시 만드세요. -->'


def read(rel):
    with open(os.path.join(SRC, rel), encoding='utf-8') as f:
        return f.read()


def font_css(css, base):
    """url(../fonts/x.woff2) → data URI (경로는 css 파일 기준)."""
    def sub(m):
        path = os.path.normpath(os.path.join(SRC, base, m.group(1)))
        with open(path, 'rb') as f:
            return 'url(data:font/woff2;base64,' + base64.b64encode(f.read()).decode('ascii') + ')'
    return re.sub(r'url\(([^)]+\.woff2)\)', sub, css)


def main():
    html = read('index.html')
    links = re.findall(r'<link rel="stylesheet" href="([^"]+)">\n?', html)
    if not links:
        sys.exit('src/index.html에서 CSS 링크를 찾지 못했습니다.')
    parts, fonts = [], []
    for href in links:
        css = read(href)
        if '@font-face' in css:
            fonts.append(f'/* {href} */\n' + font_css(css, os.path.dirname(href)))
        else:
            parts.append(f'/* ===== {href} ===== */\n{css.rstrip()}\n')
    style = '<style>\n' + '\n'.join(parts) + '</style>\n'
    # 링크 묶음 자리에 CSS를 넣고, 큰 글꼴 데이터는 파일 맨 끝으로 보내 위쪽을 읽기 쉽게 둡니다.
    block = re.search(r'(<link rel="stylesheet" href="[^"]+">\n?)+', html)
    html = html[:block.start()] + style + html[block.end():]
    for src in re.findall(r'<script src="(data/[^"]+)"></script>', html):
        html = html.replace(f'<script src="{src}"></script>', f'<script>\n/* ===== {src} ===== */\n{read(src).rstrip()}\n</script>', 1)
    left = re.findall(r'(?:href|src)="(?:css|data|fonts)/[^"]*"', html)
    if left:
        sys.exit(f'합치지 못한 참조가 남았습니다: {left}')
    html = html.replace('<head>', '<head>\n' + NOTE, 1)
    font_style = '<style>\n' + '\n'.join(fonts) + '\n</style>\n'
    i = html.rindex('</body>')
    html = html[:i] + font_style + html[i:]
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(html)
    print(f'생성: dashboard/index.html ({len(html.encode()) // 1024}KB) · CSS {len(links)}개 · 데이터 {html.count("/* ===== data/")}개 포함')


if __name__ == '__main__':
    main()
