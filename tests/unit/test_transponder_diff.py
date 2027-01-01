"""Unit tests for transponder change tracking and cross-source comparison."""
import csv
import io
import unittest

from src.satellites.diff import compare_sources, diff_transponders, export_diff_csv
from src.satellites.transponders import Transponder, TransponderCatalog


def _tp(sat, pos, freq, rate, pol='H', system='DVB-S2', fec='3', mod='2'):
    return Transponder(sat, pos, freq, rate, pol, system, fec, mod, ())


class TransponderDiffTests(unittest.TestCase):
    def test_added_removed_changed_and_unchanged(self):
        old = TransponderCatalog((
            _tp('42.0E Turksat Ku-band', 420, 11794000, 27500000, 'H', 'DVB-S', '3', '1'),
            _tp('42.0E Turksat Ku-band', 420, 11900000, 30000000, 'V', 'DVB-S2', '2', '2'),
            _tp('42.0E Turksat Ku-band', 420, 12000000, 27500000, 'H', 'DVB-S', '3', '1'),
        ), checksum='old', source='openpli')
        new = TransponderCatalog((
            _tp('42.0E Turksat Ku-band', 420, 11794000, 27500000, 'H', 'DVB-S', '3', '1'),
            _tp('42.0E Turksat Ku-band', 420, 11900000, 30000000, 'V', 'DVB-S2', '4', '2'),
            _tp('42.0E Turksat Ku-band', 420, 12100000, 27500000, 'V', 'DVB-S2', '3', '2'),
        ), checksum='new', source='oe-alliance')

        diff = compare_sources(old, new)
        self.assertTrue(diff.has_changes)
        self.assertEqual(diff.unchanged_count, 1)
        self.assertEqual([r.frequency_khz for r in diff.added], [12100000])
        self.assertEqual([r.frequency_khz for r in diff.removed], [12000000])
        self.assertEqual(len(diff.changed), 1)
        self.assertEqual(diff.changed[0].changed_fields, ('fec_code',))

        rows = list(csv.reader(io.StringIO(export_diff_csv(diff))))
        self.assertEqual(len(rows), 4)
        self.assertEqual({r[0] for r in rows[1:]}, {'added', 'removed', 'changed'})

    def test_identical_catalogs_report_no_changes(self):
        cat = TransponderCatalog((_tp('42.0E Turksat', 420, 11794000, 27500000),), checksum='a', source='openpli')
        diff = diff_transponders(cat, cat)
        self.assertFalse(diff.has_changes)
        self.assertEqual(diff.unchanged_count, 1)


if __name__ == '__main__':
    unittest.main()
