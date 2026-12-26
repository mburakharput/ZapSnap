"""Contract tests for non-destructive, opt-in frequency updates."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from src.satellites.catalog import (SCHEMA, CatalogError, compare_catalog,
    fetch_snapshot, install_snapshot, load_cached, parse_snapshot, validate_feed_url, catalog_statistics)


def payload(frequency='11747'):
    return json.dumps({
        'schema': SCHEMA,
        'generated_at': '2025-12-01T12:00:00Z',
        'source': 'Test fixture / example only',
        'records': [{'name': 'Demo TV', 'satellite': 'DemoSat',
                     'frequency_mhz': frequency, 'polarization': 'H',
                     'symbol_rate': 27500}]
    }, ensure_ascii=False).encode('utf-8')


class SatelliteCatalogTests(unittest.TestCase):
    def test_accepts_valid_snapshot(self):
        row = parse_snapshot(payload()).records[0]
        self.assertEqual(row['frequency_mhz'], '11747')
        self.assertEqual(row['polarization'], 'H')

    def test_rejects_incomplete_or_malicious_data(self):
        for data in (b'', b'{}', b'[]', payload('oops'),
                     payload('Infinity'), payload('0'), b'[' + b' ' * (33 * 1024 * 1024)):
            with self.subTest(data=data[:40]), self.assertRaises(CatalogError):
                parse_snapshot(data)

    def test_atomic_cache_keeps_last_valid_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'data' / 'catalog.json'
            install_snapshot(payload(), path)
            self.assertEqual(len(load_cached(path).records), 1)
            with self.assertRaises(CatalogError):
                install_snapshot(b'{"records":[]}', path)
            self.assertEqual(path.read_bytes(), payload())

    def test_urls_have_explicit_trust_boundary(self):
        good = 'https://raw.githubusercontent.com/mburakharput/uygulama-guncellemeleri/main/catalog.json'
        self.assertEqual(validate_feed_url(good), good)
        for bad in ('http://raw.githubusercontent.com/mburakharput/repo/main/a.json',
                    'https://evil.example/catalog.json',
                    'https://raw.githubusercontent.com.evil.example/x.json',
                    'https://raw.githubusercontent.com/other/repo/main/catalog.json',
                    'https://raw.githubusercontent.com/mburakharput/repo/main/b.exe'):
            with self.subTest(url=bad), self.assertRaises(CatalogError):
                validate_feed_url(bad)

    def test_fetch_checks_snapshot_before_return(self):
        class MockResponse:
            def __enter__(self): return self
            def __exit__(self, *_): pass
            def read(self, *_): return payload()
        raw = fetch_snapshot('https://raw.githubusercontent.com/mburakharput/a/main/f.json',
                             opener=lambda *a, **kw: MockResponse())
        self.assertEqual(raw, payload())

    def test_comparison_is_view_only_and_skips_ambiguous_matches(self):
        channels = [SimpleNamespace(name='Demo TV', attrs={
            'frequency_mhz': '11700', 'satellite': 'DemoSat'})]
        original = dict(channels[0].attrs)
        rows = list(parse_snapshot(payload()).records)
        result = compare_catalog(channels, rows)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]['new'], '11747')
        self.assertEqual(channels[0].attrs, original)
        self.assertEqual(compare_catalog(channels, rows + rows), [])


if __name__ == '__main__':
    unittest.main()

class SatelliteCSVTests(unittest.TestCase):
    def test_csv_cells_are_formula_safe(self):
        from src.satellites.catalog import export_csv
        records = [dict(name='=2+2', satellite='DemoSat', frequency_mhz='11747')]
        self.assertIn("'=2+2", export_csv(records))


class MultiSatelliteComparisonTests(unittest.TestCase):
    def test_statistics_count_unique_transponders_and_satellites(self):
        records = [dict(name='A', satellite='Hotbird 13E', frequency_mhz='11034',
                        polarization='V', symbol_rate='27500'),
                   dict(name='B', satellite='Hotbird 13E', frequency_mhz='11034.0',
                        polarization='V', symbol_rate='27500'),
                   dict(name='C', satellite='Astra 19E', frequency_mhz='11034',
                        polarization='H', symbol_rate='22000')]
        counts = catalog_statistics(records)
        self.assertEqual((counts['channels'], counts['satellites'], counts['transponders']), (3, 2, 2))
        self.assertEqual(counts['per_satellite']['Hotbird 13E'], 2)

    def test_name_match_requires_satellite_identity(self):
        channel = SimpleNamespace(name='News', attrs={'frequency_mhz': '11000'})
        rows = [dict(name='News', satellite='Astra', frequency_mhz='11100')]
        self.assertEqual(compare_catalog([channel], rows), [])

    def test_numerically_equivalent_frequencies_are_not_reported(self):
        channel = SimpleNamespace(name='News', attrs={'satellite': 'Astra',
                                   'frequency_mhz': '11747.0'})
        rows = [dict(name='News', satellite='Astra', frequency_mhz='11747')]
        self.assertEqual(compare_catalog([channel], rows), [])

    def test_conflicting_service_ids_and_polarisation_prevent_false_match(self):
        channel = SimpleNamespace(name='News', attrs={'satellite': 'Astra',
                       'frequency_mhz': '11000', 'sid': '45', 'polarization': 'H'})
        rows = [dict(name='News', satellite='Astra', frequency_mhz='11100',
                     sid='46', polarization='H')]
        self.assertEqual(compare_catalog([channel], rows), [])
        rows[0]['sid'] = '45'
        rows[0]['polarization'] = 'V'
        self.assertEqual(compare_catalog([channel], rows), [])
        rows[0]['polarization'] = 'H'
        self.assertEqual(len(compare_catalog([channel], rows)), 1)

    def test_ambiguous_service_candidates_are_skipped(self):
        channel = SimpleNamespace(name='News', attrs={'satellite': 'Astra',
                                  'frequency_mhz': '11000'})
        rows = [dict(name='News', satellite='Astra', frequency_mhz=str(11100 + x)) for x in range(2)]
        self.assertEqual(compare_catalog([channel], rows), [])
