import hashlib
import os
import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
from src.devices.device_import import load_device_file, safe_members, xml_root, memory_db

SOURCE_DIR=Path(__file__).resolve().parent


def _project_root(start):
    for candidate in (start, *start.parents):
        if (candidate / 'src').is_dir() and (candidate / 'packaging').is_dir():
            return candidate
    if start.name == 'github-hazirlik':
        return start.parent
    return start


ROOT=_project_root(SOURCE_DIR)
FIXTURES=ROOT/'format-research/upstream/source'

class DeviceImportTests(unittest.TestCase):
    def fixture(self,name):
        found=list(FIXTURES.rglob(name))
        if not found:
            message = f'Gerçek cihaz örneği eksik: {name}; python packaging/test_fixtures.py'
            if os.environ.get('ZAPSNAP_REQUIRE_DEVICE_FIXTURES') == '1':
                self.fail(message)
            self.skipTest(message)
        self.assertEqual(len(found), 1, 'Aynı adda birden çok gerçek cihaz örneği mevcut.')
        return found[0]

    def test_real_device_exports_and_source_immutability(self):
        cases={
          'Channel_list_T-KTMDEUC-1132.6.zip':(146,'Das Erste HD'),
          'Channel_list_T-KTSUDEUC-1007.1.zip':(1400,'HTV1'),
          'sat-astra28.tar':(869,'BBC One N West'),
          'GlobalClone00001.TLL':(1283,'RADIOS ESP'),
          'GlobalClone00002.TLL':(1826,'ORF eins HD'),
          'GlobalClone00003.TLL':(235,'ORF1 HD'),
          'GlobalClone00201.TLL':(3452,'SRF 1 HD'),
          'channel.db':(1659,'ORF eins HD'),
          'android_sdb-sat.xml':(1560,'ORF1 HD'),
          'android_sdb-cable.xml':(2854,'ORF1 HD'),
          'android_sdb-antenna.xml':(2470,'ORF1 HD'),
          'DVBS_CHANNEL_TABLE.csv':(1238,'Das Erste HD'),
          'DVBS_Program3.csv':(448,'Das Erste HD'),
          'DVBS_Program5.csv':(1127,'TV Mainfranken HD'),
          'channels.conf':(3141,'Das Erste HD')}
        for name,(count,first) in cases.items():
            with self.subTest(name=name):
                p=self.fixture(name);before=hashlib.sha256(p.read_bytes()).digest()
                rows,family=load_device_file(p)
                self.assertEqual(len(rows),count);self.assertEqual(rows[0]['name'],first)
                self.assertEqual(len(set(r['tvg_id'] for r in rows)),count)
                json.dumps(rows,ensure_ascii=False)
                self.assertEqual(hashlib.sha256(p.read_bytes()).digest(),before)

    def test_units_service_identity_and_favorites(self):
        rows,_=load_device_file(self.fixture('Channel_list_T-KTMDEUC-1132.6.zip'))
        r=rows[0]['attrs']
        self.assertEqual((r['frequency_mhz'],r['service_id'],r['transport_stream_id']),(330,11100,1051))
        rows,_=load_device_file(self.fixture('sat-astra28.tar'))
        self.assertEqual(rows[0]['attrs']['frequency_mhz'],10803)
        self.assertTrue(rows[0]['favorite'])
        rows,_=load_device_file(self.fixture('GlobalClone00002.TLL'))
        self.assertEqual(rows[0]['attrs']['frequency_mhz'],338)
        rows,_=load_device_file(self.fixture('DVBS_Program5.csv'))
        self.assertEqual(rows[0]['attrs']['polarization'],'H')

    def test_zip_traversal_and_duplicate_rejection(self):
        for name in ('../escape','/escape','C:/escape','a\\escape'):
            with self.subTest(name=name):
                buf=io.BytesIO()
                with zipfile.ZipFile(buf,'w') as z:z.writestr(name,'x')
                payload=buf.getvalue()
                if name=='a\\escape': payload=payload.replace(b'a/escape',b'a\\escape')
                with self.assertRaises(ValueError):safe_members(payload,'zip')

    def test_xml_entity_rejected_in_utf8_and_utf16(self):
        text='<!DOCTYPE a [<!ENTITY e "bad">]><TLLDATA>&e;</TLLDATA>'
        for encoding in ('utf-8','utf-16'):
            with self.assertRaises(ValueError):xml_root(text.encode(encoding))

    def test_sharp_csv_short_row_none_fields(self):
        from src.devices.device_import import sharp_csv
        text = 'Channel Name,Channel Number,Service Type,Free or Scramble\nOrnek TV,1\n'
        rows = sharp_csv(text)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['name'], 'Ornek TV')
        self.assertEqual(rows[0]['attrs']['device_program_number'], 1)
        self.assertEqual(rows[0]['attrs']['encryption'], 'unknown')

    def test_sqlite_query_only(self):
        with memory_db(self.fixture('channel.db').read_bytes()) as conn:
            with self.assertRaises(Exception):conn.execute('CREATE TABLE changed(x)')

    def test_extension_independent_and_roundtrip(self):
        from legacy.zapsnap_app import load_file, save_file, asdict
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            path=Path(folder)/'Türkçe boşluk liste.unknown'
            path.write_bytes(self.fixture('Channel_list_T-KTMDEUC-1132.6.zip').read_bytes())
            rows=load_file(path)
            for suffix in ('json','csv'):
                out=Path(folder)/('copy.'+suffix);save_file(out,rows)
                self.assertEqual([asdict(c) for c in load_file(out)],[asdict(c) for c in rows])

if __name__=='__main__':unittest.main()
