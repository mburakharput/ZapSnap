"""Unit tests for the read-only DVBViewer INI importer."""
import tempfile
import unittest
from pathlib import Path

from src.devices.device_import import load_device_file
from src.devices.dvbviewer_ini import matches, read_ini
from src.devices.zapsnap_device_report import inspect_channel_source

SAMPLE = """[Channel0]
TunerType=2
Root=TestRoot
Category=MUX1
Name=Ornek TV
OrbitalPos=0
NetworkID=8808
StreamID=1
SID=100
VPID=101
APID=102
Encrypted=24
LCN=5
Frequency=522000

[Channel1]
TunerType=2
Name=Ornek Radyo
SID=200
VPID=0
APID=202
Encrypted=1
Frequency=530000
"""


class DvbViewerIniTests(unittest.TestCase):
    def test_matches_header_not_generic_ini(self):
        self.assertTrue(matches(SAMPLE))
        self.assertTrue(matches(SAMPLE.encode('utf-8-sig')))
        self.assertFalse(matches('[General]\nKey=Value\n'))
        self.assertFalse(matches('[{"name":"x"}]'))

    def test_read_tv_radio_lcn_and_encryption_flags(self):
        rows = read_ini(SAMPLE)
        self.assertEqual(len(rows), 2)
        tv, radio = rows
        self.assertEqual(tv['name'], 'Ornek TV')
        self.assertEqual(tv['attrs']['device_program_number'], 5)
        self.assertEqual(tv['attrs']['lcn'], 5)
        self.assertEqual(tv['attrs']['frequency_mhz'], 522.0)
        self.assertEqual(tv['attrs']['service_type'], 1)
        self.assertEqual(tv['attrs']['encryption'], 'FTA')
        self.assertEqual(radio['attrs']['service_type'], 2)
        self.assertEqual(radio['attrs']['device_program_number'], 2)
        self.assertEqual(radio['attrs']['encryption'], 'scrambled')

    def test_invalid_section_or_tuner_rejected(self):
        with self.assertRaises(ValueError):
            read_ini('[Other0]\nTunerType=2\nFrequency=522000\nSID=1\n')
        with self.assertRaises(ValueError):
            read_ini('[Channel0]\nTunerType=9\nFrequency=522000\nSID=1\n')

    def test_detect_and_inspect_readonly(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'channels.ini'
            p.write_text(SAMPLE, encoding='utf-8')
            rows, family = load_device_file(p)
            self.assertEqual(family, 'DVBViewer INI')
            self.assertEqual(len(rows), 2)
            report = inspect_channel_source(p)
            self.assertTrue(report['supported'])
            self.assertEqual(report['family'], 'DVBViewer INI')
            self.assertEqual(report['schema_version'], 'INI DVB-T')
            self.assertEqual(report['channel_count'], 2)


if __name__ == '__main__':
    unittest.main()
