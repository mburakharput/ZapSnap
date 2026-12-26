import ast
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]


class QtReportsContract(unittest.TestCase):
    def test_ui_has_proxy_aware_read_only_reporting(self):
        source = (ROOT / 'src/ui/qt_app.py').read_text(encoding='utf-8')
        ast.parse(source)
        for token in ('def visible_source_rows', 'self.proxy.mapToSource',
                      'def copy_selected_channels', 'def export_visible_channels',
                      'channels_csv_report', 'channels_tsv', 'Ctrl+Shift+C'):
            self.assertIn(token, source)
