"""跨平台啟動入口：重用已啟動的助手，避開其他程式占用的連接埠。"""
import argparse
import http.client
import importlib.util
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def is_housing_running(host, port):
    """健康檢查加上本專案的首頁標記，避免把其他 API 當成本程式。"""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    base = f'http://{host}:{port}'
    try:
        with opener.open(base + '/health', timeout=0.7) as response:
            health = json.loads(response.read(4096))
        if not isinstance(health, dict) or health.get('status') != 'ok':
            return False
        with opener.open(base + '/', timeout=0.7) as response:
            page = response.read(32768).decode('utf-8', errors='replace')
        return '<title>興租顧 AI' in page and '/assets/app.mjs' in page
    except (OSError, ValueError, http.client.HTTPException, urllib.error.URLError):
        return False


def choose_server(host, preferred_port):
    """同程式就重用，其他程式占用時選下一個可用埠，不停止任何程式。"""
    for port in range(preferred_port, min(preferred_port + 10, 65536)):
        if is_housing_running(host, port):
            return port, True
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
                if os.name == 'nt':
                    probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                probe.bind((host, port))
            return port, False
        except OSError:
            continue
    raise RuntimeError('附近的連接埠都被占用，請用 --port 指定另一個連接埠，例如 8010。')


def open_browser_when_ready(host, port):
    for _ in range(60):
        if is_housing_running(host, port):
            webbrowser.open(f'http://{host}:{port}/')
            return
        time.sleep(0.25)


def main(argv=None):
    parser = argparse.ArgumentParser(description='啟動租屋助手；已啟動則開啟現有畫面。')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--no-browser', action='store_true', help='只顯示網址，不自動開啟瀏覽器')
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error('port 必須介於 1 到 65535')
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    os.chdir(ROOT)
    host = '127.0.0.1'
    try:
        port, running = choose_server(host, args.port)
        url = f'http://{host}:{port}/'
        if running:
            print(f'租屋助手已在執行，不需要重複啟動。\n請開啟：{url}', flush=True)
            if not args.no_browser:
                webbrowser.open(url)
            return 0
        if port != args.port:
            print(f'{args.port} 已被其他程式使用，改用 {port}，不會關閉其他程式。', flush=True)
        if any(importlib.util.find_spec(name) is None for name in ('fastapi', 'uvicorn')):
            print('正在安裝必要套件…', flush=True)
            subprocess.run([sys.executable, '-m', 'pip', 'install', '-r', str(ROOT / 'requirements.txt')], check=True)
        print(f'請用瀏覽器開啟：{url}\n保持此視窗開啟，按 Ctrl+C 可停止。', flush=True)
        if not args.no_browser:
            threading.Thread(target=open_browser_when_ready, args=(host, port), daemon=True).start()
        import uvicorn
        uvicorn.run('housing.api:app', host=host, port=port)
        return 0
    except KeyboardInterrupt:
        return 0
    except (RuntimeError, OSError, subprocess.CalledProcessError) as error:
        print(f'無法啟動：{error}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
