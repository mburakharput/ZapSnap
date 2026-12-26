import tempfile
import unittest
from pathlib import Path

from src.ui.qt_drop import select_drop_file


class SafeDropTests(unittest.TestCase):
    def test_single_existing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'channel.m3u'
            file.write_text('#EXTM3U\n', encoding='utf-8')
            self.assertEqual(select_drop_file([file]), file)
            self.assertEqual(select_drop_file([str(file)]), file)

    def test_multiple_files_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / 'a.m3u', Path(tmp) / 'b.m3u'
            a.touch()
            b.touch()
            with self.assertRaisesRegex(ValueError, 'tek kanal dosyası'):
                select_drop_file([a, b])

    def test_directories_missing_empty_and_invalid_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            for paths in ([tmp], [Path(tmp) / 'missing.bin'], [], [''], [None]):
                with self.subTest(paths=paths), self.assertRaises(ValueError):
                    select_drop_file(paths)

    def test_qt_viewport_and_main_window_share_drop_handler(self):
        app = (Path(__file__).resolve().parents[2] / 'src/ui/qt_app.py').read_text(encoding='utf-8')
        self.assertIn('self.table.viewport().installEventFilter(self)', app)
        self.assertIn('def eventFilter(self, source, event):', app)
        self.assertIn('select_drop_file(paths)', app)
        self.assertIn('self.open_path(selected)', app)
        self.assertIn('if not self.approve_discard():', app)
        self.assertIn('any(not url.isLocalFile() for url in urls)', app)
