import json
import subprocess

import pytest

from scripts.setup_domain import configure_domain
from scripts.temporary_host import domain_settings

TUNNEL_ID = '01234567-0123-4567-89ab-0123456789ab'


def test_setup_reuses_credentials_and_does_not_overwrite_existing_dns(tmp_path, monkeypatch):
    certificate = tmp_path / 'cert.pem'
    certificate.write_text('fictional-test-certificate')
    commands = []

    def run(command, **kwargs):
        commands.append(command)
        if 'create' in command:
            credential = command[command.index('--credentials-file') + 1]
            from pathlib import Path
            Path(credential).write_text(json.dumps({'TunnelID': TUNNEL_ID}))
        return subprocess.CompletedProcess(command, 0, '', '')

    monkeypatch.setattr(subprocess, 'run', run)
    kwargs = {'binary': 'fake-cloudflared', 'root': tmp_path, 'certificate': certificate}
    configure_domain('housing.example.test', **kwargs)
    configure_domain('housing.example.test', **kwargs)
    assert sum('create' in command for command in commands) == 1
    assert all('--overwrite-dns' not in command for command in commands)
    settings = domain_settings(tmp_path)
    assert settings['hostname'] == 'housing.example.test' and settings['tunnel_id'] == TUNNEL_ID


def test_dns_conflict_does_not_activate_partial_domain_setup(tmp_path, monkeypatch):
    certificate = tmp_path / 'cert.pem'
    certificate.write_text('fictional-test-certificate')
    runtime = tmp_path / '.runtime'
    runtime.mkdir()
    (runtime / 'housing-tunnel-credentials.json').write_text(json.dumps({'TunnelID': TUNNEL_ID}))
    monkeypatch.setattr(subprocess, 'run', lambda *args, **kwargs: subprocess.CompletedProcess(args, 1, '', 'conflict'))
    with pytest.raises(RuntimeError, match='DNS'):
        configure_domain('housing.example.test', binary='fake-cloudflared', root=tmp_path, certificate=certificate)
    assert not (runtime / 'domain-settings.json').exists()
