"""No user profile is modified; all recovery persistence uses TemporaryDirectory."""
from copy import deepcopy
from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import tempfile
import unittest

from src.recovery.zapsnap_unified_history import UnifiedHistory
from src.recovery.zapsnap_recovery import save_session, load_session, recovery_path

@dataclass
class Channel:
    name: str
    url: str = ''
    tvg_id: str = ''
    group: str = ''
    logo: str = ''
    favorite: bool = False
    attrs: dict = field(default_factory=dict)


class TimelineRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.home = Path(self.t.name)
        self.prefs = {k: {} for k in ('category', 'country', 'scope', 'verified')}

    def test_undo_redo_round_trip_without_settings_write(self):
        history = UnifiedHistory([Channel('Bir')], self.prefs)
        history.record([Channel('İki')], self.prefs)
        history.record([Channel('Üç')], self.prefs)
        history.accept(True)
        recovered = history.channel_only_recovery()
        save_session([Channel('İki')], home=self.home, history=recovered)
        session = load_session(home=self.home)
        self.assertEqual(session['schema'], 2)
        restored = UnifiedHistory([], self.prefs)
        restored.restore_channel_only(session['history'], self.prefs, Channel)
        self.assertEqual(restored.candidate(True)[0][0].name, 'Bir')
        self.assertEqual(restored.candidate(False)[0][0].name, 'Üç')
        self.assertEqual(restored.cursor, 1)

    def test_preference_changes_disable_history_export(self):
        history = UnifiedHistory([Channel('Bir')], self.prefs)
        change = deepcopy(self.prefs)
        change['country']['abc'] = 'Türkiye'
        history.record([Channel('İki')], change)
        self.assertIsNone(history.channel_only_recovery())

    def test_schema_one_remains_readable(self):
        save_session([Channel('Eski')], home=self.home)
        doc = load_session(home=self.home)
        self.assertEqual(doc['schema'], 1)
        self.assertNotIn('history', doc)

    def test_reject_wrong_cursor_and_preserve_previous_record(self):
        save_session([Channel('Önce')], home=self.home)
        before = recovery_path(self.home).read_bytes()
        record = {'states': [[asdict(Channel('A'))]], 'cursor': 5}
        with self.assertRaises(ValueError):
            save_session([Channel('A')], home=self.home, history=record)
        self.assertEqual(before, recovery_path(self.home).read_bytes())

    def test_reject_active_state_mismatch(self):
        payload = {'states': [[asdict(Channel('Başka'))]], 'cursor': 0}
        with self.assertRaises(ValueError):
            save_session([Channel('Etkin')], home=self.home, history=payload)
        self.assertFalse(recovery_path(self.home).exists())

    def test_reject_corrupted_schema_two_without_modifying_file(self):
        save_session([Channel('Önce')], home=self.home)
        path = recovery_path(self.home)
        payload = json.loads(path.read_text(encoding='utf-8'))
        payload['schema'] = 2
        payload['history'] = {'states': [], 'cursor': 0}
        path.write_text(json.dumps(payload), encoding='utf-8')
        before = path.read_bytes()
        with self.assertRaises(ValueError):
            load_session(home=self.home)
        self.assertEqual(before, path.read_bytes())


if __name__ == '__main__':
    unittest.main()
