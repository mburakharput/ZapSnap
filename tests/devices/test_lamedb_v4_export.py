"""Round-trip tests for the experimental Enigma2 lamedb v4 exporter."""
import tempfile
import unittest
from pathlib import Path

from src.devices.dreamstar_import import export_lamedb_v4, parse_lamedb, write_lamedb_v4

SAMPLE = (
    'eDVB services /4/\n'
    'transponders\n'
    '01a40000:0001:002a\n'
    '\ts 11794000:27500000:0:3:420:2:0\n'
    '/\n'
    'end\n'
    'services\n'
    '0001:01a40000:0001:002a:1:0\n'
    'TRT 1 HD\n'
    'p:TURKSAT\n'
    '0002:01a40000:0001:002a:2:0\n'
    'TRT FM\n'
    'p:TURKSAT\n'
    'end\n'
).encode('utf-8')


class LamedbV4ExportTests(unittest.TestCase):
    def test_round_trip_preserves_order_names_and_rf(self):
        rows, tps = parse_lamedb(SAMPLE)
        exported = export_lamedb_v4(list(reversed(rows)))
        reparsed, reparsed_tps = parse_lamedb(exported)
        self.assertEqual([r['name'] for r in reparsed], ['TRT FM', 'TRT 1 HD'])
        self.assertEqual(tps, reparsed_tps)
        self.assertEqual(reparsed[0]['attrs']['service_type'], 2)
        self.assertEqual(reparsed[1]['attrs']['frequency_mhz'], 11794.0)

    def test_refuses_non_lamedb_or_overwrite(self):
        with self.assertRaises(ValueError):
            export_lamedb_v4([{'name': 'x', 'attrs': {'source_format': 'other'}}])
        rows, _ = parse_lamedb(SAMPLE)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'lamedb'
            write_lamedb_v4(target, rows)
            self.assertTrue(target.is_file())
            with self.assertRaises(ValueError):
                write_lamedb_v4(target, rows)


if __name__ == '__main__':
    unittest.main()
