import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from scripts.serve import choose_server, is_housing_running, main


@pytest.fixture
def local_server():
    servers = []

    def start(housing):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == '/health':
                    body = json.dumps({'status': 'ok'}).encode()
                else:
                    body = ('<title>興租顧 AI · 中興租屋資訊助手</title><script src="/assets/app.mjs"></script>' if housing else '<title>Other application</title>').encode('utf-8')
                self.send_response(200)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        servers.append((server, thread))
        return server.server_port

    yield start
    for server, thread in servers:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_reuses_existing_housing_service(local_server, capsys):
    port = local_server(True)
    assert is_housing_running('127.0.0.1', port)
    assert choose_server('127.0.0.1', port) == (port, True)
    assert main(['--port', str(port), '--no-browser']) == 0
    assert '已在執行' in capsys.readouterr().out
    assert is_housing_running('127.0.0.1', port)


def test_other_service_is_not_stopped_or_reused(local_server):
    port = local_server(False)
    assert not is_housing_running('127.0.0.1', port)
    if port == 65535:
        pytest.skip('No higher port exists')
    chosen, running = choose_server('127.0.0.1', port)
    assert chosen > port and not running
    # 對方仍能回應，啟動器沒有停止占用連接埠的其他服務。
    import urllib.request
    with urllib.request.urlopen(f'http://127.0.0.1:{port}/health', timeout=2) as response:
        assert json.load(response) == {'status': 'ok'}
