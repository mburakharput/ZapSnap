"""Schema-focused tests; physical sample files remain outside the distributed source."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from src.devices.device_import import load_device_file
from scripts.regression.zapsnap_real_fixture_regression import check


class PhilipsReaderTests(unittest.TestCase):
    def test_mtk_125_read_only(self):
        xml=b'''<?xml version="1.0"?><service_list_transfer><service_list_infos>
        <service_list_info service_list_id="CABLE/1" service_list_type="DVB_CABLE">
        <service_info><record_id>service://CABLE/1/1</record_id><service_name>Test TV</service_name>
        <major_channel_number>3</major_channel_number><service_id>100</service_id>
        <scrambled>0</scrambled></service_info></service_list_info>
        </service_list_infos></service_list_transfer>'''
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'MtkChannelList.xml';p.write_bytes(xml)
            before=p.read_bytes();rows,family=load_device_file(p)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['name'],'Test TV')
            self.assertEqual(rows[0]['attrs']['encryption'],'FTA')
            self.assertFalse(rows[0]['attrs']['device_export_supported'])
            self.assertEqual(before,p.read_bytes())

    def test_mtk_duplicate_rejected(self):
        from xml.etree import ElementTree as ET
        from src.devices.zapsnap_philips_readers import read_mtk
        doc=ET.fromstring('<service_list_transfer><service_list_infos><service_list_info service_list_id="A" service_list_type="C"><service_info><record_id>1</record_id><service_name>A</service_name></service_info><service_info><record_id>1</record_id><service_name>B</service_name></service_info></service_list_info></service_list_infos></service_list_transfer>')
        with self.assertRaises(ValueError):read_mtk(doc,lambda *a,**k: a)

    def test_android_tv_db_read_only(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'tv.db'
            c=sqlite3.connect(p)
            c.execute('CREATE TABLE channels (_id INTEGER, type TEXT, service_type TEXT, original_network_id INTEGER, transport_stream_id INTEGER, service_id INTEGER, display_number TEXT, display_name TEXT)')
            c.execute("INSERT INTO channels VALUES (1,'TYPE_DVB_S','SERVICE_TYPE_AUDIO',1,2,3,'5','Radio')")
            c.commit();c.close()
            before=p.read_bytes();rows,family=load_device_file(p)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['attrs']['service_type'],2)
            self.assertFalse(rows[0]['attrs']['device_export_supported'])
            self.assertEqual(before,p.read_bytes())

    def test_sqlite_unknown_schema_is_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'unknown.db';c=sqlite3.connect(p)
            c.execute('CREATE TABLE channels (_id INTEGER, display_name TEXT)');c.commit();c.close()
            with self.assertRaises(ValueError):load_device_file(p)

    def test_regression_does_not_parse_unverified_data(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);called=[]
            manifest={'samples':[{'path':f'{i}.db','size':2,'sha256':'0'*64,
                      'status':'read_only_verified','channels':1} for i in range(21)]}
            result=check(root,manifest,lambda p:called.append(p))
            self.assertEqual(len(result),21)
            self.assertEqual(called,[])
            self.assertTrue(all(r['status']=='missing' for r in result))

if __name__=='__main__':unittest.main()
