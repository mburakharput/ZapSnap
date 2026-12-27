import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.ui.qt_recent_files import normalize_recent, recent_label, MAX_RECENT_FILES


class RecentFilesTests(unittest.TestCase):
    def test_newest_first_deduplicated_and_missing_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = Path(tmp) / 'one.m3u'
            b = Path(tmp) / 'two.json'
            a.write_text('a', encoding='utf-8')
            b.write_text('b', encoding='utf-8')
            result = normalize_recent([str(a), str(b), str(a), str(Path(tmp) / 'gone.csv')], str(b))
            self.assertEqual(result, [str(b.resolve()), str(a.resolve())])

    def test_maximum_and_empty_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = [Path(tmp) / f'{i}.csv' for i in range(12)]
            for p in files:
                p.touch()
            self.assertEqual(len(normalize_recent(files)), MAX_RECENT_FILES)
            self.assertEqual(normalize_recent(['', None, {}, str(Path(tmp) / 'missing')]), [])

    def test_strict_resolution_denied_still_checks_real_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            valid = Path(tmp) / 'readable.csv'
            valid.touch()
            missing = Path(tmp) / 'missing.csv'
            resolve = Path.resolve

            def restricted(path, strict=False):
                if strict:
                    raise PermissionError('final-path resolution denied')
                return resolve(path, strict=False)

            with patch.object(Path, 'resolve', restricted):
                self.assertEqual(normalize_recent([valid, missing, tmp, valid]),
                                 [str(valid.resolve())])

    def test_directories_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(normalize_recent([tmp]), [])

    def test_label_disambiguates_folder_and_truncates(self):
        label = recent_label('/projects/channel_lists/test.m3u')
        self.assertIn('test.m3u', label)
        self.assertIn('channel_lists', label)
        self.assertLessEqual(len(recent_label('verylong' * 30, 26)), 26)

    def test_qt_contract_respects_unsaved_edits(self):
        root = Path(__file__).resolve().parents[2]
        app = (root / 'src/ui/qt_app.py').read_text(encoding='utf-8')
        self.assertIn('self.recent_menu.aboutToShow.connect(self.refresh_recent_menu)', app)
        self.assertIn('self.remember_recent_file(path)', app)
        self.assertIn('self.open_path(Path(target))', app)
        self.assertIn('if not self.approve_discard():', app)
        self.assertIn("self.settings.remove('recent_files')", app)
