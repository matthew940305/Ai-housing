import json
import queue
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile

import pytest

from housing.service import HousingService
from scripts import temporary_host as hosting
from scripts.pack_laptop import build_package
from scripts.serve import ROOT, is_housing_running


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def wait_until(predicate, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.05)
    raise AssertionError('Timed out')


@pytest.fixture
def portable_root(tmp_path, monkeypatch):
    root = tmp_path / '筆電 測試'
    root.mkdir()
    for directory in ('housing', 'frontend'):
        shutil.copytree(ROOT / directory, root / directory)
    monkeypatch.delenv('HOUSING_DB_PATH', raising=False)
    return root


def start_session(monkeypatch, root, port, tunnel_source, domain=None):
    fake = root / 'fake_tunnel.py'
    fake.write_text(tunnel_source, encoding='utf-8')
    original_popen = subprocess.Popen
    children = []

    def popen(args, **kwargs):
        if str(args[0]) == 'fake-tunnel':
            args = [sys.executable, str(fake), *args[1:]]
        process = original_popen(args, **kwargs)
        children.append(process)
        return process

    monkeypatch.setattr(hosting.subprocess, 'Popen', popen)
    stop = threading.Event()
    result = queue.Queue()

    def run():
        try:
            result.put(hosting.run_session('fake-tunnel', port, True, root, stop, domain=domain))
        except Exception as exc:
            result.put(exc)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return stop, thread, result, children


def test_real_local_server_lifecycle_and_url_file(portable_root, monkeypatch):
    root = portable_root
    port = free_port()
    stop, thread, result, children = start_session(monkeypatch, root, port,
        "import time\nprint('https://fictional-class-demo.trycloudflare.com', flush=True)\ntime.sleep(120)\n")
    try:
        url_file = root / '.runtime' / 'public-url.txt'
        wait_until(url_file.exists)
        assert url_file.read_text().strip() == 'https://fictional-class-demo.trycloudflare.com'
        assert is_housing_running('127.0.0.1', port)
        with urllib.request.urlopen(f'http://127.0.0.1:{port}/properties') as response:
            assert json.load(response)['count'] == 0
        assert (root / 'data' / 'housing.sqlite3').exists()
    finally:
        stop.set()
        thread.join(12)
    assert not thread.is_alive()
    assert result.get_nowait() == 0
    assert not url_file.exists()
    assert all(child.poll() is not None for child in children)
    assert not is_housing_running('127.0.0.1', port)
    with sqlite3.connect(root / 'data' / 'housing.sqlite3') as db:
        assert db.execute('SELECT COUNT(*) FROM properties').fetchone()[0] == 0


def test_tunnel_failure_stops_owned_server(portable_root, monkeypatch):
    port = free_port()
    stop, thread, result, children = start_session(monkeypatch, portable_root, port,
        "print('connection refused for test', flush=True)\nraise SystemExit(2)\n")
    try:
        thread.join(15)
        assert not thread.is_alive()
        assert isinstance(result.get_nowait(), RuntimeError)
        assert all(child.poll() is not None for child in children)
        assert not is_housing_running('127.0.0.1', port)
        assert 'connection refused' in (portable_root / '.runtime' / 'tunnel.log').read_text()
    finally:
        stop.set()
        thread.join(12)


def test_reused_server_is_not_stopped(portable_root, monkeypatch):
    root = portable_root
    port = free_port()
    external = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'housing.api:app',
                                 '--host', '127.0.0.1', '--port', str(port)],
                                cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                **hosting.child_options())
    try:
        wait_until(lambda: is_housing_running('127.0.0.1', port))
        stop, thread, result, children = start_session(monkeypatch, root, port,
            "import time\nprint('https://fictional-reused.trycloudflare.com', flush=True)\ntime.sleep(120)\n")
        try:
            wait_until((root / '.runtime' / 'public-url.txt').exists)
        finally:
            stop.set()
            thread.join(12)
        assert result.get_nowait() == 0
        assert len(children) == 1
        assert external.poll() is None
        assert is_housing_running('127.0.0.1', port)
    finally:
        hosting.stop_process(external)


def test_package_keeps_originals_and_import_request_without_machine_files(tmp_path):
    root = tmp_path / 'source'
    root.mkdir()
    for directory in ('housing', 'frontend', 'scripts'):
        shutil.copytree(ROOT / directory, root / directory)
    (root / 'START_PUBLIC_WINDOWS.cmd').write_bytes((ROOT / 'START_PUBLIC_WINDOWS.cmd').read_bytes())
    (root / '.venv').mkdir()
    (root / '.venv' / 'machine-secret').write_text('exclude')
    (root / '.runtime').mkdir()
    (root / '.runtime' / 'tunnel.log').write_text('exclude')
    db_path = root / 'data' / 'housing.sqlite3'
    service = HousingService(db_path)
    payload = {'json_text': '[{"租金":"8000元/月"}]', 'request_id': 'portable-test'}
    imported = service.commit(payload)
    output = tmp_path / 'portable.zip'
    assert build_package(output, root) == 1
    with zipfile.ZipFile(output) as archive:
        names = archive.namelist()
        assert 'ai-housing/frontend/app.mjs' in names
        assert 'ai-housing/START_PUBLIC_WINDOWS.cmd' in names
        assert not any('/.venv/' in name or '/.runtime/' in name or '__pycache__' in name for name in names)
        archive.extractall(tmp_path / 'destination')
    moved = HousingService(tmp_path / 'destination' / 'ai-housing' / 'data' / 'housing.sqlite3')
    assert moved.list_properties() == imported['properties']
    assert moved.commit(payload)['properties'] == imported['properties']
    assert len(moved.list_properties()) == 1


def test_named_tunnel_uses_registered_connection_and_saved_hostname(portable_root, monkeypatch):
    domain = {'hostname': 'housing.example.test', 'tunnel_id': '01234567-0123-4567-89ab-0123456789ab',
              'credentials_file': str(portable_root / 'private-credentials.json')}
    source = ("import time,sys\n"
              "assert 'run' in sys.argv and '--url' not in sys.argv\n"
              "print('Registered tunnel connection connIndex=0', flush=True)\n"
              "time.sleep(120)\n")
    stop, thread, result, children = start_session(monkeypatch, portable_root, free_port(), source, domain)
    try:
        url_file = portable_root / '.runtime' / 'public-url.txt'
        wait_until(url_file.exists)
        assert url_file.read_text().strip() == 'https://housing.example.test'
        config = json.loads((portable_root / '.runtime' / 'domain-tunnel.json').read_text(encoding='utf-8'))
        assert config['ingress'][0]['hostname'] == domain['hostname']
        assert config['ingress'][-1] == {'service': 'http_status:404'}
    finally:
        stop.set()
        thread.join(12)
    assert result.get_nowait() == 0
    assert all(child.poll() is not None for child in children)


def test_quick_tunnel_429_has_actionable_error(portable_root, monkeypatch):
    source = "print('quick tunnel provisioning failed with status 429: [10000] Tunnelstore request failed', flush=True)\n"
    stop, thread, result, children = start_session(monkeypatch, portable_root, free_port(), source)
    try:
        thread.join(15)
        error = result.get_nowait()
        assert isinstance(error, RuntimeError)
        assert 'HTTP 429' in str(error) and 'START_DOMAIN_WINDOWS.cmd' in str(error)
        assert all(child.poll() is not None for child in children)
    finally:
        stop.set()
        thread.join(12)
