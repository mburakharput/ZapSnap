"""Synthetic, network-free tests of pinned public device fixture handling."""
import importlib.util
import hashlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('zapsnap_fixture_fetcher', Path(__file__).resolve().parents[2] / 'packaging' / 'test_fixtures.py')
fixtures = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fixtures)

COMMIT = 'a' * 40
DATA = b'public fixture synthetic payload\n'


def item(path='Test.Loader.Sample/TestFiles/example.bin', content=DATA):
    return {
        'path': path,
        'sha256': hashlib.sha256(content).hexdigest(),
        'url': fixtures.URL_PREFIX + COMMIT + '/source/' + path,
    }


class MockResponse(io.BytesIO):
    pass


class FixtureProvenanceTests(unittest.TestCase):
    def test_download_only_after_digest_check_and_no_redownload(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'fixtures'
            calls = []

            def opener(url, timeout):
                calls.append((url, timeout))
                return MockResponse(DATA)

            self.assertEqual(fixtures.download_fixture(item(), COMMIT, root, opener), 'downloaded')
            path, _, _ = fixtures.checked_fixture(item(), COMMIT, root)
            self.assertEqual(path.read_bytes(), DATA)
            self.assertEqual(fixtures.download_fixture(item(), COMMIT, root, opener), 'verified')
            self.assertEqual(len(calls), 1)

    def test_atomic_download_preserves_racing_target(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'fixtures'
            target, _, _ = fixtures.checked_fixture(item(), COMMIT, root)
            operation = 'rename' if os.name == 'nt' else 'link'
            publish = getattr(os, operation)

            def race(source, destination, **kwargs):
                Path(destination).write_bytes(b'concurrent fixture')
                return publish(source, destination, **kwargs)

            with patch.object(os, operation, side_effect=race):
                with self.assertRaises(FileExistsError):
                    fixtures.download_fixture(item(), COMMIT, root,
                                              lambda url, timeout: MockResponse(DATA))
            self.assertEqual(target.read_bytes(), b'concurrent fixture')
            self.assertEqual(list(target.parent.glob('.fixture-*')), [])

    def test_wrong_digest_does_not_write_or_replace(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'fixtures'
            path, _, _ = fixtures.checked_fixture(item(), COMMIT, root)
            path.parent.mkdir(parents=True)
            path.write_bytes(b'old')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                fixtures.download_fixture(item(), COMMIT, root,
                                          lambda url, timeout: MockResponse(b'wrong'))
            self.assertEqual(path.read_bytes(), b'old')

    def test_rejects_unpinned_or_unsafe_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            for path in ('../x', '/absolute', 'C:/x', 'foo\\bar', 'foo/../bar', 'foo//bar'):
                with self.subTest(path=path):
                    with self.assertRaises(ValueError):
                        fixtures.checked_fixture(item(path), COMMIT, folder)
            altered = item()
            altered['url'] = altered['url'].replace(COMMIT, 'b' * 40)
            with self.assertRaises(ValueError):
                fixtures.checked_fixture(altered, COMMIT, folder)

    def test_symlinked_path_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'fixtures'
            root.mkdir()
            outside = Path(folder) / 'outside'
            outside.mkdir()
            try:
                (root / 'Test.Loader.Sample').symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest('Symlink permission unavailable')
            with self.assertRaises(ValueError):
                fixtures.checked_fixture(item(), COMMIT, root)
            self.assertEqual(list(outside.iterdir()), [])

    def test_too_large_payload_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(fixtures, 'MAX_FIXTURE_BYTES', 3):
                with self.assertRaisesRegex(ValueError, 'size limit'):
                    fixtures.download_fixture(item(), COMMIT, Path(folder),
                                              lambda url, timeout: MockResponse(DATA))
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_missing_fixture_local_skip_but_strict_ci_fails(self):
        root = Path(__file__).resolve().parents[2]
        code = (
            'import sys\n'
            'from pathlib import Path\n'
            'sys.path.insert(0, str(Path("tests")/"devices"))\n'
            'import unittest\n'
            'from test_device_import import DeviceImportTests\n'
            'case=DeviceImportTests("test_real_device_exports_and_source_immutability")\n'
            'try:\n'
            ' case.fixture("not-present-anywhere-zapsnap-fixture.bin")\n'
            'except unittest.SkipTest:\n'
            ' print("skipped"); raise SystemExit(0)\n'
            'except AssertionError:\n'
            ' print("strict-failure"); raise SystemExit(3)\n'
            'raise SystemExit(4)\n'
        )
        env = os.environ.copy()
        env.pop('ZAPSNAP_REQUIRE_DEVICE_FIXTURES', None)
        local = subprocess.run([sys.executable, '-c', code], cwd=root,
                               capture_output=True, text=True, env=env)
        self.assertEqual(local.returncode, 0, local.stderr)
        env['ZAPSNAP_REQUIRE_DEVICE_FIXTURES'] = '1'
        strict = subprocess.run([sys.executable, '-c', code], cwd=root,
                                capture_output=True, text=True, env=env)
        self.assertEqual(strict.returncode, 3, strict.stderr)


if __name__ == '__main__':
    unittest.main()
