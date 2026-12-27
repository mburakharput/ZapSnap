"""Stage-5 Qt integration and launcher contract checks."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


class QtStage5ContractTests(unittest.TestCase):
    def test_launcher_starts_qt_entrypoint(self):
        code = (ROOT / 'Baslat.bat').read_text(encoding='ascii')
        self.assertIn('zapsnap_qt.py', code)
        self.assertIn('requirements.txt', code)
        self.assertIn('cd /d "%~dp0"', code)
        self.assertIn('if errorlevel 1 goto :failed', code)
        self.assertNotIn('legacy/zapsnap_app.py', code)

    def test_single_requirements_file(self):
        self.assertEqual(sorted(p.name for p in ROOT.glob('requirements*.txt')),
                         ['requirements.txt'])
        lines = (ROOT / 'requirements.txt').read_text(encoding='utf-8').splitlines()
        dependencies = [line.strip() for line in lines
                        if line.strip() and not line.lstrip().startswith('#')]
        self.assertCountEqual(dependencies, [
            'PySide6>=6.8,<7', 'PyNaCl==1.6.0',
            'tkinterdnd2==0.6.1', 'pyinstaller==6.22.3',
        ])

    def test_shared_dependency_install_contract(self):
        for path in ('Baslat.bat', 'build-windows.ps1', 'zapsnap_qt.py',
                     '.github/workflows/windows.yml', 'README.md', 'README.en.md'):
            with self.subTest(path=path):
                code = (ROOT / path).read_text(encoding='utf-8')
                self.assertIn('requirements.txt', code)
                self.assertNotRegex(code, r'requirements-[a-z]+\.txt')
        launcher = (ROOT / 'Baslat.bat').read_text(encoding='ascii')
        self.assertIn('import PySide6; import nacl', launcher)

    def test_history_and_settings_are_integrated(self):
        code = (ROOT / 'src/ui/qt_app.py').read_text(encoding='utf-8')
        for piece in ('build_history_page()', 'refresh_history()', 'apply_display_preferences()',
                      'table_density', 'show_url_column', "'İşlem Geçmişi'"):
            self.assertIn(piece, code)


if __name__ == '__main__':
    unittest.main()
