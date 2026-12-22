"""Signed manifest / asset selection regression and attack tests."""
import copy
import hashlib
import importlib.util
import io
import json
import sys
from urllib.parse import quote
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'packaging')]
import release_signing as sign
spec = importlib.util.spec_from_file_location('verified_updater', ROOT / 'src/updates/release_updater.py')
u = importlib.util.module_from_spec(spec)
spec.loader.exec_module(u)


class Updates(unittest.TestCase):
    def setUp(self):
        self.seed = bytes(range(32))
        self.config = {'version': '1.2.0', 'repository': 'owner/releases', 'asset_prefix': 'App',
                       'tag_prefix': 'App-v', 'signing_public_key': sign.public_key(self.seed).hex()}
        self.body = b'MZ-test'
        self.base = 'https://github.com/owner/releases/releases/download/App-v1.3.0/'
        self.name = 'Installer Choice.exe'
        self.release = {'tag_name': 'App-v1.3.0', 'assets': []}
        self.set_asset(self.name)

    def asset(self, name, data=b'MZ-test'):
        return {'name': name, 'state': 'uploaded', 'size': len(data),
                'digest': 'sha256:' + hashlib.sha256(data).hexdigest(),
                'browser_download_url': self.base + quote(name, safe='')}

    def set_asset(self, name):
        self.name = name
        self.release['assets'] = [self.asset(name),
            self.asset('App-1.3.0-manifest.json'),
            self.asset('App-1.3.0-manifest.json.sig')]

    def record(self, **changes):
        data = dict(schema=1, app='App', version='1.3.0', tag='App-v1.3.0',
                    name=self.name, size=len(self.body), sha256=hashlib.sha256(self.body).hexdigest())
        data.update(changes)
        return json.dumps(data, sort_keys=True).encode('ascii')

    def signed(self, manifest=None, seed=None):
        manifest = self.record() if manifest is None else manifest
        item = u.candidate(self.config, self.release)
        with patch.object(u, '_read_small', side_effect=[manifest.decode('ascii'), sign.sign(seed or self.seed, manifest).hex()]):
            return u.signed_item(self.config, item)

    def test_two_different_exe_names_same_version(self):
        for name in ('App-1.3.0-Setup-x64.exe', 'Custom Windows Installer.exe'):
            with self.subTest(name=name):
                self.set_asset(name)
                item = self.signed()
                self.assertEqual(item['name'], name)
                self.assertEqual(item['url'], self.base + quote(name, safe=''))

    def test_invalid_signature_rejected(self):
        with self.assertRaises(u.UpdateError):
            self.signed(seed=bytes(reversed(range(32))))

    def test_wrong_sha_in_signed_manifest_rejected(self):
        with self.assertRaises(u.UpdateError):
            self.signed(manifest=self.record(sha256='0' * 64))

    def test_mismatched_download_sha_rejected(self):
        item = self.signed()
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'temp'; target.mkdir()
            with patch.object(u.tempfile, 'mkdtemp', return_value=str(target)), patch.object(u, 'open_url', return_value=io.BytesIO(b'XX-test')):
                with self.assertRaises(u.UpdateError):u.download(self.config, item)
            self.assertFalse(target.exists())

    def test_path_url_and_unsafe_names_rejected(self):
        for name in ('../evil.exe', 'dir/evil.exe', r'dir\\evil.exe', 'https://evil.test/a.exe',
                     'C:evil.exe', 'a..exe', 'a.exe/other.exe', 'a.exe?x'):
            with self.subTest(name=name), self.assertRaises(u.UpdateError):
                self.signed(manifest=self.record(name=name))

    def test_duplicate_case_insensitive_asset_rejected(self):
        self.release['assets'].append(self.asset(self.name.upper()))
        with self.assertRaises(u.UpdateError):self.signed()

    def test_wrong_asset_digest_rejected(self):
        self.release['assets'][0]['digest'] = 'sha256:' + '0' * 64
        with self.assertRaises(u.UpdateError):self.signed()

    def test_wrong_asset_size_rejected(self):
        self.release['assets'][0]['size'] = len(self.body) + 1
        with self.assertRaises(u.UpdateError):self.signed()

    def test_wrong_repository_url_rejected(self):
        self.release['assets'][0]['browser_download_url'] = 'https://github.com/other/releases/releases/download/App-v1.3.0/' + self.name
        with self.assertRaises(u.UpdateError):self.signed()

    def test_other_app_version_and_tag_rejected(self):
        for extra in ({'app':'Other'}, {'version':'1.4.0'}, {'tag':'Other-v1.3.0'}):
            with self.subTest(extra=extra), self.assertRaises(u.UpdateError):
                self.signed(manifest=self.record(**extra))

    def test_unsigned_download_rejected_without_network(self):
        item = u.candidate(self.config, self.release)
        with patch.object(u, 'open_url') as opened, self.assertRaises(u.UpdateError):
            u.download(self.config, item)
        opened.assert_not_called()

    def test_valid_download(self):
        item = self.signed()
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory) / 'temp';tmp.mkdir()
            with patch.object(u.tempfile,'mkdtemp',return_value=str(tmp)),patch.object(u,'open_url',return_value=io.BytesIO(self.body)):
                self.assertEqual(u.download(self.config,item).read_bytes(),self.body)

    def test_no_downgrade_or_prerelease(self):
        self.config['version'] = '1.4.0'
        self.assertIsNone(u.candidate(self.config,self.release))
        self.config['version'] = '1.2.0'
        for field in ('draft','prerelease'):
            release = copy.deepcopy(self.release);release[field]=True
            self.assertIsNone(u.candidate(self.config,release))

    def test_channel_identity_preserved(self):
        from src.updates.update_config import CONFIG
        self.assertEqual(CONFIG['repository'], 'mburakharput/Software-Releases')
        self.assertEqual(CONFIG['asset_prefix'], 'ZapSnap')
        self.assertEqual(CONFIG['tag_prefix'], 'ZapSnap-v')
        self.assertEqual(len(bytes.fromhex(CONFIG['signing_public_key'])),32)
        self.assertEqual(CONFIG, json.loads((ROOT/'release-config.json').read_text(encoding='utf-8')))

if __name__ == '__main__': unittest.main()
