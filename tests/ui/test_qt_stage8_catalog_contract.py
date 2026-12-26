"""Static fallback when PySide6 is not available on the test host."""
import ast
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]

class CatalogUXContracts(unittest.TestCase):
    def test_qt_source_is_syntactically_valid(self):
        ast.parse((ROOT/'src/ui/qt_app.py').read_text(encoding='utf-8'))

    def test_catalog_satellite_filter_and_numeric_sort_are_wired(self):
        source = (ROOT/'src/ui/qt_app.py').read_text(encoding='utf-8')
        for fragment in ('class CatalogFilter(ChannelFilter)', 'self.catalog_satellite',
                         'self.catalog_satellite.currentIndexChanged.connect',
                         'self.catalog_search_error', 'def refresh_satellite_options',
                         'def filter_catalog_search', 'self.NUMERIC_FIELDS'):
            self.assertIn(fragment, source)

    def test_launcher_and_no_tk_import(self):
        self.assertTrue((ROOT/'Başlat.bat').is_file())
        self.assertNotIn('from zapsnap_app import', (ROOT/'src/ui/qt_app.py').read_text())
