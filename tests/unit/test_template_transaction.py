"""Five-file transactions, backwards journal compatibility and failure safety."""
import base64
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.storage import zapsnap_preferences as prefs
from src.recovery.zapsnap_unified_history import UnifiedHistory


class TemplateTransactionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.paths = {name: self.root / (name + '.json') for name in (*prefs.NAMES, 'template')}
        self.store = prefs.PreferenceStore(self.paths)
        self.first = {name: {'value': 'old'} for name in prefs.NAMES}
        self.first['template'] = ['Haber', 'Spor']
        self.second = {name: {'value': 'new'} for name in prefs.NAMES}
        self.second['template'] = ['Spor', 'Haber', 'Belgesel']

    def read(self):
        result = {key: json.loads(path.read_text(encoding='utf-8')) for key, path in self.paths.items()}
        result['template'] = result['template']['categories']
        return result

    def test_all_five_commit_one_journal(self):
        self.store.commit(self.first)
        self.store.commit(self.second)
        self.assertEqual(self.read(), self.second)
        self.assertFalse(self.store.journal.exists())

    def test_failure_at_template_rolls_back_all_five(self):
        self.store.commit(self.first)
        original = prefs._write_atomic
        def fail_template(path, content):
            if path == self.paths['template'] and b'Belgesel' in content:
                raise OSError('simulated disk fault')
            return original(path, content)
        with patch.object(prefs, '_write_atomic', side_effect=fail_template):
            with self.assertRaises(OSError):
                self.store.commit(self.second)
        self.assertEqual(self.read(), self.first)
        self.assertFalse(self.store.journal.exists())

    def test_v2_crash_recovery_restores_all_five(self):
        self.store.commit(self.first)
        original = {name: base64.b64encode(path.read_bytes()).decode('ascii') for name, path in self.paths.items()}
        self.store.journal.write_text(json.dumps({'schema': 2, 'originals': original}))
        self.paths['template'].write_text(json.dumps({'categories':['Changed']}))
        self.paths['category'].write_text(json.dumps({'value':'Changed'}))
        self.assertTrue(self.store.recover())
        self.assertEqual(self.read(), self.first)

    def test_old_four_file_journal_still_recovers_without_touching_template(self):
        self.store.commit(self.first)
        template_bytes = self.paths['template'].read_bytes()
        originals = {name: base64.b64encode(self.paths[name].read_bytes()).decode('ascii') for name in prefs.NAMES}
        self.store.journal.write_text(json.dumps({'schema': 1, 'originals': originals}))
        self.paths['country'].write_text('{"value":"broken"}')
        self.assertTrue(self.store.recover())
        self.assertEqual(self.read(), self.first)
        self.assertEqual(self.paths['template'].read_bytes(), template_bytes)

    def test_corrupt_five_file_journal_is_preserved(self):
        self.store.journal.write_text(json.dumps({'schema':2,'originals': {'category':None}}))
        with self.assertRaises(ValueError):
            self.store.recover()
        self.assertTrue(self.store.journal.exists())

    def test_invalid_template_rejected_before_write(self):
        self.store.commit(self.first)
        invalid = dict(self.second, template=['Spor','Spor'])
        with self.assertRaises(ValueError):
            self.store.commit(invalid)
        self.assertEqual(self.read(), self.first)

    def test_template_only_undo_and_redo_share_unified_timeline(self):
        self.store.commit(self.first)
        history = UnifiedHistory([{'name':'Channel'}], self.first)
        self.store.commit(self.second)
        history.record([{'name':'Channel'}], self.second)
        channels, values = history.candidate(True)
        self.store.commit(values)
        history.accept(True)
        self.assertEqual(self.read(), self.first)
        self.store.commit(history.candidate(False)[1])
        history.accept(False)
        self.assertEqual(self.read(), self.second)

    def test_source_integration_uses_unified_timeline(self):
        text=(Path(__file__).resolve().parents[2]/'legacy/zapsnap_app.py').read_text(encoding='utf-8')
        self.assertIn("'template': CONFIG_PATH", text)
        self.assertIn("self._commit_preferences({'template': list(cats)})", text)
        self.assertIn("self.categories = list(preferences['template'])", text)
        self.assertNotIn('self.template_history', text)


if __name__ == '__main__':
    unittest.main()
