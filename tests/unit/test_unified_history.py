"""Pure regressions for the unified timeline (no user files touched)."""
import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.recovery.zapsnap_unified_history import UnifiedHistory


class UnifiedHistoryTests(unittest.TestCase):
    def setUp(self):
        self.original=[{'name':'A'}]
        self.prefs={'category': {'A':'Ulusal'}, 'country': {}, 'scope': {}, 'verified': {}}
        self.history=UnifiedHistory(self.original,self.prefs,limit=2)

    def test_atomic_combined_snapshot(self):
        changed=[{'name':'B'}]
        changed_prefs={'category': {'B':'Spor'}, 'country': {}, 'scope': {}, 'verified': {}}
        self.assertTrue(self.history.record(changed,changed_prefs))
        self.assertEqual(self.history.candidate(True),(self.original,self.prefs))
        self.assertEqual(self.history.accept(True),(self.original,self.prefs))
        self.assertEqual(self.history.accept(False),(changed,changed_prefs))

    def test_failed_commit_must_not_advance(self):
        self.history.record([{'name':'B'}],self.prefs)
        before=self.history.cursor
        self.assertIsNotNone(self.history.candidate(True))
        self.assertEqual(self.history.cursor,before)
        self.assertEqual(self.history.accept(True)[0],self.original)

    def test_branching_discards_redo(self):
        self.history.record([{'name':'B'}],self.prefs)
        self.history.accept(True)
        self.history.record([{'name':'C'}],self.prefs)
        self.assertIsNone(self.history.candidate(False))

    def test_bounded_and_immutable(self):
        for name in ('B','C','D'):
            self.history.record([{'name':name}],self.prefs)
        self.assertEqual(len(self.history.states),3)
        result=self.history.candidate(True)
        result[0][0]['name']='modified'
        self.assertNotEqual(self.history.candidate(True)[0][0]['name'],'modified')

    def test_noop_does_not_create_entry(self):
        self.assertFalse(self.history.record(self.original,self.prefs))
        self.assertEqual(self.history.cursor,0)

if __name__ == '__main__':
    unittest.main()

class UnifiedIntegrationContract(unittest.TestCase):
    """Headless source contracts; native Tk acceptance remains a Windows task."""
    def test_shortcuts_route_to_single_timeline(self):
        text = (Path(__file__).resolve().parents[2] / 'legacy/zapsnap_app.py').read_text(encoding='utf-8')
        self.assertIn("self.bind_all('<Control-z>', self.undo_unified_edit)", text)
        self.assertIn("self.bind_all('<Control-y>', self.redo_unified_edit)", text)
        self.assertIn('self.unified_history.accept(backward)', text)
        self.assertIn('self.preference_store.commit(preferences)', text)
        self.assertLess(text.index('self.preference_store.commit(preferences)'),
                        text.index('self.unified_history.accept(backward)'))
        self.assertIn('defer_history=True', text)
        self.assertIn('self.unified_history.reset(self.channels, self._preference_snapshot())', text)
