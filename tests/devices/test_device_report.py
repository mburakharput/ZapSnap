import hashlib
import tempfile
import unittest
from pathlib import Path
from src.devices.zapsnap_device_report import inspect_channel_source, format_report
from src.devices.dreamstar_import import parse_lamedb, MAX_LAMEDB


class DeviceReportTests(unittest.TestCase):
    def test_valid_m3u_is_not_device_export(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'kanallar.m3u'
            data = b'#EXTM3U\n#EXTINF:-1,Ornek\nhttps://example.org/stream\n'
            p.write_bytes(data)
            report = inspect_channel_source(p)
            self.assertTrue(report['supported'])
            self.assertEqual(report['channel_count'], 1)
            self.assertFalse(report['device_export_supported'])
            self.assertEqual(report['sha256'], hashlib.sha256(data).hexdigest())
            self.assertEqual(p.read_bytes(), data)
            self.assertIn('DESTEKLENMİYOR', format_report(report))
            self.assertNotIn('https://example.org/stream', format_report(report))

    def test_broken_zip_yields_unsupported_not_crash(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'broken.zip'
            p.write_bytes(b'PK\x03\x04broken')
            report = inspect_channel_source(p)
            self.assertFalse(report['supported'])
            self.assertEqual(report['detected_kind'], 'device')
            self.assertIn('doğrulanamadı', report['error'])

    def test_unknown_binary_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'device.scm'
            raw = b'\0\x01\x02unknown binary'
            p.write_bytes(raw)
            report = inspect_channel_source(p)
            self.assertFalse(report['supported'])
            self.assertEqual(p.read_bytes(), raw)

    def test_symlink_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'target.m3u'
            p.write_text('#EXTM3U')
            link = Path(directory) / 'link.m3u'
            try: link.symlink_to(p)
            except (OSError, NotImplementedError): self.skipTest('Symlink oluşturulamıyor')
            with self.assertRaises(ValueError): inspect_channel_source(link)

    def test_oversize_rejected_without_full_read(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'huge.bin'
            with p.open('wb') as f: f.truncate(64*1024*1024+1)
            with self.assertRaises(ValueError): inspect_channel_source(p)

    def test_truncated_lamedb_transponder_fails_closed(self):
        raw = b'eDVB services /4/\ntransponders\n00000001:0001:0001\n'
        with self.assertRaises(ValueError): parse_lamedb(raw)

    def test_truncated_lamedb_service_fails_closed(self):
        raw = b'eDVB services /4/\ntransponders\nend\nservices\n0001:00000001:0001:0001:1:0\n'
        with self.assertRaises(ValueError): parse_lamedb(raw)

    def test_lamedb_size_limit(self):
        with self.assertRaises(ValueError): parse_lamedb(b' ' * (MAX_LAMEDB+1))

    def test_ui_integration(self):
        source = (Path(__file__).resolve().parents[2] / 'legacy/zapsnap_app.py').read_text(encoding='utf8')
        self.assertIn('Dosya Uyumluluğunu İncele…',source)
        self.assertIn('def inspect_device_compatibility(',source)
        self.assertIn('format_report(report)',source)


if __name__ == '__main__': unittest.main()

class CapabilityMatrixTests(unittest.TestCase):
    def test_matrix_does_not_promise_export(self):
        from src.devices.zapsnap_device_matrix import CAPABILITIES, matrix_text
        self.assertGreaterEqual(len(CAPABILITIES), 11)
        self.assertTrue(all(not item.write_supported for item in CAPABILITIES))
        self.assertTrue(next(x for x in CAPABILITIES if x.family == 'Panasonic').read_supported)
        self.assertFalse(next(x for x in CAPABILITIES if x.family == 'Panasonic').write_supported)
        self.assertTrue(next(x for x in CAPABILITIES if x.family == 'Philips').read_supported)
        self.assertFalse(next(x for x in CAPABILITIES if x.family == 'Philips').write_supported)
        self.assertIn('Cihaza geri yazma: TÜM BİÇİMLERDE KAPALI', matrix_text())

    def test_valid_lamedb_v4_report(self):
        content = ('eDVB services /4/\ntransponders\n'
                   'eeee0000:0001:0001\n'
                   's 11700000:27500000:0:3:130:2:0\n/\nend\nservices\n'
                   '0001:eeee0000:0001:0001:1:0\nDeneme TV\np:Ornek\nend\n')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'lamedb'
            path.write_text(content, encoding='utf8')
            report = inspect_channel_source(path)
            self.assertTrue(report['supported'], report)
            self.assertEqual(report['channel_count'], 1)
            self.assertEqual(report['family'], 'Enigma2 lamedb v4')
            self.assertFalse(report['device_export_supported'])
            self.assertEqual(path.read_text(), content)

    def test_matrix_ui_link(self):
        source = (Path(__file__).resolve().parents[2] / 'legacy/zapsnap_app.py').read_text(encoding='utf8')
        self.assertIn("('Cihaz Uyumluluk Matrisi',self.show_device_matrix)", source)
