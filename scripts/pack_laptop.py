"""建立可搬到筆電的 ZIP；SQLite 使用線上備份，排除 venv、Git、舊備份及日誌。"""
import argparse
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path

from .serve import ROOT

DIRECTORIES = ('housing', 'frontend', 'scripts', 'tests', 'examples')


def build_package(output, root=ROOT, db_path=None):
    output = Path(output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    database = Path(db_path) if db_path else root / 'data' / 'housing.sqlite3'
    if not database.is_file():
        raise RuntimeError(f'找不到要搬移的資料庫：{database}')
    with tempfile.TemporaryDirectory(prefix='housing-laptop-') as temporary:
        snapshot = Path(temporary) / 'housing.sqlite3'
        # mode=ro 避免錯誤路徑意外建立空資料庫；backup 保含進行中 WAL 的一致快照。
        with closing(sqlite3.connect(database.resolve().as_uri() + '?mode=ro', uri=True)) as source:
            with closing(sqlite3.connect(snapshot)) as target:
                source.backup(target)
                count = target.execute('SELECT COUNT(*) FROM properties').fetchone()[0]
                if target.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                    raise RuntimeError('資料庫完整性檢查未通過，取消打包。')
        with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as archive:
            files = [path for path in root.iterdir() if path.is_file() and
                     (path.suffix in ('.md', '.txt', '.cmd', '.ini') or path.name == '.gitignore')]
            for directory in DIRECTORIES:
                files.extend(path for path in (root / directory).rglob('*') if path.is_file()
                             and '__pycache__' not in path.parts and path.suffix != '.pyc')
            for path in sorted(files):
                archive.write(path, 'ai-housing/' + path.relative_to(root).as_posix())
            archive.write(snapshot, 'ai-housing/data/housing.sqlite3')
    return count


def main(argv=None):
    parser = argparse.ArgumentParser(description='打包目前程式與房源，搬到 Windows 筆電')
    parser.add_argument('--output', default=str(ROOT / 'exports' / 'ai-housing-laptop.zip'))
    args = parser.parse_args(argv)
    count = build_package(args.output)
    print(f'已打包 {count} 筆房源：{Path(args.output).resolve()}')
    print('請只私下傳送此 ZIP；它包含目前的房源資料庫。')


if __name__ == '__main__':
    main()
