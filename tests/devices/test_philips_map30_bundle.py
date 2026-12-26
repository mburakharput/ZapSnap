import sqlite3
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path
from src.devices import philips_map30_bundle as m
from src.devices.philips_legacy_binary import modbus
from src.devices.device_import import load_device_file
from tests.devices.test_philips_binary import record,binary


def db(script):
    c=sqlite3.connect(':memory:')
    try:
        c.executescript(script)
        return c.serialize()
    finally:c.close()


def manifest(files,stale=False):
    data=m.MAGIC+bytes(14)+struct.pack('<I',5)+b'TEST\0'
    for k in (m.TV,m.LIST,m.CABLE_MAP,m.TERR_MAP,m.SAT_MAP):
        if k==m.SAT_MAP:
            folder=b'/s2channellib/\0';data+=struct.pack('<I',len(folder))+folder
        name=(k.split('/')[-1]+'\0').encode()
        crc=modbus(files[k])
        if stale and k==m.TV:crc=crc^1
        data+=struct.pack('<I',len(name))+name+struct.pack('<H',crc)
    return data


MAP='CREATE TABLE DigSrvTable(DbIndex INTEGER,Frequency INTEGER,OriginalNetworkId INTEGER,Tsid INTEGER,ServiceId INTEGER,ChannelName TEXT,PresetNumber INTEGER);'


def fixture(stale=False,wrong_id=False,wrong_favorite=False):
    # Synthetic layouts reuse the standalone profile test builder.
    files={m.CABLE:binary(record()),m.SAT:binary(record(True,identifier=8)),
           m.TERR:struct.pack('<III',2000,0,0)}
    files[m.TV]=db('''CREATE TABLE channels(_id INTEGER,type TEXT,service_type TEXT,original_network_id INTEGER,transport_stream_id INTEGER,service_id INTEGER,display_number TEXT,display_name TEXT);
    INSERT INTO channels VALUES(7,'TYPE_DVB_C','SERVICE_TYPE_AUDIO',10,20,30,'1','Test Cable');
    INSERT INTO channels VALUES(8,'TYPE_DVB_S2','SERVICE_TYPE_AUDIO',10,20,30,'1','Test Satellite');'''+('UPDATE channels SET service_id=31 WHERE _id=8;' if wrong_id else ''))
    files[m.LIST]=db('''CREATE TABLE List(list_id INTEGER,list_name TEXT);
    CREATE TABLE CList1(channel_id INTEGER,rank REAL);
    CREATE TABLE SList1(channel_id INTEGER,rank REAL);
    INSERT INTO List VALUES(5,'Cable'),(9,'Sat');
    INSERT INTO CList1 VALUES(7,0);
    INSERT INTO SList1 VALUES(8,0);'''+('UPDATE SList1 SET channel_id=7;' if wrong_favorite else ''))
    files[m.CABLE_MAP]=db(MAP+"INSERT INTO DigSrvTable VALUES(1,450000,10,20,30,'Test Cable',1);")
    files[m.TERR_MAP]=db(MAP);files[m.SAT_MAP]=db(MAP)
    files[m.ANCHOR]=manifest(files,stale)
    return files


class Map30BundleTests(unittest.TestCase):
    def test_zip_directory_and_source_favorites(self):
        files=fixture(stale=True)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);z=root/'bundle.zip'
            with zipfile.ZipFile(z,'w') as f:
                for k,b in files.items():f.writestr('ChannelList/'+k,b)
            before=z.read_bytes()
            rows,family=load_device_file(z)
            self.assertEqual(z.read_bytes(),before)
            self.assertEqual(family,m.FAMILY)
            self.assertEqual(sum(r['favorite'] for r in rows),2)
            self.assertTrue(rows[0]['attrs']['tv_manifest_crc_mismatch'])
            self.assertEqual(rows[1]['attrs']['delivery_system'],'DVB-S2')
            for k,b in files.items():
                p=root/k;p.parent.mkdir(exist_ok=True);p.write_bytes(b)
            direct,_=load_device_file(root/m.ANCHOR)
            self.assertEqual(rows[0]['attrs']['source_bundle_sha256'],direct[0]['attrs']['source_bundle_sha256'])
            self.assertFalse(rows[0]['attrs']['device_export_supported'])
            for k,b in files.items():self.assertEqual((root/k).read_bytes(),b)

    def test_tv_identity_mismatch_not_accepted(self):
        with self.assertRaisesRegex(ValueError,'servis kimliği'):
            m.read_bundle(fixture(stale=True,wrong_id=True))

    def test_cross_source_favorites_rejected(self):
        with self.assertRaisesRegex(ValueError,'yayın türü'):
            m.read_bundle(fixture(wrong_favorite=True))

    def test_missing_companion_and_bad_crc(self):
        files=fixture();del files[m.LIST]
        with self.assertRaises(ValueError):m.read_bundle(files)
        files=fixture();files[m.LIST]+=b'\0'
        with self.assertRaisesRegex(ValueError,'CRC'):m.read_bundle(files)
