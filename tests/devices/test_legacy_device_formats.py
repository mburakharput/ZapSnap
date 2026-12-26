import io
import json
import sqlite3
import tempfile
import unittest
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from src.devices.chmax import read_chmax
from src.devices.philips_channelmap import read_map
from src.devices.toshiba_chmgt import read_zip, CH, SYS, MAIN
from src.devices.device_import import load_device_file
from src.channels.zapsnap_legacy_core import detect_file_format,load_file


def chl():
    return [
        dict(Type='index',Ver=1,Sat=1,TP=1,FAV=1,ChTV=1,CHRadio=0),
        dict(Type='fav',Index=0,Name='Test',TVChs=[0],RadioChs=[]),
        dict(Type='sat',Index=0,Name='Example',Angle=420),
        dict(Type='tp',Index=0,SatIndex=0,Freq=12000,SR=27500,Pol='H',FEC='3/4'),
        dict(Type='ch',TVType='TV',Index=0,TPIndex=0,SID=1,Name='Test',VideoPID=30,
             PcrPID=None,Provider='Test',CA=0,Lock=0,Skip=0,Hide=0,Audio=[{'PID':31}])
    ]


def stream(objects):
    return ''.join(json.dumps(x) for x in objects).encode()


XML=b'''<ChannelMap><Channel><Setup SatelliteName="0x54 0x00 0x20 0x00 0x34 0x00 0x32 0x00 0x45 0x00" ChannelName="0x41 0x00" ChannelNumber="1" ChannelLock="0" UserHidden="0" FavoriteNumber="0"/>
<Broadcast ChannelType="3" Onid="1" Tsid="2" Sid="3" Frequency="12000" ServiceType="2" SymbolRate="27500" LNBNumber="1" Polarization="1" SystemHidden="0"/></Channel></ChannelMap>'''


def db(script):
    with sqlite3.connect(':memory:') as c:
        c.executescript(script)
        return c.serialize()


def toshiba():
    schema='(channel_handle INTEGER,channel_number INTEGER,list_bits INTEGER,channel_label TEXT,frequency INTEGER'
    return {
        CH:db(f'CREATE TABLE EuroATVChanList {schema});CREATE TABLE EuroDTVChanList {schema});CREATE TABLE EuroSATChanList {schema},sat_id INTEGER,onid INTEGER,tsid INTEGER,sid INTEGER,dvb_service_type INTEGER,channel_order INTEGER);'
              "INSERT INTO EuroSATChanList VALUES(1,1,131072,'Radio',12000000,1,2,3,4,2,1);"),
        SYS:db("CREATE TABLE satellite(satellite_id INTEGER,satellite_name TEXT,orbital_position INTEGER,west_east_flag INTEGER,frequency INTEGER,polarization INTEGER,symbol_rate INTEGER);INSERT INTO satellite VALUES(1,'Test',420,1,12000000,0,27500000);"),
        MAIN:db("CREATE TABLE services(satellite_id INTEGER,original_network_id INTEGER,transport_stream_id INTEGER,service_id INTEGER,free_CA_mode INTEGER);INSERT INTO services VALUES(1,2,3,4,1);")
    }


class LegacyDeviceTests(unittest.TestCase):
    def test_chmax_integration_favorites_missing_pid(self):
        data=stream(chl())
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'test.chl';p.write_bytes(data)
            self.assertEqual(detect_file_format(p),'device')
            row,=load_file(p)
            self.assertTrue(row.favorite)
            self.assertEqual(row.attrs['orbital_position'],'42.0E')
            self.assertEqual(row.attrs['audio_pid'],31)
            self.assertNotIn('pcr_pid',row.attrs)
            self.assertFalse(row.attrs['device_export_supported'])
            self.assertEqual(p.read_bytes(),data)

    def test_chmax_invalid_counts_refs_and_duplicates(self):
        for idx,key,value in [(0,'ChTV',2),(1,'TVChs',[1]),(1,'TVChs',[0,0]),(3,'SatIndex',7),(4,'TPIndex',8),(4,'Index',9)]:
            records=chl();records[idx][key]=value
            with self.assertRaises(ValueError):read_chmax(stream(records))
        with self.assertRaises(ValueError):read_chmax(stream(chl()).replace(b'"Ver": 1',b'"Ver": 1,"Ver": 1'))
        with self.assertRaises(ValueError):read_chmax(stream(chl())[:-2])

    def test_philips_metadata_and_unknown_polarization(self):
        row,=read_map(ET.fromstring(XML))
        self.assertEqual(row['name'],'A')
        self.assertEqual(row['attrs']['orbital_position'],'42.0E')
        self.assertEqual(row['attrs']['frequency_mhz'],12000)
        self.assertEqual(row['attrs']['service_type'],2)
        self.assertNotIn('polarization',row['attrs'])
        self.assertEqual(row['attrs']['encryption'],'unknown')

    def test_philips_invalid_width_frequency_mixed(self):
        for raw in (XML.replace(b'0x41 0x00',b'0x41'),XML.replace(b'12000',b'12'),XML.replace(b'ChannelType="3"',b'ChannelType="7"'),
                    XML.replace(b'</ChannelMap>',XML.split(b'<ChannelMap>')[1].split(b'</ChannelMap>')[0]+b'</ChannelMap>')):
            with self.assertRaises(ValueError):read_map(ET.fromstring(raw))

    def test_toshiba_zip_integration(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'test.zip'
            with zipfile.ZipFile(p,'w') as z:
                for n,b in toshiba().items():z.writestr(n,b)
            before=p.read_bytes()
            rows,family=load_device_file(p)
            self.assertEqual(family,'Toshiba chmgt ZIP')
            row,=rows
            self.assertEqual(row['attrs']['symbol_rate'],27500)
            self.assertEqual(row['attrs']['encryption'],'scrambled')
            self.assertEqual(row['attrs']['source_list'],'DVB-S:Radio')
            self.assertFalse(row['attrs']['device_export_supported'])
            self.assertEqual(p.read_bytes(),before)

    def test_toshiba_missing_and_bad_ref(self):
        members=toshiba();del members[SYS]
        with self.assertRaises(ValueError):read_zip(members)
        members=toshiba();members[SYS]=db('CREATE TABLE satellite(satellite_id INTEGER,satellite_name TEXT,orbital_position INTEGER,west_east_flag INTEGER,frequency INTEGER,polarization INTEGER,symbol_rate INTEGER);')
        with self.assertRaises(ValueError):read_zip(members)
