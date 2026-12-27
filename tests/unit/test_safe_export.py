"""Test staged export verification without requiring GUI or external fixtures."""
import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch
import tkinter as tk

ROOT = Path(__file__).resolve().parents[2]


def app_module():
    stub = types.ModuleType('tkinterdnd2')
    stub.DND_FILES = 'DND_Files'
    stub.COPY = 'copy'
    stub.REFUSE_DROP = 'refuse_drop'
    stub.TkinterDnD = types.SimpleNamespace(Tk=tk.Tk)
    with patch.dict(sys.modules, {'tkinterdnd2': stub}):
        spec = importlib.util.spec_from_file_location('zapsnap_export_only', ROOT / 'legacy/zapsnap_app.py')
        result = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(result)
        return result


class ExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = app_module()

    def test_json_csv_m3u_roundtrip(self):
        app = self.app
        channels = [app.Channel(name='TRT Haber', url='https://example.org/a', tvg_id='a', group='Haber', attrs={'test':'1'})]
        with tempfile.TemporaryDirectory() as folder:
            for suffix in ('.json', '.csv', '.m3u'):
                with self.subTest(suffix=suffix):
                    path = Path(folder) / ('channels' + suffix)
                    app.save_file(path, channels)
                    self.assertEqual(app.load_file(path)[0].name, 'TRT Haber')

    def test_failed_validation_preserves_old_file(self):
        app = self.app
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'channels.json'
            path.write_bytes(b'previous contents')
            with patch.object(app, 'load_file', side_effect=ValueError('corrupt staging')):
                with self.assertRaises(ValueError):
                    app.save_file(path, [app.Channel('A')])
            self.assertEqual(path.read_bytes(), b'previous contents')
            self.assertEqual(list(Path(folder).glob('*.tmp')), [])

    def test_rejects_unsupported_export_format(self):
        app = self.app
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'channels.scm'
            with self.assertRaises(ValueError):
                app.save_file(path, [app.Channel('A')])
            self.assertFalse(path.exists())

if __name__ == '__main__':unittest.main()
