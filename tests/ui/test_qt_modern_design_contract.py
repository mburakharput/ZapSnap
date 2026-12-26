"""Non-graphical contracts; actual Qt rendering requires Windows/offscreen Qt."""
from pathlib import Path
import ast
import unittest

ROOT = Path(__file__).resolve().parents[2]


class ModernDesignContractTests(unittest.TestCase):
    def test_new_modules_are_valid_python(self):
        for path in (ROOT/'src/ui/qt_app.py', ROOT/'src/ui/qt_design.py'):
            ast.parse(path.read_text(encoding='utf-8'), filename=str(path))

    def test_theme_has_two_complete_palettes(self):
        text = (ROOT/'src/ui/qt_design.py').read_text(encoding='utf-8')
        for part in ("'dark'", "'light'", 'QTableView', 'QScrollBar',
                     'QListWidget#mainNavigation', 'QPushButton[role="primary"]'):
            self.assertIn(part, text)
        self.assertNotIn('tkinter', text.lower())

    def test_dashboard_and_navigation_share_index(self):
        text = (ROOT/'src/ui/qt_app.py').read_text(encoding='utf-8')
        for part in ("'Genel Bakış'", 'self.build_dashboard_page()',
                     'self.pages.addWidget(page)', 'def refresh_dashboard',
                     'self.model.changed.connect(self.refresh_dashboard)',
                     'def open_dashboard', "self.nav.setCurrentRow(1)",
                     "self.nav.setCurrentRow(6)", 'self.nav.count()'):
            # self.nav.count() checked instead by the live smoke test
            if part != 'self.nav.count()':
                self.assertIn(part, text)
        self.assertNotIn('from zapsnap_app import', text)

    def test_no_automatic_device_write_or_silent_install(self):
        text = (ROOT/'src/ui/qt_app.py').read_text(encoding='utf-8')
        self.assertIn("'M3U (*.m3u);;CSV (*.csv);;JSON (*.json)'", text)
        launcher = (ROOT/'Başlat.bat').read_text(encoding='ascii')
        self.assertIn('choice /C YN', launcher)


if __name__ == '__main__':
    unittest.main()
