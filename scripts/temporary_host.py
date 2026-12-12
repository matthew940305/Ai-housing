"""筆電臨時公開入口；只停止自己建立的子程序，不修改防火牆。"""
import argparse
from collections import deque
import importlib.util
import json
import os
import platform
import queue
import re
import signal
import struct
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path
from uuid import UUID

from .serve import ROOT, choose_server, is_housing_running

PUBLIC_URL = re.compile(r'https://[a-z0-9-]+\.trycloudflare\.com\b')


def child_options():
    # 隱藏背景子程序視窗；主 CMD 保持可見以顯示網址與接收 Ctrl+C。
    return {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}


def stop_process(process):
    if process is not None and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def ensure_cloudflared(root=ROOT):
    if os.name != 'nt':
        raise RuntimeError('這個一鍵入口適用 Windows；其他系統請參考官方 cloudflared 安裝方式。')
    machine = platform.machine().lower()
    if machine not in ('amd64', 'x86_64', 'x86', 'i386', 'i686'):
        raise RuntimeError('此搬移包目前支援 Windows Intel/AMD 筆電，尚未驗證 ARM 筆電。')
    architecture = 'amd64' if struct.calcsize('P') == 8 else '386'
    binary = root / '.tools' / f'cloudflared-windows-{architecture}.exe'
    binary.parent.mkdir(parents=True, exist_ok=True)
    if not binary.exists():
        url = f'https://github.com/cloudflare/cloudflared/releases/latest/download/{binary.name}'
        temporary = binary.with_suffix('.exe.part')
        print('首次使用：從 Cloudflare 官方 GitHub 下載連線工具…', flush=True)
        try:
            with urllib.request.urlopen(url, timeout=60) as response, temporary.open('wb') as target:
                while chunk := response.read(1024 * 1024):
                    target.write(chunk)
            with temporary.open('rb') as downloaded:
                if downloaded.read(2) != b'MZ':
                    raise RuntimeError('連線工具下載內容不是 Windows 程式，請稍後再試。')
            temporary.replace(binary)
        finally:
            temporary.unlink(missing_ok=True)
    subprocess.run([str(binary), '--version'], check=True, timeout=15, **child_options())
    return binary


def read_tunnel_lines(stream, messages):
    try:
        for line in stream:
            messages.put(line)
    finally:
        messages.put(None)


def interrupt_session(*_):
    raise KeyboardInterrupt


def domain_settings(root=ROOT):
    path = root / '.runtime' / 'domain-settings.json'
    try:
        settings = json.loads(path.read_text(encoding='utf-8'))
        settings['tunnel_id'] = str(UUID(settings['tunnel_id']))
        if not re.fullmatch(r'[a-z0-9]+(?:[a-z0-9.-]*[a-z0-9])?', settings['hostname']):
            raise ValueError('Invalid hostname')
        if not Path(settings['credentials_file']).is_file():
            raise ValueError('Missing tunnel credentials')
        return settings
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise RuntimeError('固定網域設定尚未就緒。請先依 DOMAIN_SETUP.md 完成一次設定。') from error


def tunnel_exit_error(lines, log_path):
    if any('429' in line and ('provision' in line.lower() or 'tunnelstore' in line.lower()) for line in lines):
        return RuntimeError('Cloudflare 臨時網址服務回傳 HTTP 429，建立網址遭到限制。'
                            '請稍後再試，或使用 START_DOMAIN_WINDOWS.cmd 啟動已設定的固定網域。'
                            f' 詳細日誌：{log_path}')
    return RuntimeError(f'公開連線已結束，請查看 {log_path}。')


