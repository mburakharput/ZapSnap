"""Cross-process setting serialization; tests only temporary folders."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.storage.zapsnap_file_lock import settings_lock, LOCK_NAME
from src.storage.zapsnap_preferences import PreferenceStore, NAMES


class InterprocessLockTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.store = PreferenceStore({n: self.folder / (n + '.json') for n in NAMES})
        self.values = {n: {n: 'initial'} for n in NAMES}

    def test_lock_is_persistent_and_released_after_exit(self):
        with settings_lock(self.folder):
            self.assertTrue((self.folder / LOCK_NAME).is_file())
        with settings_lock(self.folder, timeout=0):
            pass
        self.assertTrue((self.folder / LOCK_NAME).exists())

    def test_competing_process_cannot_commit_or_recover(self):
        script = '''import sys
from pathlib import Path
from src.storage.zapsnap_preferences import PreferenceStore, NAMES
p=Path(sys.argv[1]); s=PreferenceStore({n:p/(n+'.json') for n in NAMES})
try:
    s.commit({n:{n:'modified'} for n in NAMES})
except TimeoutError:
    print('LOCKED')
else:
    raise SystemExit('LOCK_BYPASSED')
'''
        with settings_lock(self.folder):
            result = subprocess.run([sys.executable, '-c', script, str(self.folder)],
                                    cwd=ROOT, capture_output=True, text=True, timeout=20)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('LOCKED', result.stdout)
            self.assertFalse(self.store.journal.exists())
            self.assertFalse(any(p.exists() for p in self.store.paths.values()))
        self.store.commit(self.values)
        self.assertFalse(self.store.journal.exists())

    def test_lock_is_released_on_error(self):
        with self.assertRaises(RuntimeError):
            with settings_lock(self.folder):
                raise RuntimeError('simulated failure')
        self.assertTrue(self.store.commit(self.values))

    def test_reject_symlink_lockfile(self):
        target = self.folder / 'unrelated.txt'
        target.write_text('safe')
        link = self.folder / LOCK_NAME
        try:
            link.symlink_to(target)
        except (NotImplementedError, OSError):
            self.skipTest('symlinks unsupported')
        with self.assertRaises(OSError):
            self.store.commit(self.values)
        self.assertEqual(target.read_text(), 'safe')


if __name__ == '__main__':
    unittest.main()
