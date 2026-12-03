#!/usr/bin/env python3
"""윈도 바로가기 만들기 (처음 한 번만 실행)

  python scripts\\setup_windows.py            → 바탕화면 "입찰 대시보드" 아이콘 + 윈도 시작 시 서버 자동 실행
  python scripts\\setup_windows.py --no-autostart   → 바탕화면 아이콘만
  python scripts\\setup_windows.py --remove   → 만든 바로가기를 모두 지움

- 바탕화면 아이콘을 더블클릭하면 검은 창 없이 대시보드(http://localhost:8765)가 열리고,
  "나라장터 실시간 연동" 버튼이 바로 동작합니다. 서버가 이미 켜져 있으면 브라우저만 엽니다.
- 자동 실행을 켜 두면 PC를 켤 때 서버가 조용히 켜져, 즐겨찾기한 http://localhost:8765 로 바로 들어가도 됩니다.
- 바로가기는 지금 이 폴더를 가리킵니다. 폴더를 옮기거나 새로 받았다면 이 명령을 다시 실행하세요.
"""
import argparse, base64, os, subprocess, sys

NAME = '입찰 대시보드'
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVER = os.path.join(HERE, 'scripts', 'serve_dashboard.py')


def pythonw():
    w = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
    return w if os.path.exists(w) else sys.executable


def ps(script):
    """PowerShell 명령 실행(한글 경로가 깨지지 않게 UTF-16으로 넘김)."""
    enc = base64.b64encode(script.encode('utf-16-le')).decode('ascii')
    r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-EncodedCommand', enc],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0:
        sys.exit('바로가기를 만들지 못했습니다: ' + (r.stderr or r.stdout).strip())
    return r.stdout.strip()


def q(s):
    return "'" + s.replace("'", "''") + "'"


def main():
    if os.name != 'nt':
        sys.exit('윈도에서만 쓰는 명령입니다.')
    ap = argparse.ArgumentParser(description='윈도 바로가기 만들기')
    ap.add_argument('--no-autostart', action='store_true', help='윈도 시작 시 자동 실행은 만들지 않음')
    ap.add_argument('--remove', action='store_true', help='만든 바로가기 지우기')
    a = ap.parse_args()
    lnk = f"(Join-Path ([Environment]::GetFolderPath('{{0}}')) {q(NAME + '.lnk')})"
    desk, start = lnk.format('Desktop'), lnk.format('Startup')
    if a.remove:
        ps(f"Remove-Item -ErrorAction SilentlyContinue {desk}, {start}")
        print('바로가기를 지웠습니다. 켜져 있는 서버는 PC를 다시 시작하면 꺼집니다.')
        return
    make = '''$s=(New-Object -ComObject WScript.Shell).CreateShortcut({path});$s.TargetPath={exe};$s.Arguments={args};
$s.WorkingDirectory={wd};$s.Description={desc};$s.Save();'''
    exe, wd = q(pythonw()), q(HERE)
    script = make.format(path=desk, exe=exe, args=q(f'"{SERVER}"'), wd=wd, desc=q('대학 입찰 대시보드 열기'))
    if not a.no_autostart:
        script += make.format(path=start, exe=exe, args=q(f'"{SERVER}" --no-browser'), wd=wd,
                              desc=q('대학 입찰 대시보드 서버(나라장터 중계) 자동 실행'))
    ps(script)
    print(f'바탕화면에 "{NAME}" 아이콘을 만들었습니다. 더블클릭하면 대시보드가 열립니다.')
    if not a.no_autostart:
        print('PC를 켤 때 서버가 자동으로 켜지게 했습니다. (끄려면: python scripts\\setup_windows.py --remove)')
    print('바로가기는 이 폴더를 가리킵니다:', HERE)


if __name__ == '__main__':
    main()