def run_session(binary, port=8000, no_browser=False, root=ROOT, stop_event=None,
                startup_timeout=120, domain=None):
    """共用生命週期；Event 供測試與程式呼叫要求正常停止。"""
    stop_event = stop_event or threading.Event()
    runtime = root / '.runtime'
    runtime.mkdir(parents=True, exist_ok=True)
    url_file = runtime / 'public-url.txt'
    # 不保留上一輪已失效的網址。
    url_file.unlink(missing_ok=True)
    chosen_port, reused = choose_server('127.0.0.1', port)
    local_url = f'http://127.0.0.1:{chosen_port}'
    server = tunnel = reader = None
    try:
        with (runtime / 'server.log').open('a', encoding='utf-8') as server_log, \
                (runtime / 'tunnel.log').open('w', encoding='utf-8') as tunnel_log:
            if reused:
                print(f'重用已啟動的租屋助手：{local_url}/', flush=True)
            else:
                env = os.environ.copy()
                env.setdefault('HOUSING_DB_PATH', str(root / 'data' / 'housing.sqlite3'))
                env['PYTHONUTF8'] = '1'
                server = subprocess.Popen(
                    [sys.executable, '-m', 'uvicorn', 'housing.api:app', '--host',
                     '127.0.0.1', '--port', str(chosen_port)], cwd=root, env=env,
                    stdout=server_log, stderr=subprocess.STDOUT, **child_options())
                deadline = time.monotonic() + 30
                while not is_housing_running('127.0.0.1', chosen_port):
                    if stop_event.is_set():
                        return 0
                    if server.poll() is not None or time.monotonic() > deadline:
                        raise RuntimeError(f'本機網站啟動失敗，請查看 {runtime / "server.log"}')
                    stop_event.wait(0.2)
            config = runtime / ('domain-tunnel.json' if domain else 'quick-tunnel.json')
            configuration = {}
            if domain:
                configuration = {
                    'tunnel': domain['tunnel_id'], 'credentials-file': domain['credentials_file'],
                    'ingress': [{'hostname': domain['hostname'], 'service': local_url},
                                {'service': 'http_status:404'}],
                }
            # JSON 也是有效 YAML，使用明確設定避免讀取其他專案的預設 config.yml。
            config.write_text(json.dumps(configuration, ensure_ascii=False) + '\n', encoding='utf-8')
            command = [str(binary), 'tunnel', '--config', str(config), '--no-autoupdate',
                       '--protocol', 'http2']
            if domain:
                print(f'正在連接固定網域 https://{domain["hostname"]}/ …', flush=True)
                command.extend(['run', domain['tunnel_id']])
            else:
                print('正在取得臨時公開網址，通常需要幾十秒…', flush=True)
                command.extend(['--url', local_url])
            tunnel = subprocess.Popen(
                command, cwd=root,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding='utf-8', errors='replace', **child_options())
            messages = queue.Queue()
            reader = threading.Thread(target=read_tunnel_lines, args=(tunnel.stdout, messages), daemon=True)
            reader.start()
            public_url = None
            recent_lines = deque(maxlen=20)
            deadline = time.monotonic() + startup_timeout
            while not stop_event.is_set():
                try:
                    line = messages.get(timeout=0.2)
                except queue.Empty:
                    line = ''
                if line:
                    recent_lines.append(line)
                    tunnel_log.write(line)
                    tunnel_log.flush()
                    match = PUBLIC_URL.search(line)
                    ready_domain = domain and 'Registered tunnel connection' in line
                    if (match or ready_domain) and public_url is None:
                        public_url = f'https://{domain["hostname"]}' if domain else match.group(0)
                        url_file.write_text(public_url + '\n', encoding='utf-8')
                        print(f'\n把這個網址傳給同學：\n{public_url}\n', flush=True)
                        print('筆電須保持開機、連網，請勿進入睡眠。按 Ctrl+C 停止分享。', flush=True)
                        print('知道網址的人可以查看、匯入及修改房源；請只分享給專題同學。', flush=True)
                        print(f'網址也存放在：{url_file}', flush=True)
                        if not no_browser:
                            webbrowser.open(public_url)
                if tunnel.poll() is not None:
                    # 程序結束時管線可能還有最後一行，先收齊失敗原因。
                    reader.join(timeout=2)
                    while not messages.empty():
                        remaining = messages.get_nowait()
                        if remaining:
                            recent_lines.append(remaining)
                            tunnel_log.write(remaining)
                    tunnel_log.flush()
                    raise tunnel_exit_error(recent_lines, runtime / 'tunnel.log')
                if server is not None and server.poll() is not None:
                    raise RuntimeError(f'網站已結束，請查看 {runtime / "server.log"}')
                if public_url is None and time.monotonic() > deadline:
                    raise RuntimeError(f'公開連線啟動逾時，請檢查網路及 {runtime / "tunnel.log"}')
                if line is None:
                    stop_event.wait(0.2)
            return 0
    finally:
        stop_process(tunnel)
        stop_process(server)
        if reader is not None:
            reader.join(timeout=2)
        if tunnel is not None and tunnel.stdout is not None:
            tunnel.stdout.close()
        url_file.unlink(missing_ok=True)
        print('已停止這次分享。房源仍保存在 data 資料夾。', flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description='筆電一鍵臨時公開租屋助手')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--no-browser', action='store_true')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--domain', action='store_true', help='使用已設定的固定網域')
    modes.add_argument('--temporary', action='store_true', help='使用隨機臨時網址')
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error('port 必須介於 1 到 65535')
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    os.chdir(ROOT)
    try:
        if sys.version_info < (3, 10):
            raise RuntimeError('請先安裝 Python 3.10 以上。')
        if hasattr(signal, 'SIGBREAK'):
            signal.signal(signal.SIGBREAK, interrupt_session)
        if any(importlib.util.find_spec(name) is None for name in ('fastapi', 'uvicorn')):
            print('首次使用：正在安裝網站套件…', flush=True)
            subprocess.run([sys.executable, '-m', 'pip', 'install', '-r', str(ROOT / 'requirements.txt')], check=True)
        use_domain = args.domain or (not args.temporary and (ROOT / '.runtime' / 'domain-settings.json').is_file())
        settings = domain_settings() if use_domain else None
        if settings:
            print(f'固定網域模式：https://{settings["hostname"]}/', flush=True)
        else:
            print('臨時分享模式：不需 Cloudflare 帳號或網域；停止後網址失效，每次網址可能不同。', flush=True)
        return run_session(ensure_cloudflared(), args.port, args.no_browser, domain=settings)
    except KeyboardInterrupt:
        return 0
    except (OSError, RuntimeError, subprocess.SubprocessError) as error:
        print(f'無法分享：{error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
