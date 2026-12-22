"""Synthetic, read-only Enigma2 bouquet-index compatibility tests."""
import io
import tarfile
import tempfile
import unittest
from pathlib import Path
from src.devices.dreamstar_import import inspect_backup, parse_lamedb
from src.devices.zapsnap_device_report import inspect_channel_source, format_report

LAMEDB = (b'eDVB services /4/\ntransponders\n01a40000:0001:0002\n'
          b's 12345000:27500000:1:3:420:0:0:1:0\n/\nend\nservices\n'
          b'00ab:01a40000:0001:0002:2:7:0:0:0:0\nRadio\np:Provider\nend\n')
REF = b'#NAME Radio favorites\n#SERVICE 1:0:2:ab:1:2:01a40000:0:0:0:\n'
INDEX = (b'#NAME User - bouquets (Radio)\n'
         b'#SERVICE 1:7:1:0:0:0:0:0:0:0:FROM BOUQUET "userbouquet.favs.radio" ORDER BY bouquet\n')


def make_tar(files):
    memory = io.BytesIO()
    with tarfile.open(fileobj=memory, mode='w') as tar:
        for name, body in files.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(body)
            tar.addfile(entry, io.BytesIO(body))
    return memory.getvalue()


class BouquetIndexes(unittest.TestCase):
    def inspect(self, files):
        with tempfile.TemporaryDirectory() as d:
            source = Path(d) / 'backup.tar'
            original = make_tar({'enigma_db/lamedb': LAMEDB, **files})
            source.write_bytes(original)
            rows, details = inspect_backup(source)
            report = inspect_channel_source(source)
            self.assertEqual(source.read_bytes(), original)
            return rows, details, report

    def test_indexed_bouquet_positive_and_report(self):
        rows, details, report = self.inspect({
            'enigma_db/bouquets.radio': INDEX,
            'enigma_db/userbouquet.favs.radio': REF,
        })
        self.assertEqual(rows[0]['attrs']['favorite_state'], 'yes')
        self.assertTrue(details['bouquet_index_present'])
        self.assertEqual(details['bouquet_indexed_count'], 1)
        self.assertEqual(details['bouquets'][0]['listed_in_index'], True)
        self.assertTrue(report['supported'], report)
        self.assertEqual(report['enigma2']['matched_favorite_count'], 1)
        self.assertIn('Bouquet dizini: VAR', format_report(report))
        self.assertNotIn('Radio favorites', format_report(report))

    def test_missing_index_target_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'backup.tar'
            path.write_bytes(make_tar({'enigma_db/lamedb': LAMEDB, 'enigma_db/bouquets.radio': INDEX}))
            with self.assertRaises(ValueError):
                inspect_backup(path)
            self.assertFalse(inspect_channel_source(path)['supported'])

    def test_bogus_reference_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'backup.tar'
            path.write_bytes(make_tar({'enigma_db/lamedb': LAMEDB,
                                       'enigma_db/bouquets.radio': INDEX.replace(b'userbouquet.favs.radio', b'../../evil')}))
            with self.assertRaises(ValueError):
                inspect_backup(path)

    def test_missing_index_keeps_positive_but_warns(self):
        rows, details, report = self.inspect({'enigma_db/userbouquet.favs.radio': REF})
        self.assertEqual(rows[0]['attrs']['favorite_state'], 'yes')
        self.assertFalse(details['bouquet_index_present'])
        self.assertTrue(any('Bouquet dizini bulunamadı' in w for w in report['warnings']))

    def test_lamedb_rejects_trailing_records_and_long_lines(self):
        with self.assertRaises(ValueError):
            parse_lamedb(LAMEDB + b'unexpected\n')
        with self.assertRaises(ValueError):
            parse_lamedb(LAMEDB.replace(b'Radio', b'R' * 8193))

    def test_bouquet_reference_missing_fields_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'backup.tar'
            path.write_bytes(make_tar({'enigma_db/lamedb': LAMEDB,
                                       'enigma_db/userbouquet.favs.radio': b'#SERVICE 1:0:2:ab:1:2:01a40000\n'}))
            with self.assertRaises(ValueError):
                inspect_backup(path)


if __name__ == '__main__':
    unittest.main()
