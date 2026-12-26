"""Safe version recognition, explicit unsupported status and privacy isolation."""
import tempfile
import unittest
from pathlib import Path

from src.devices.dreamstar_import import parse_lamedb
from src.devices.zapsnap_device_report import inspect_channel_source, format_report
from src.devices.zapsnap_schema_probe import enigma_version, schema_evidence


class SchemaVersionDiagnosticTests(unittest.TestCase):
    def test_exact_v4_v5_header_not_extension_guess(self):
        self.assertEqual(enigma_version(b'eDVB services /4/\n'), '4')
        self.assertEqual(enigma_version(b'eDVB services /5/\n'), '5')
        for raw in (b'eDVB services /5/ extra\n', b' eDVB services /5/\n',
                    b'eDVB services /something/\n', b'eDVB services /123/\n'):
            self.assertIsNone(enigma_version(raw))

    def test_v5_header_without_services_is_not_supported(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root, 'lamedb5')
            original = b'eDVB services /5/\nt:00000001:0001:0001,s:11700000:27500000:0:3:130:2:0\n'
            p.write_bytes(original)
            result = inspect_channel_source(p)
            self.assertFalse(result['supported'])
            self.assertEqual(result['detected_kind'], 'lamedb')
            self.assertEqual(result['schema_version'], 'lamedb v5')
            self.assertEqual(result['diagnostic_code'], 'SCHEMA_NOT_VERIFIED')
            self.assertEqual(result['channel_count'], 0)
            self.assertFalse(result['device_export_supported'])
            self.assertIn('lamedb v5', format_report(result))
            self.assertNotIn('11700000', format_report(result))
            self.assertEqual(p.read_bytes(), original)
            with self.assertRaisesRegex(ValueError, 'v5'):
                parse_lamedb(original)

    def test_v4_supported_and_report_has_verified_code(self):
        raw = ('eDVB services /4/\ntransponders\n'
               'eeee0000:0001:0001\ns 11700000:27500000:0:3:130:2:0\n/\n'
               'end\nservices\n0001:eeee0000:0001:0001:1:0\nSecret TV\n'
               'p:private-provider\nend\n').encode()
        with tempfile.TemporaryDirectory() as root:
            p = Path(root, 'lamedb')
            p.write_bytes(raw)
            result = inspect_channel_source(p)
            self.assertTrue(result['supported'])
            self.assertEqual(result['schema_version'], 'lamedb v4')
            self.assertEqual(result['diagnostic_code'], 'VERIFIED_READ')
            self.assertNotIn('Secret TV', format_report(result))
            self.assertNotIn('private-provider', format_report(result))

    def test_unknown_schema_is_not_verified(self):
        self.assertFalse(schema_evidence(b'SQLite format 3\x00')['verified_reader'])
        with tempfile.TemporaryDirectory() as root:
            p = Path(root, 'mystery.bin')
            p.write_bytes(b'not-recognized\x00')
            result = inspect_channel_source(p)
            self.assertFalse(result['supported'])
            self.assertEqual(result['diagnostic_code'], 'SCHEMA_NOT_VERIFIED')

    def test_additional_header_hints_stay_unverified(self):
        cases = (
            (b'SATCODX103   rest', 'SatcoDX', 'SATCODX103'),
            (b'SATCODX105   rest', 'SatcoDX', 'SATCODX105'),
            (b'\x01\x00\x1e\x00rest', 'Philips', 'ChannelMap 30 ikili manifest'),
            (b'<?xml version="1.0"?><TLLDATA>', 'LG', 'GlobalClone XML'),
            (b'\xef\xbb\xbf<SdbRoot><SdbXml>', 'Sony', 'SdbXml'),
            (b'<MtkChannelList>', 'Philips', 'ChannelMap XML'),
        )
        for prefix, family, version in cases:
            with self.subTest(family=family, version=version):
                info = schema_evidence(prefix)
                self.assertEqual(info['family'], family)
                self.assertEqual(info['version'], version)
                self.assertFalse(info['verified_reader'])


if __name__ == '__main__':
    unittest.main()
