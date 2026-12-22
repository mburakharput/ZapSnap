"""Recovery tests use only temporary directories, never the user's home."""
import json
import tempfile
import unittest
from dataclasses import dataclass, field
from pathlib import Path

from src.recovery.zapsnap_recovery import save_session, load_session, discard_session, recovery_path


@dataclass
class Channel:
    name: str
    url: str = ''
    tvg_id: str = ''
    group: str = ''
    logo: str = ''
    favorite: bool = False
    attrs: dict = field(default_factory=dict)


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)

    def test_no_automatic_file_on_read(self):
        self.assertIsNone(load_session(home=self.home))
        self.assertFalse(recovery_path(self.home).exists())

    def test_roundtrip_unicode_and_attrs(self):
        channels = [Channel('TRT Çocuk', url='https://example.invalid/a', attrs={'nested': {'a': 1}})]
        path = save_session(channels, source='original.tar', home=self.home)
        self.assertEqual(load_session(home=self.home)['channels'][0]['name'], 'TRT Çocuk')
        self.assertEqual(load_session(home=self.home)['source'], 'original.tar')
        self.assertTrue(path.exists())
        discard_session(home=self.home)
        self.assertIsNone(load_session(home=self.home))

    def test_atomic_failure_keeps_previous(self):
        save_session([Channel('Good')], home=self.home)
        before = recovery_path(self.home).read_bytes()
        invalid = [Channel('Bad', attrs={'unexpected': object()})]
        with self.assertRaises(TypeError):
            save_session(invalid, home=self.home)
        self.assertEqual(before, recovery_path(self.home).read_bytes())

    def test_reject_invalid_schema_without_modifying_file(self):
        path = save_session([Channel('Safe')], home=self.home)
        payload = json.loads(path.read_text(encoding='utf-8'))
        payload['schema'] = 42
        path.write_text(json.dumps(payload), encoding='utf-8')
        before = path.read_bytes()
        with self.assertRaises(ValueError):
            load_session(home=self.home)
        self.assertEqual(path.read_bytes(), before)

    def test_reject_symlink_recovery_file(self):
        external = self.home / 'not-recovery.json'
        external.write_text('{}')
        folder = self.home / '.zapsnap'
        folder.mkdir()
        try:
            (folder / 'unfinished-session.json').symlink_to(external)
        except (OSError, NotImplementedError):
            self.skipTest('Symlinks unavailable')
        with self.assertRaises(ValueError):
            save_session([Channel('Test')], home=self.home)
        self.assertEqual(external.read_text(), '{}')

    def test_empty_record_validation(self):
        with self.assertRaises(ValueError):
            save_session([{'name': 'Incomplete'}], home=self.home)
        self.assertFalse(recovery_path(self.home).exists())


if __name__ == '__main__':
    unittest.main()
