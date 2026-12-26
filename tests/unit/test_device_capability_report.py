import csv
import io
import unittest
from src.devices.capability_report import filtered_capability_rows, device_report_csv
from src.devices.zapsnap_device_matrix import CAPABILITIES

class DeviceReportTests(unittest.TestCase):
    def test_empty_shows_all(self):
        self.assertEqual(filtered_capability_rows(), CAPABILITIES)
    def test_brand_and_schema_keywords(self):
        r = filtered_capability_rows('Philips 125')
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0].family, 'Philips')
    def test_readable_filter(self):
        r = filtered_capability_rows(readable_only=True)
        self.assertTrue(r)
        self.assertTrue(all(x.read_supported for x in r))
        self.assertLess(len(r), len(CAPABILITIES))
    def test_csv_contract(self):
        r = filtered_capability_rows('panasonic')
        output = list(csv.reader(io.StringIO(device_report_csv(r))))
        self.assertEqual(len(output), 2)
        self.assertEqual(output[1][0], 'Panasonic')
        self.assertEqual(output[1][2], 'Evet')
        self.assertEqual(output[1][3], 'Hayır')
    def test_formula_cells_are_escaped(self):
        from src.devices.zapsnap_device_matrix import Capability
        value = device_report_csv((Capability('=HYPERLINK("x")','a',True,False,'n'),))
        self.assertEqual(next(csv.reader(io.StringIO(value.splitlines()[1])))[0][0], "'")
    def test_readonly_matrix(self):
        self.assertTrue(all(not c.write_supported for c in CAPABILITIES))

    def test_matrix_includes_support_table_families(self):
        from pathlib import Path
        doc = (Path(__file__).resolve().parents[2] / 'docs' / 'CIHAZ-DESTEK-TABLOSU.md').read_text(encoding='utf-8')
        table_families = {
            line.split('|')[1].strip()
            for line in doc.splitlines()
            if line.startswith('|') and not line.startswith('|---') and not line.startswith('| Aile |')
        }
        matrix_families = {c.family for c in CAPABILITIES}
        self.assertEqual(table_families, matrix_families)

if __name__ == '__main__':
    unittest.main()
