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


class WorldCatalogTests(unittest.TestCase):
    def test_source_metadata_and_digest_binding(self):
        from src.satellites.transponders import load_transponders, metadata_path
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'catalog.xml'
            parsed=install_transponders(XML,dest)
            self.assertEqual(parsed.source,'local')
            self.assertTrue(parsed.checked_at)
            self.assertEqual(load_transponders(dest),parsed)
            dest.write_bytes(XML.replace(b'Example',b'Changed'))
            self.assertEqual(load_transponders(dest).source,'unknown')
            metadata_path(dest).write_text('[]')
            self.assertEqual(load_transponders(dest).source,'unknown')

    def test_online_download_fixed_destination_and_rollback(self):
        import io
        from src.satellites.transponders import download_transponders, SOURCE
        first=b'<!-- File created on 2026-12-26T08:34:03 -->'+XML
        older=first.replace(b'2026-12-26',b'2026-12-25')
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'catalog.xml'
            def open_fixture(req,timeout):
                self.assertEqual(req.full_url,SOURCE)
                self.assertEqual(timeout,20)
                return io.BytesIO(first)
            result=download_transponders(dest,opener=open_fixture)
            self.assertEqual(result.source,'openpli')
            self.assertEqual(result.declared_date,'2026-12-26T08:34:03')
            with self.assertRaises(CatalogError):
                download_transponders(dest,opener=lambda *_args,**_kw:io.BytesIO(older))
            with self.assertRaises(CatalogError):
                download_transponders(dest,opener=lambda *_args,**_kw:io.BytesIO(XML))
            self.assertEqual(dest.read_bytes(),first)
            # An explicit local import need not be newer than the online cache.
            install_transponders(older,dest)
            self.assertEqual(dest.read_bytes(),older)

    def test_partial_online_catalog_rejected(self):
        from src.satellites.transponders import load_transponders
        first=XML.replace(b'</sat>',(b'<transponder frequency="12010000" symbol_rate="27500000" polarization="1"/>'*110)+b'</sat>')
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/'catalog.xml'
            install_transponders(first,dest,source='openpli')
            with self.assertRaises(CatalogError):
                install_transponders(XML,dest,source='openpli')
            self.assertEqual(load_transponders(dest).checksum,parse_transponders(first).checksum)

    def test_filter_and_preserve_csv_units_and_multistream(self):
        import csv
        import io
        from src.satellites.transponders import matching_rows, satellite_options, export_transponders_csv
        xml=XML.replace(b'</satellites>',b'<sat name="=Other" position="-130"><transponder frequency="11000000" symbol_rate="30000000" polarization="1" /></sat></satellites>')
        rows=parse_transponders(xml).rows
        self.assertEqual(satellite_options(rows),[('=Other',-130),('Example',420)])
        filtered=tuple(matching_rows(rows,satellite=('Example',420),system='DVB-S2',polarization='H',search='example 12000'))
        self.assertEqual(len(filtered),1)
        self.assertEqual(tuple(matching_rows(rows,system='DVB-S2',polarization='V')),())
        exported=list(csv.DictReader(io.StringIO(export_transponders_csv(rows))))
        self.assertEqual(exported[0]['frequency_khz'],'12000000')
        self.assertEqual(exported[0]['symbol_rate'],'27500000')
        self.assertIn('"is_id": "5"',exported[0]['xml_attributes_json'])
        self.assertEqual(exported[1]['satellite'],"'=Other")
        self.assertEqual(exported[1]['position_code'],'-130')

    def test_check_interval_and_missing_or_future_timestamp(self):
        from src.satellites.transponders import check_due, CHECK_INTERVAL
        self.assertTrue(check_due(None,100000))
        self.assertFalse(check_due(100000,100000+CHECK_INTERVAL-1))
        self.assertTrue(check_due(100000,100000+CHECK_INTERVAL))
        self.assertTrue(check_due(100001,100000))

    def test_untrusted_xml_date_and_attribute_limits(self):
        self.assertEqual(parse_transponders(b'<!-- File created on 2026-02-31T00:00:00 -->'+XML).declared_date,'')
        with self.assertRaises(CatalogError):
            parse_transponders(XML.replace(b'is_id="5"',b'is_id="'+b'X'*301+b'"'))

    def test_multi_source_oe_alliance_and_unknown_source_rejection(self):
        import io
        from src.satellites.transponders import SOURCES, download_transponders, load_transponders
        self.assertIn('openpli', SOURCES)
        self.assertIn('oe-alliance', SOURCES)
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'transponders.xml'
            seen = []
            def fake_open(req, timeout=20):
                seen.append(req.full_url)
                return io.BytesIO(XML)
            cat = download_transponders(dest, source='oe-alliance', opener=fake_open)
            self.assertEqual(seen, [SOURCES['oe-alliance']])
            self.assertEqual(cat.source, 'oe-alliance')
            self.assertEqual(load_transponders(dest).source, 'oe-alliance')
            with self.assertRaises(ValueError):
                download_transponders(dest, source='untrusted', opener=fake_open)

    def test_local_ini_transponder_import(self):
        from src.satellites.transponders import parse_transponders_ini
        raw = (
            "[SATTYPE]\n1=0420\n2=Turksat 4A (42.0E)\n\n"
            "[DVB]\n0=2\n1=10968,H,7916,56,DVB-S2,8PSK\n2=11747,V,27500,34,DVB-S\n"
        ).encode('utf-8')
        cat = parse_transponders_ini(raw)
        self.assertEqual(len(cat.rows), 2)
        self.assertEqual(cat.source, 'local')
        first, second = cat.rows
        self.assertEqual(first.position, 420)
        self.assertEqual(first.frequency_khz, 10968000)
        self.assertEqual(first.symbol_rate, 7916000)
        self.assertEqual(first.polarization, 'H')
        self.assertEqual(first.system, 'DVB-S2')
        self.assertEqual(first.fec_code, '4')
        self.assertEqual(first.modulation_code, '2')
        self.assertEqual(second.system, 'DVB-S')
        with self.assertRaises(CatalogError):
            parse_transponders_ini(b'[SATTYPE]\n1=0420\n[DVB]\n0=0\n')
