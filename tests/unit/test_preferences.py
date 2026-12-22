"""No user home or installed application is touched by these tests."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.storage import zapsnap_preferences as p
from src.recovery.zapsnap_history import EditHistory


class Preferences(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base=Path(temp.name)
        self.paths={key:self.base/(key+'.json') for key in p.NAMES}
        self.store=p.PreferenceStore(self.paths)
        self.first={name:{name:'ilk'} for name in p.NAMES}
        self.second={name:{name:'son'} for name in p.NAMES}

    def contents(self):
        return {name:json.loads(path.read_text(encoding='utf-8')) for name,path in self.paths.items()}

    def test_four_files_commit_and_restore(self):
        self.assertTrue(self.store.commit(self.first))
        self.assertEqual(self.contents(), self.first)
        self.assertTrue(self.store.commit(self.second))
        self.assertEqual(self.contents(), self.second)
        self.assertFalse(self.store.journal.exists())
        self.store.commit(self.first)
        self.assertEqual(self.contents(), self.first)

    def test_undo_redo_history_across_preferences(self):
        self.store.commit(self.first)
        history=EditHistory(self.first)
        self.store.commit(self.second)
        history.record(self.second)
        state=history.undo()
        self.store.commit(state)
        self.assertEqual(self.contents(), self.first)
        state=history.redo()
        self.store.commit(state)
        self.assertEqual(self.contents(), self.second)

    def test_write_failure_rolls_back_all_four(self):
        self.store.commit(self.first)
        actual=p._write_atomic
        def failing(path, content):
            if path==self.paths['scope'] and b'son' in content:
                raise OSError('simulated storage failure')
            return actual(path, content)
        with patch.object(p,'_write_atomic',side_effect=failing):
            with self.assertRaises(OSError):
                self.store.commit(self.second)
        self.assertEqual(self.contents(), self.first)
        self.assertFalse(self.store.journal.exists())

    def test_crash_recovery_restores_original_data(self):
        import base64
        self.store.commit(self.first)
        originals={name:base64.b64encode(path.read_bytes()).decode('ascii') for name,path in self.paths.items()}
        self.store.journal.write_text(json.dumps({'schema':1,'originals':originals}),encoding='utf-8')
        self.paths['category'].write_text(json.dumps(self.second['category']),encoding='utf-8')
        self.assertTrue(self.store.recover())
        self.assertEqual(self.contents(),self.first)
        self.assertFalse(self.store.journal.exists())

    def test_missing_files_are_removed_on_rollback(self):
        original=p._write_atomic
        def failing(path,data):
            if path==self.paths['verified'] and b'ilk' in data:
                raise OSError('stop')
            return original(path,data)
        with patch.object(p,'_write_atomic',side_effect=failing):
            with self.assertRaises(OSError):self.store.commit(self.first)
        self.assertFalse(any(x.exists() for x in self.paths.values()))

    def test_preference_recovery_does_not_touch_channel_session(self):
        from src.recovery.zapsnap_recovery import save_session, load_session
        session=[dict(name='TRT 1',url='',tvg_id='',group='',logo='',favorite=False,attrs={})]
        recovered=save_session(session,home=self.base)
        untouched=recovered.read_bytes()
        self.store.commit(self.first)
        self.store.commit(self.second)
        self.store.commit(self.first)
        self.assertEqual(recovered.read_bytes(),untouched)
        self.assertEqual(load_session(home=self.base)['channels'],session)

    def test_recovery_does_not_overwrite_corrupt_preference_journal(self):
        self.store.journal.write_text('DO NOT ERASE')
        with self.assertRaises(ValueError):self.store.commit(self.first)
        self.assertEqual(self.store.journal.read_text(),'DO NOT ERASE')

    def test_invalid_input_never_writes(self):
        with self.assertRaises(ValueError):self.store.commit({'category':{}})
        self.assertFalse(self.store.journal.exists())

    def test_symlink_target_rejected(self):
        target=self.base/'real.json';target.write_text('{}')
        link=self.paths['country']
        try:link.symlink_to(target)
        except (OSError,NotImplementedError):self.skipTest('no symlinks here')
        with self.assertRaises(OSError):self.store.commit(self.first)
        self.assertEqual(target.read_text(),'{}')

    def test_corrupt_journal_is_preserved(self):
        self.store.journal.write_text('{broken')
        with self.assertRaises(ValueError):self.store.recover()
        self.assertTrue(self.store.journal.exists())


if __name__=='__main__':unittest.main()
