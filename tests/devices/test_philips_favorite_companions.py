"""Synthetic, read-only tests for optional Philips companion favorite files."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.devices.device_import import load_device_file


MTK = b'''<service_list_transfer><service_list_infos>
<service_list_info service_list_id="SERVICE_LIST_CABLE/6" service_list_type="SERVICE_LIST_TYPE_DVB_CABLE">
<service_info><service_name>Sample One</service_name><record_id>service://SERVICE_LIST_CABLE/6/1</record_id></service_info>
<service_info><service_name>Sample Two</service_name><record_id>service://SERVICE_LIST_CABLE/6/2</record_id></service_info>
</service_list_info></service_list_infos></service_list_transfer>'''

FAVORITES = '''<FavoriteListMAP><FavoriteList Index="1" Name="0x46 0x00 0x61 0x00 0x76 0x00 0x31 0x00">
<FavoriteChannel><UniqueID>12</UniqueID><FavNumber>0</FavNumber></FavoriteChannel>
</FavoriteList><FavoriteList Index="2" Name="0x46 0x00 0x61 0x00 0x76 0x00 0x32 0x00"/></FavoriteListMAP>'''


class PhilipsCompanionTests(unittest.TestCase):
    def test_mtk_favorite_membership_and_empty_list(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'MtkChannelList.xml').write_bytes(MTK)
            (root/'Favorite.xml').write_text(FAVORITES,encoding='utf-8')
            rows,_=load_device_file(root/'MtkChannelList.xml')
            self.assertEqual([r['favorite'] for r in rows],[True,False])
            self.assertEqual(rows[0]['attrs']['favorites'][0]['list'],'Fav1')
            self.assertEqual(rows[0]['attrs']['favorites'][0]['position'],'0')
            self.assertEqual(rows[1]['attrs']['favorite_state'],'known')

    def test_missing_companion_does_not_guess(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'MtkChannelList.xml';p.write_bytes(MTK)
            rows,_=load_device_file(p)
            self.assertEqual([r['attrs']['favorite_state'] for r in rows],['unknown','unknown'])

    def test_mismatched_favorite_ref_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); (root/'MtkChannelList.xml').write_bytes(MTK)
            (root/'Favorite.xml').write_text(FAVORITES.replace('<UniqueID>12</UniqueID>','<UniqueID>9992</UniqueID>'),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'eşleştirmesi'):
                load_device_file(root/'MtkChannelList.xml')

    def test_android_list_match_by_id_and_no_write(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);tv=root/'tv.db';fav=root/'list.db'
            c=sqlite3.connect(tv)
            c.execute('CREATE TABLE channels (_id INTEGER PRIMARY KEY, type TEXT, service_type TEXT, original_network_id INTEGER, transport_stream_id INTEGER, service_id INTEGER, display_number TEXT, display_name TEXT)')
            c.execute('INSERT INTO channels VALUES (42,"TYPE_DVB_C","SERVICE_TYPE_AUDIO_VIDEO",1,2,3,"1","One")')
            c.execute('INSERT INTO channels VALUES (43,"TYPE_DVB_C","SERVICE_TYPE_AUDIO_VIDEO",1,2,4,"2","Two")')
            c.commit();c.close()
            c=sqlite3.connect(fav)
            c.execute('CREATE TABLE List (list_id INTEGER, list_name TEXT)')
            c.execute('INSERT INTO List VALUES (5,"Cables")')
            c.execute('CREATE TABLE CList1 (channel_id INTEGER, rank REAL)')
            c.execute('INSERT INTO CList1 VALUES (43,0)')
            c.commit();c.close()
            before=(tv.read_bytes(),fav.read_bytes())
            rows,_=load_device_file(tv)
            self.assertEqual([x['favorite'] for x in rows],[False,True])
            self.assertEqual(rows[1]['attrs']['favorites'][0]['list'],'Cables')
            self.assertEqual((tv.read_bytes(),fav.read_bytes()),before)

    def test_android_unknown_membership_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);tv=root/'tv.db';fav=root/'list.db'
            c=sqlite3.connect(tv)
            c.execute('CREATE TABLE channels (_id INTEGER PRIMARY KEY, type TEXT, service_type TEXT, original_network_id INTEGER, transport_stream_id INTEGER, service_id INTEGER, display_number TEXT, display_name TEXT)')
            c.execute('INSERT INTO channels VALUES (42,"TYPE_DVB_C","SERVICE_TYPE_AUDIO_VIDEO",1,2,3,"1","One")')
            c.commit();c.close()
            c=sqlite3.connect(fav)
            c.execute('CREATE TABLE List (list_id INTEGER, list_name TEXT)')
            c.execute('INSERT INTO List VALUES (5,"Cables")')
            c.execute('CREATE TABLE CList1 (channel_id INTEGER, rank REAL)')
            c.execute('INSERT INTO CList1 VALUES (999,0)')
            c.commit();c.close()
            with self.assertRaisesRegex(ValueError,'eşleştirmesi'):
                load_device_file(tv)


if __name__ == '__main__': unittest.main()
