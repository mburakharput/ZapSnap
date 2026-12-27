"""Stage-5 Qt integration and launcher contract checks."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


class QtStage5ContractTests(unittest.TestCase):
    def test_launcher_starts_qt_entrypoint(self):
        code = (ROOT / 'Baslat.bat').read_text(encoding='ascii')
        self.assertIn('zapsnap_qt.py', code)
        self.assertIn('requirements-qt.txt', code)
        self.assertIn('cd /d "%~dp0"', code)
        self.assertIn('if errorlevel 1 goto :failed', code)
        self.assertNotIn('legacy/zapsnap_app.py', code)

    def test_history_and_settings_are_integrated(self):
        code = (ROOT / 'src/ui/qt_app.py').read_text(encoding='utf-8')
        for piece in ('build_history_page()', 'refresh_history()', 'apply_display_preferences()',
                      'table_density', 'show_url_column', "'İşlem Geçmişi'"):
            self.assertIn(piece, code)


if __name__ == '__main__':
    unittest.main()
