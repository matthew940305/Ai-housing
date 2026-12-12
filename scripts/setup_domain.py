"""用擁有者既有的 Cloudflare 登入憑證設定租屋助手固定網域。"""
import argparse
import json
import re
import subprocess
from pathlib import Path
from uuid import UUID

from .serve import ROOT
from .temporary_host import child_options, ensure_cloudflared


def configure_domain(hostname, *, binary, root=ROOT, certificate=None):
    if not re.fullmatch(r'[a-z0-9]+(?:[a-z0-9.-]*[a-z0-9])?\.[a-z]{2,}', hostname):
        raise RuntimeError('請提供完整網域，例如 housing.steadyaid.win。')
    certificate = Path(certificate) if certificate else Path.home() / '.cloudflared' / 'cert.pem'
    if not certificate.is_file():
        raise RuntimeError('找不到 Cloudflare 擁有者登入憑證。請先執行 cloudflared tunnel login。')
    runtime = root / '.runtime'
    runtime.mkdir(parents=True, exist_ok=True)
    credential = runtime / 'housing-tunnel-credentials.json'
    base = [str(binary), 'tunnel', '--origincert', str(certificate)]

    def run(options, description):
        process = subprocess.run([*base, *options], capture_output=True, text=True,
                                 encoding='utf-8', errors='replace', timeout=60, **child_options())
        if process.returncode:
            # 憑證與帳戶資料不出現在終端輸出。
            raise RuntimeError(f'{description}失敗（結束碼 {process.returncode}）。請確認網路、網域權限與 Cloudflare 登入狀態。')

    if not credential.is_file():
        run(['create', '--output', 'json', '--credentials-file', str(credential),
             'ai-housing-steadyaid'], '建立租屋助手專用 Tunnel')
    tunnel_data = json.loads(credential.read_text(encoding='utf-8'))
    tunnel_id = str(UUID(tunnel_data['TunnelID']))
    # 不使用 overwrite-dns，已有不同指向時要求人工確認。
    run(['route', 'dns', tunnel_id, hostname], '新增固定網域 DNS')
    settings = {'hostname': hostname, 'tunnel_id': tunnel_id, 'credentials_file': str(credential)}
    target = runtime / 'domain-settings.json'
    temporary = target.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(settings, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    temporary.replace(target)
    return settings


def main(argv=None):
    parser = argparse.ArgumentParser(description='一次設定 Cloudflare 固定網域')
    parser.add_argument('--hostname', default='housing.steadyaid.win')
    args = parser.parse_args(argv)
    try:
        settings = configure_domain(args.hostname, binary=ensure_cloudflared())
        print(f'已設定 https://{settings["hostname"]}/')
        print('之後雙擊 START_DOMAIN_WINDOWS.cmd 開啟網站。')
        return 0
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        print(f'網域設定未完成：{error}')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
