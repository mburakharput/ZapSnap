"""Brand migration regression: no previous product identity in packaged sources."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEXT_SUFFIXES = {'.py', '.md', '.ps1', '.spec', '.iss', '.yml', '.yaml', '.json', '.txt'}
LEGACY_PRODUCT_NAMES = ('Kanal' + '-i-zasyon', 'Kanal' + 'izasyon', 'kanal' + '_editor_v04', 'kanal-' + 'i-zasyon')


class BrandConsistency(unittest.TestCase):
    def test_all_source_paths_and_text_use_zapsnap_identity(self):
        for path in ROOT.rglob('*'):
            if not path.is_file() or '__pycache__' in path.parts or path.name == 'Turksat_42E_Tum_Kayitlar_v03.json':
                continue
            with self.subTest(file=str(path.relative_to(ROOT))):
                self.assertFalse(any(x.casefold() in str(path.relative_to(ROOT)).casefold() for x in LEGACY_PRODUCT_NAMES))
                if path.suffix.lower() in TEXT_SUFFIXES:
                    content = path.read_text(encoding='utf-8')
                    self.assertFalse(any(x.casefold() in content.casefold() for x in LEGACY_PRODUCT_NAMES))

    def test_entry_points_and_release_identity(self):
        self.assertTrue((ROOT / 'legacy/zapsnap_app.py').is_file())
        self.assertTrue((ROOT / 'legacy/zapsnap_legacy_v04.py').is_file())
        config = json.loads((ROOT / 'release-config.json').read_text(encoding='utf-8'))
        self.assertEqual(config['asset_prefix'], 'ZapSnap')
        self.assertEqual(config['tag_prefix'], 'ZapSnap-v')
        self.assertEqual(json.loads((ROOT / 'windows-build.json').read_text())['executable'], 'ZapSnap.exe')
        ci = (ROOT / '.github/workflows/windows.yml').read_text(encoding='utf-8')
        self.assertIn('ZapSnap-windows-candidate', ci)
        self.assertIn('ZapSnap-0.5.10-Setup-x64.exe', ci)


if __name__ == '__main__':
    unittest.main()
