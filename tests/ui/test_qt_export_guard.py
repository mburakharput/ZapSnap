import os
import tempfile
import unittest
from pathlib import Path
from src.channels.channel_view_export import ensure_distinct_export_target


class QtExportGuardTests(unittest.TestCase):
    def test_same_source_path_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'source.csv'
            path.write_text('original')
            with self.assertRaises(ValueError):
                ensure_distinct_export_target(path, path)
            self.assertEqual(path.read_text(), 'original')
            other = path.with_name('report.csv')
            self.assertEqual(ensure_distinct_export_target(other, path), other)

    def test_hardlink_to_source_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'source.csv'
            path.write_text('original')
            alias = path.with_name('alias.csv')
            try:
                os.link(path, alias)
            except OSError:
                self.skipTest('Hard link not supported')
            with self.assertRaises(ValueError):
                ensure_distinct_export_target(alias, path)

    def test_symlink_target_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'source.csv'
            path.write_text('original')
            alias = path.with_name('alias.csv')
            try:
                alias.symlink_to(path)
            except OSError:
                self.skipTest('Symbolic link not supported')
            with self.assertRaises(ValueError):
                ensure_distinct_export_target(alias, path)

    def test_all_five_export_paths_use_guard(self):
        source = (Path(__file__).resolve().parents[2] / 'src/ui/qt_app.py').read_text(encoding='utf-8')
        for method in ('export_device_report', 'export_lamedb_v4_experimental', 'export_catalog', 'export_visible_channels',
                       'save_as', 'export_classification'):
            section = source.split('    def ' + method + '(', 1)[1].split('\n    def ', 1)[0]
            self.assertIn('ensure_distinct_export_target', section)
