"""Unit tests for the read-only Philips Repair XML importer."""
import tempfile
import unittest
from pathlib import Path

from src.devices.device_import import load_device_file
from src.devices.philips_repair_xml import looks_like_repair_xml, read_blob
from src.devices.zapsnap_device_report import inspect_channel_source

SAMPLE_CMAP = b"""<?xml version="1.0" encoding="utf-8"?>
<ChannelMap>
  <Channel>
    <Setup oldpresetnumber="1" presetnumber="1" name="Ornek Kablo TV"></Setup>
    <Broadcast medium="dvbc" frequency="410000" serviceID="10" ONID="100" TSID="20" modulation="256" symbolrate="6900000"></Broadcast>
  </Channel>
</ChannelMap>
"""

SAMPLE_ECSM = b"""<?xml version="1.0" encoding="utf-8"?>
<ECSM>
  <ChannelMap>
    <Channel>
      <Setup presetnumber="2" name="Rock&Roll TV"></Setup>
      <Broadcast medium="dvbs" satellitename="Astra 19.2E\r" frequency="11494" serviceID="20" ONID="1" TSID="1019" symbolrate="22000"></Broadcast>
    </Channel>
  </ChannelMap>
</ECSM>
"""


class PhilipsRepairXmlTests(unittest.TestCase):
    def test_channelmap_and_ecsm_with_bare_amp(self):
        self.assertTrue(looks_like_repair_xml(SAMPLE_CMAP))
        self.assertTrue(looks_like_repair_xml(SAMPLE_ECSM))
        rows_c = read_blob(SAMPLE_CMAP)
        self.assertEqual(len(rows_c), 1)
        self.assertEqual(rows_c[0]['attrs']['delivery_system'], 'DVB-C')
        self.assertEqual(rows_c[0]['attrs']['frequency_mhz'], 410.0)
        self.assertEqual(rows_c[0]['attrs']['symbol_rate'], 6900.0)

        rows_s = read_blob(SAMPLE_ECSM)
        self.assertEqual(len(rows_s), 1)
        self.assertEqual(rows_s[0]['name'], 'Rock&Roll TV')
        self.assertEqual(rows_s[0]['attrs']['delivery_system'], 'DVB-S')
        self.assertEqual(rows_s[0]['attrs']['orbital_position'], '19.2E')

    def test_rejects_dtd_entity(self):
        bad = b'<!DOCTYPE a [<!ENTITY e "x">]><ChannelMap><Channel><Setup presetnumber="1" name="&e;"/></Channel></ChannelMap>'
        self.assertFalse(looks_like_repair_xml(bad))
        with self.assertRaises(ValueError):
            read_blob(bad)

    def test_load_and_inspect_readonly(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'repair.xml'
            p.write_bytes(SAMPLE_ECSM)
            rows, family = load_device_file(p)
            self.assertEqual(family, 'Philips Repair XML')
            self.assertEqual(len(rows), 1)
            report = inspect_channel_source(p)
            self.assertTrue(report['supported'])
            self.assertEqual(report['schema_version'], 'Repair XML DVB-S')


if __name__ == '__main__':
    unittest.main()
