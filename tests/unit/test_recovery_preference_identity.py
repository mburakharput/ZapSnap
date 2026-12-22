"""Validate recovery preference identity without touching user's profile."""
from dataclasses import asdict
from pathlib import Path
import tempfile
import unittest

from src.recovery.zapsnap_recovery import (preference_fingerprint, history_is_current,
                              save_session, load_session, recovery_path)


def sample():
    return dict(name='TRT 1', url='', tvg_id='', group='Haber',
                logo='', favorite=False, attrs={})


class RecoveryPreferenceIdentityTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.paths = {name: self.home / (name + '.json')
                      for name in ('category', 'country', 'scope', 'verified', 'template')}
        self.paths['category'].write_text('{}', encoding='utf-8')

    def test_restore_history_only_for_same_disk_preferences(self):
        token = preference_fingerprint(self.paths)
        history = {'states': [[sample()]], 'cursor': 0}
        save_session([sample()], home=self.home, history=history, preferences_sha256=token)
        session = load_session(home=self.home)
        self.assertEqual(session['schema'], 3)
        self.assertTrue(history_is_current(session, self.paths))
        self.paths['country'].write_text('{"country":"TR"}', encoding='utf-8')
        self.assertFalse(history_is_current(session, self.paths))
        self.assertEqual(load_session(home=self.home)['channels'], [sample()])

    def test_older_recovery_does_not_restore_history_without_fingerprint(self):
        history = {'states': [[sample()]], 'cursor': 0}
        save_session([sample()], home=self.home, history=history)
        self.assertFalse(history_is_current(load_session(home=self.home), self.paths))

    def test_bad_token_never_replaces_existing_session(self):
        save_session([sample()], home=self.home)
        old = recovery_path(self.home).read_bytes()
        with self.assertRaises(ValueError):
            save_session([sample()], home=self.home, preferences_sha256='garbage')
        self.assertEqual(recovery_path(self.home).read_bytes(), old)

    def test_missing_settings_file_changes_identity(self):
        before = preference_fingerprint(self.paths)
        self.paths['template'].write_text('[]', encoding='utf-8')
        self.assertNotEqual(preference_fingerprint(self.paths), before)

    def test_source_paths_are_read_only(self):
        self.assertFalse(self.paths['template'].exists())
        preference_fingerprint(self.paths)
        self.assertFalse(self.paths['template'].exists())


if __name__ == '__main__':
    unittest.main()
