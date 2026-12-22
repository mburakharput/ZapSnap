import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from src.ui.zapsnap_ui_settings import DEFAULT, normalize, read, write
from src.ui.zapsnap_workspace import sidebar_entries

class UiSettingsTests(unittest.TestCase):
    def test_defaults_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/'fresh'/'ui_preferences.json'
            self.assertEqual(read(path), normalize(DEFAULT))
            write(path, {'theme':'dark','pane_widths':[240,390], 'empty_favorites':['Çocuklar','Spor']})
            self.assertEqual(read(path)['empty_favorites'], ['Çocuklar','Spor'])
            self.assertEqual(read(path)['theme'], 'dark')

    def test_invalid_settings_do_not_overwrite_previous(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'settings.json'
            write(path, DEFAULT)
            before=path.read_bytes()
            for payload in ({'theme':'bogus'}, {'pane_widths':[0,800]},
                            {'empty_favorites':['Spor','spor']}, {'empty_favorites':['../unsafe']}):
                with self.assertRaises(ValueError):write(path,payload)
                self.assertEqual(path.read_bytes(),before)

    def test_corrupt_settings_are_preserved(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'settings.json'
            path.write_text('{bad',encoding='utf-8')
            with self.assertRaises(json.JSONDecodeError):read(path)
            self.assertEqual(path.read_text(encoding='utf-8'),'{bad')

    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            target=Path(root)/'real.json';target.write_text('{}')
            link=Path(root)/'link.json'
            try:link.symlink_to(target)
            except OSError:self.skipTest('Symlink unsupported')
            with self.assertRaises(ValueError):read(link)
            with self.assertRaises(ValueError):write(link,DEFAULT)
            self.assertEqual(target.read_text(),'{}')

    def test_empty_favorites_visible_and_deduplicated(self):
        channel=SimpleNamespace(name='A',favorite=False,group='TV', attrs={'zapsnap-favorite-groups':'Spor'})
        entries=sidebar_entries([channel], ['TV'], ['Çocuklar','spor'])
        named=[(name,label) for kind,name,label in entries if kind=='named']
        self.assertEqual([name for name,_ in named], ['Spor','Çocuklar'])
        self.assertIn('(1)',named[0][1]);self.assertIn('(0)',named[1][1])

if __name__=='__main__':unittest.main()
