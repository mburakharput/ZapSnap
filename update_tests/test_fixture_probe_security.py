"""Offline fixture probe must require verified bytes and never disclose reader content."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('fixture_candidates_for_probe', ROOT / 'packaging' / 'fixture_candidates.py')
fc = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fc)
SPEC2 = importlib.util.spec_from_file_location('fixture_downloader_for_probe', ROOT / 'packaging' / 'test_fixtures.py')
fd = importlib.util.module_from_spec(SPEC2)
SPEC2.loader.exec_module(fd)
DATA = b'Channel Name,Channel Number,Service Type\nSample,1,DTV\n'
COMMIT = 'a' * 40
NAME = 'Test.Loader.Sample/TestFiles/example.csv'


def catalog(data=DATA):
    blob = b'blob ' + str(len(data)).encode() + b'\0' + data
    return {'upstream_repository': fc.UPSTREAM, 'upstream_commit': COMMIT,
            'fixtures': [{'path': NAME, 'size': len(data),
                          'git_blob_sha': hashlib.sha1(blob).hexdigest()}]}


class FixtureProbeSecurityTests(unittest.TestCase):
    def test_missing_never_calls_parser_or_creates_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / 'not-created'
            def loader(_):
                raise AssertionError('Parser should not be called')
            result = fc.probe_candidates(catalog(), base, loader)
            self.assertEqual(result[0]['parser_status'], 'not_tested')
            self.assertEqual(result[0]['integrity'], 'missing')
            self.assertFalse(base.exists())

    def test_verified_candidate_can_be_probed_without_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            dest = base / NAME
            dest.parent.mkdir(parents=True)
            dest.write_bytes(DATA)
            result = fc.probe_candidates(catalog(), base, lambda path: ([{'name': 'secret'}], 'sample'))
            self.assertEqual(result[0]['parser_status'], 'parsed_read_only')
            self.assertEqual(result[0]['channel_count'], 1)
            self.assertFalse(result[0]['device_write_supported'])
            self.assertNotIn('secret', json.dumps(result))
            self.assertEqual(dest.read_bytes(), DATA)

    def test_verified_synthetic_csv_uses_real_read_only_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            dest = base / NAME
            dest.parent.mkdir(parents=True)
            dest.write_bytes(DATA)
            before = hashlib.sha256(dest.read_bytes()).hexdigest()
            # No loader stub: exercises the same device_import.load_device_file
            # path as the application, but on a synthetic non-personal sample.
            result = fc.probe_candidates(catalog(), base)
            self.assertEqual(result[0]['parser_status'], 'parsed_read_only')
            self.assertEqual(result[0]['format_family'], 'Sharp/Hisense CSV')
            self.assertEqual(result[0]['channel_count'], 1)
            self.assertEqual(hashlib.sha256(dest.read_bytes()).hexdigest(), before)

    def test_corrupt_candidate_does_not_get_parsed(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            dest = base / NAME
            dest.parent.mkdir(parents=True)
            dest.write_bytes(b'CORRUPT')
            result = fc.probe_candidates(catalog(), base, lambda path: self.fail('called parser'))
            self.assertEqual(result[0]['integrity'], 'invalid_or_unsafe')
            self.assertEqual(result[0]['parser_status'], 'not_tested')

    def test_parser_exception_is_sanitized(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / NAME
            dest.parent.mkdir(parents=True)
            dest.write_bytes(DATA)
            def leak(_):
                raise ValueError('PRIVATE CHANNEL http://user:pass@private')
            result = fc.probe_candidates(catalog(), tmp, leak)
            self.assertEqual(result[0]['parser_status'], 'reader_rejected_or_unsupported')
            self.assertNotIn('PRIVATE', json.dumps(result))
            self.assertNotIn('pass', json.dumps(result))

    def test_existing_corrupt_active_fixture_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            name = 'Test.Loader.Sample/TestFiles/active.csv'
            item = {'path': name, 'sha256': hashlib.sha256(DATA).hexdigest(),
                    'url': fd.URL_PREFIX + COMMIT + '/source/' + name}
            dest = Path(tmp) / name
            dest.parent.mkdir(parents=True)
            dest.write_bytes(b'existing private data')
            with self.assertRaisesRegex(ValueError, 'refusing overwrite'):
                fd.download_fixture(item, COMMIT, tmp, lambda url, timeout: io.BytesIO(DATA))
            self.assertEqual(dest.read_bytes(), b'existing private data')

    def test_redirected_active_download_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            name = 'Test.Loader.Sample/TestFiles/active.csv'
            item = {'path': name, 'sha256': hashlib.sha256(DATA).hexdigest(),
                    'url': fd.URL_PREFIX + COMMIT + '/source/' + name}
            class Redirect(io.BytesIO):
                def geturl(self):
                    return 'https://untrusted.example/other'
            with self.assertRaisesRegex(ValueError, 'redirect'):
                fd.download_fixture(item, COMMIT, tmp, lambda url, timeout: Redirect(DATA))
            self.assertFalse((Path(tmp) / name).exists())


if __name__ == '__main__':
    unittest.main()
