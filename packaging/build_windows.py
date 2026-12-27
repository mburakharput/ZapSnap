"""Build unpackaged Windows application files; installer creation is separate."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = 'ZapSnap'


def run(*args):
    subprocess.run([str(a) for a in args], cwd=ROOT, check=True)


def validate_version(value):
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]+(?:\.[0-9]+){2,3}', value):
        raise ValueError('Sürüm X.Y.Z veya X.Y.Z.W biçiminde olmalı (ör. 1.0.0).')
    numbers = tuple(map(int, value.split('.')))
    if any(n > 65535 for n in numbers):
        raise ValueError('Windows dosya sürümünün her bileşeni 0–65535 aralığında olmalı.')
    return value, numbers + (0,) * (4 - len(numbers))


def version_resource(value, parts):
    dots = ', '.join(map(str, parts))
    return f'''VSVersionInfo(ffi=FixedFileInfo(filevers=({dots}), prodvers=({dots}), mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)), kids=[StringFileInfo([StringTable('040904B0', [StringStruct('CompanyName', 'mburakharput'), StringStruct('FileDescription', 'ZapSnap TV Kanal Düzenleyici'), StringStruct('FileVersion', '{value}'), StringStruct('ProductName', 'ZapSnap'), StringStruct('ProductVersion', '{value}')])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])])\n'''


def main(argv=None):
    parser = argparse.ArgumentParser(description='Build application payload only (no Setup).')
    parser.add_argument('--version', required=True)
    parser.add_argument('--ui', choices=('tk', 'qt'), default='qt',
                        help='Select UI entrypoint: qt (default, PySide6) or tk (legacy Tkinter).')
    args = parser.parse_args(argv)
    value, numbers = validate_version(args.version)
    config_path = ROOT / 'release-config.json'
    config = json.loads(config_path.read_text(encoding='utf-8'))
    if config['asset_prefix'] != APP:
        raise ValueError('Uygulama kimliği beklenenden farklı.')
    # Runtime and release versions are synchronized before tests and compilation.
    config['version'] = value
    config_path.write_text(json.dumps(config, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    (ROOT / 'src/updates/update_config.py').write_text('CONFIG = ' + repr(config) + '\n', encoding='utf-8')
    resource_dir = ROOT / 'build' / 'version-info'
    resource_dir.mkdir(parents=True, exist_ok=True)
    resource = resource_dir / 'version_info.txt'
    resource.write_text(version_resource(value, numbers), encoding='utf-8')
    # Prepare the pinned public regression fixtures, as in the existing CI pipeline.
    run(sys.executable, ROOT / 'packaging' / 'test_fixtures.py')
    # Tests run before deleting a previous successful payload.
    run(sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-v')
    dist = ROOT / 'dist'
    if dist.exists():
        shutil.rmtree(dist)
    dist.mkdir()
    if args.ui == 'qt':
        entry = ROOT / 'zapsnap_qt.py'
        ui_args = ('--collect-submodules', 'src')
    else:
        entry = ROOT / 'legacy/zapsnap_app.py'
        ui_args = ('--collect-all', 'tkinterdnd2')
    run(sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--onedir',
        '--contents-directory', '.', '--windowed', '--name', APP,
        '--distpath', dist, '--workpath', ROOT / 'build' / 'pyinstaller',
        '--specpath', ROOT / 'build' / 'pyinstaller-spec', '--paths', ROOT,
        '--version-file', resource, '--icon', ROOT / 'assets' / 'zapsnap.ico',
        '--add-data', str(ROOT / 'assets') + os.pathsep + 'assets',
        *ui_args, entry)
    payload = dist / APP
    if not (payload / (APP + '.exe')).is_file():
        raise RuntimeError('Ana EXE derleme çıktısında bulunamadı.')
    for file in payload.iterdir():
        shutil.move(str(file), str(dist / file.name))
    payload.rmdir()
    banned = {'credentials.json', 'token.json', 'token_preview.json', 'Dreamstar_Kanallari.json', 'theme_config.json', 'archive_workflow.json'}
    for file in dist.rglob('*'):
        if file.is_file() and (file.name in banned or file.suffix.lower() in {'.db', '.sqlite', '.sqlite3', '.wal', '.shm'} or file.name.endswith(('-wal', '-shm'))):
            raise RuntimeError('Derleme çıktısında kişisel/çalışma verisi: ' + file.name)
    print('Derleme tamamlandı:', dist / (APP + '.exe'))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, RuntimeError, subprocess.CalledProcessError, OSError) as exc:
        print('Derleme başarısız:', exc, file=sys.stderr)
        sys.exit(1)
