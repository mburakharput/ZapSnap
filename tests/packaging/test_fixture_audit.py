"""Offline fixture audit tests; no network or personal device data."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('zapsnap_fixture_audit', ROOT / 'packaging' / 'fixture_audit.py')
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


class FixtureAuditTests(unittest.TestCase):
    def test_missing_verified_and_modified(self):
        data = b'public-test-only'
        name = 'Sample/fixture.txt'
        manifest = {'upstream_commit': 'a'*40, 'fixtures': [{
            'path': name, 'url': AUDIT.FETCHER.URL_PREFIX + 'a'*40 + '/source/' + name,
            'sha256': hashlib.sha256(data).hexdigest()}]}
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder) / 'fixtures'
            mpath = Path(folder) / 'manifest.json'
            mpath.write_text(json.dumps(manifest), encoding='utf-8')
            self.assertEqual(AUDIT.audit(mpath, base)[0]['status'], 'missing')
            target = base / name
            target.parent.mkdir(parents=True)
            target.write_bytes(data)
            self.assertEqual(AUDIT.audit(mpath, base)[0]['status'], 'verified')
            target.write_bytes(b'wrong')
            self.assertEqual(AUDIT.audit(mpath, base)[0]['status'], 'checksum_mismatch')

    def test_duplicate_manifest_entry_rejected(self):
        data = b'public'
        name = 'test.txt'
        item = {'path': name,
                'url': AUDIT.FETCHER.URL_PREFIX + 'a'*40 + '/source/' + name,
                'sha256': hashlib.sha256(data).hexdigest()}
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / 'm.json'
            p.write_text(json.dumps({'upstream_commit': 'a'*40, 'fixtures': [item, item]}))
            with self.assertRaisesRegex(ValueError, 'Duplicate'):
                AUDIT.audit(p, Path(folder) / 'fixtures')


if __name__ == '__main__':
    unittest.main()
