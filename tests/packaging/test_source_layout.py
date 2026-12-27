"""Canonical Qt entry point, optional legacy UI and separate regression tools."""
import ast
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class SourceLayoutTests(unittest.TestCase):
    def test_root_exposes_only_current_entry_and_build_commands(self):
        self.assertEqual(sorted(p.name for p in ROOT.glob('*.py')), ['zapsnap_qt.py'])
        self.assertEqual(sorted(p.name for p in ROOT.iterdir()
                                if p.is_file() and p.suffix.lower() in ('.bat', '.ps1')),
                         ['Baslat.bat', 'build-windows.ps1'])
        self.assertEqual(json.loads((ROOT / 'windows-build.json').read_text())['executable'],
                         'ZapSnap.exe')

    def test_legacy_and_regression_sources_are_preserved(self):
        paths = ('legacy/zapsnap_app.py', 'legacy/zapsnap_legacy_v04.py',
                 'scripts/regression/zapsnap_real_fixture_regression.py',
                 'scripts/regression/zapsnap_world_catalog_regression.py')
        for path in paths:
            ast.parse((ROOT / path).read_text(encoding='utf-8'))
        self.assertTrue((ROOT / 'scripts/regression/real-device-regression.bat').is_file())
        self.assertTrue((ROOT / 'packaging/ZapSnap.spec').is_file())

    def test_regression_tools_resolve_pinned_data_from_project_root(self):
        from scripts.regression import zapsnap_real_fixture_regression as device
        from scripts.regression import zapsnap_world_catalog_regression as world
        self.assertEqual(device.MANIFEST, ROOT / 'data' / 'real-device-regression.json')
        self.assertEqual(world.MANIFEST, ROOT / 'data' / 'world-transponder-regression.json')
        self.assertTrue(device.MANIFEST.is_file())
        self.assertTrue(world.MANIFEST.is_file())

    def test_project_guide_consolidates_documentation(self):
        guide_path = ROOT / 'docs/PROJE-REHBERI.md'
        guide = guide_path.read_text(encoding='utf-8')
        for old in ('CLASSIFICATION.md', 'DESTEKLENEN-BICIMLER.md', 'DURUM.md', 'RELEASE.md'):
            self.assertFalse((ROOT / old).exists(), old)
        anchors = set(re.findall(r'<a name="([^"]+)"></a>', guide))
        self.assertEqual(anchors, {'guncel-durum', 'cihaz-bicimleri', 'kanal-siniflandirma', 'yayin-ve-paketleme'})
        for path in (ROOT / 'README.md', ROOT / 'README.en.md', guide_path):
            content = path.read_text(encoding='utf-8')
            for target in re.findall(r'\]\(([^)]+)\)', content):
                if target.startswith('#') and path == guide_path:
                    self.assertIn(target[1:], anchors)
                elif target.startswith('docs/PROJE-REHBERI.md#'):
                    self.assertIn(target.split('#', 1)[1], anchors)
                elif path == guide_path and not target.startswith(('https://', 'http://', '#')):
                    self.assertTrue((guide_path.parent / target.split('#', 1)[0]).is_file(), target)
            if path != guide_path:
                for anchor in anchors:
                    self.assertIn('docs/PROJE-REHBERI.md#' + anchor, content)

    def test_default_qt_build_does_not_collect_legacy_package(self):
        builder = (ROOT / 'packaging/build_windows.py').read_text(encoding='utf-8')
        self.assertIn("default='qt'", builder)
        self.assertIn("entry = ROOT / 'zapsnap_qt.py'", builder)
        self.assertIn("entry = ROOT / 'legacy/zapsnap_app.py'", builder)
        self.assertIn("'--collect-submodules', 'src'", builder)
        self.assertNotIn("'--collect-submodules', 'legacy'", builder)


if __name__ == '__main__':
    unittest.main()
