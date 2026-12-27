import tempfile
import unittest
from pathlib import Path
from src.devices.zapsnap_device_readers import Reader, select_reader, run_reader
from src.devices.zapsnap_device_report import inspect_channel_source, format_report, safe_preview_name


class ReaderRegistryTests(unittest.TestCase):
    def test_exact_schema_routes_once(self):
        readers = [Reader('a', 'A', lambda e: e == 'a', lambda p: [p]),
                   Reader('b', 'B', lambda e: e == 'b', lambda p: [p])]
        self.assertEqual(run_reader(readers, 'b', 42), ([42], 'B'))

    def test_unknown_and_ambiguous_fail_closed(self):
        same = lambda _: True
        with self.assertRaises(ValueError): select_reader([], {})
        with self.assertRaises(ValueError): select_reader([Reader('a','A',same,lambda p:p),
                                                         Reader('b','B',same,lambda p:p)], {})

    def test_write_capability_not_routed(self):
        with self.assertRaises(ValueError):
            select_reader([Reader('x','X',lambda _:True,lambda p:p,read_only=False)], {})

    def test_source_m3u_preview_opt_in_and_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'channels.m3u'
            source = '#EXTM3U\n#EXTINF:-1,Çocuk TV\nhttps://secret.example/live\n'
            path.write_text(source, encoding='utf-8')
            default = inspect_channel_source(path)
            preview = inspect_channel_source(path, include_preview=True)
            self.assertTrue(preview['supported'])
            self.assertNotIn('preview_names', default)
            self.assertEqual(preview['preview_names'], ['Çocuk TV'])
            self.assertNotIn('Çocuk TV', format_report(preview))
            self.assertIn('Çocuk TV', format_report(preview, show_preview=True))
            self.assertNotIn('secret.example', format_report(preview, show_preview=True))
            self.assertEqual(path.read_text(encoding='utf-8'), source)

    def test_preview_removes_controls_and_caps_length(self):
        out = safe_preview_name('A\u202e\n' + 'X' * 100)
        self.assertNotIn('\u202e', out)
        self.assertNotIn('\n', out)
        self.assertLessEqual(len(out), 81)

    def test_invalid_file_has_no_preview(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'unknown.bin'
            path.write_bytes(b'\x00\x01garbage')
            report = inspect_channel_source(path, include_preview=True)
            self.assertFalse(report['supported'])
            self.assertNotIn('preview_names', report)

    def test_ui_link(self):
        src = (Path(__file__).resolve().parents[2] / 'legacy/zapsnap_app.py').read_text(encoding='utf-8')
        self.assertIn('Dosya Kanal Önizlemesi…', src)
        self.assertIn('def preview_device_channels(self):', src)


if __name__ == '__main__': unittest.main()

class RegistryImportIntegrationTests(unittest.TestCase):
    def test_sqlite_unknown_schema_refused_without_modification(self):
        import sqlite3
        from src.devices.device_import import load_device_file
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'unknown.db'
            db = sqlite3.connect(path)
            try:
                db.execute('CREATE TABLE unrelated (id INTEGER)')
                db.commit()
            finally:
                db.close()
            original = path.read_bytes()
            with self.assertRaisesRegex(ValueError, 'doğrulanmış okuyucu'):
                load_device_file(path)
            self.assertEqual(original, path.read_bytes())

    def test_xml_unknown_version_rejected(self):
        from src.devices.device_import import load_device_file
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'sdb.xml'
            path.write_bytes(b'<SdbRoot><SdbXml><FormateVer>9.9.9</FormateVer></SdbXml></SdbRoot>')
            with self.assertRaisesRegex(ValueError, 'doğrulanmış okuyucu'):
                load_device_file(path)

    def test_sharp_csv_routes_to_existing_parser(self):
        from src.devices.device_import import load_device_file
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'channels.csv'
            path.write_text('Channel Number,Channel Name,Service Type\n1,Sample Channel,DTV\n',encoding='utf-8')
            rows, family = load_device_file(path)
            self.assertEqual(family, 'Sharp/Hisense CSV')
            self.assertEqual(rows[0]['name'], 'Sample Channel')
            self.assertFalse(rows[0]['attrs']['device_export_supported'])
