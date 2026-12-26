import tempfile
import unittest
from pathlib import Path
from src.satellites.transponders import parse_transponders, install_transponders, CatalogError

XML = b'<satellites><sat name="Example" position="420"><transponder frequency="12000000" symbol_rate="27500000" polarization="0" system="1" fec_inner="3" modulation="2" is_id="5"/></sat></satellites>'

class TransponderTests(unittest.TestCase):
    def test_values_preserve_multistream(self):
        result = parse_transponders(XML)
        row, = result.rows
        self.assertEqual((row.position, row.frequency_khz, row.symbol_rate, row.polarization, row.system), (420, 12000000, 27500000, 'H', 'DVB-S2'))
        self.assertIn(('is_id', '5'), row.attributes)
        self.assertEqual(len(result.checksum), 64)

    def test_reject_invalid(self):
        for raw in (b'<satellites/>', b'<!DOCTYPE satellites [<!ENTITY x "test">]>'+XML,
                    XML.replace(b'polarization="0"', b'polarization="8"'),
                    XML.replace(b'12000000', b'0'), XML.replace(b'<satellites>', b'<other>')):
            with self.subTest(raw=raw), self.assertRaises(CatalogError):
                parse_transponders(raw)

    def test_invalid_update_keeps_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)/'catalog.xml'
            install_transponders(XML, dest)
            with self.assertRaises(CatalogError):
                install_transponders(b'<invalid/>', dest)
            self.assertEqual(dest.read_bytes(), XML)
