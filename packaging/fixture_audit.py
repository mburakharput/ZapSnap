"""Offline public fixture readiness audit; no download, modification or private paths."""
import hashlib
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('zapsnap_fixture_fetcher', Path(__file__).with_name('test_fixtures.py'))
FETCHER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(FETCHER)


def audit(manifest_path=None, base=None):
    manifest = json.loads(Path(manifest_path or ROOT / 'data' / 'test-fixtures.json').read_text(encoding='utf-8'))
    results = []
    seen = set()
    for item in manifest['fixtures']:
        path, _, digest = FETCHER.checked_fixture(item, manifest['upstream_commit'], base or FETCHER.BASE)
        if path in seen:
            raise ValueError('Duplicate fixture manifest path.')
        seen.add(path)
        if not path.exists():
            state = 'missing'
        elif not path.is_file():
            state = 'unsafe'
        else:
            sha = hashlib.sha256()
            with path.open('rb') as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                    sha.update(chunk)
            state = 'verified' if sha.hexdigest() == digest else 'checksum_mismatch'
        results.append({'fixture': item['path'], 'status': state})
    return results


def main():
    results = audit()
    counts = {key: sum(item['status'] == key for item in results)
              for key in ('verified', 'missing', 'checksum_mismatch', 'unsafe')}
    print('Public device fixture readiness:', json.dumps(counts, sort_keys=True))
    for result in results:
        if result['status'] != 'verified':
            print(result['status'], result['fixture'])
    return 0 if counts['verified'] == len(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
