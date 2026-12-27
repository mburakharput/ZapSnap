import hashlib
import struct
import tempfile
import unittest
from pathlib import Path
from src.devices.device_import import load_device_file
from src.devices.lg_binary_tll import read_tll
from scripts.regression.zapsnap_real_fixture_regression import lg_act_oracle


PROFILES={
    'LK450':(23088,b'UED\0',176,122,126,30,70,72,94,96,88,b'\x01'),
    'LW4500':(15960,b'UED\0',176,122,126,30,70,72,94,96,88,b'\0'),
    'LX9500':(23144,b'UED\0',176,122,126,30,70,72,94,96,88,b'\0'),
    'LT380H':(16232,b'UED\0',212,154,158,32,72,74,114,116,108,b'\0'),
    'PN6500':(17240,b'LOP\0',212,150,154,44,84,86,118,120,112,b'\0'),
    'PT353':(15936,b'EZC\0',180,126,130,30,70,72,98,100,92,b'\x01'),
}


def block(data):
    return struct.pack('<I',len(data))+data


def payload(model,hotel=None,footer=None):
    length,marker,size,flag,kind,name,nlen,sid,onid,tsid,freq,end=PROFILES[model]
    fw=bytearray(length);fw[8:12]=marker
    row=bytearray(size);row[8]=3;struct.pack_into('<H',row,12,0x4007)
    row[name:name+4]=b'Test';row[nlen]=4;row[flag]=4;row[flag+1]=7;row[kind]=2
    for offset,value in ((sid,30),(onid,10),(tsid,20)):struct.pack_into('<H',row,offset,value)
    struct.pack_into('<I',row,freq,450000)
    data=b'ZZZZ'+block(bytes(4))+block(fw)
    if model=='LT380H':data+=block(struct.pack('<I',1)+bytes(72) if hotel is None else hotel)
    return data+block(struct.pack('<I',1)+row)+block(end if footer is None else footer)


class ExtraLgActTests(unittest.TestCase):
    def test_all_six_profiles(self):
        for model in PROFILES:
            with self.subTest(model=model):
                row,=read_tll(payload(model));a=row['attrs']
                self.assertEqual((row['name'],a['source_list'],a['service_type']),('Test',model+':DVB-C',2))
                self.assertEqual((a['service_id'],a['original_network_id'],a['transport_stream_id'],a['frequency_mhz']),(30,10,20,450))
                self.assertTrue(row['favorite']);self.assertEqual(a['favorites'],['FAV1'])
                self.assertTrue(a['locked'] and a['skipped'] and a['hidden'])
                if model=='PN6500':self.assertNotIn('video_pid',a)

    def test_hourly_hotel_block_is_not_a_channel(self):
        rows=read_tll(payload('LT380H'));self.assertEqual(len(rows),1)
        with self.assertRaises(ValueError):read_tll(payload('LT380H',hotel=struct.pack('<I',2)+bytes(72)))

    def test_wrong_model_footer_and_truncation(self):
        for value in (payload('LK450',footer=b'\0'),payload('PT353')[:-1],payload('PN6500').replace(b'LOP\0',b'BAD\0')):
            with self.assertRaises(ValueError):read_tll(value)

    def test_oracle_uses_combined_identity_and_flags_and_hash(self):
        rows=read_tll(payload('PT353'))
        content=b',7,,C-10-20-30-0,Test,DCR0,1LSH\n'
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);p=root/'oracle.csv';p.write_bytes(content)
            meta=dict(path=p.name,size=len(content),sha256=hashlib.sha256(content).hexdigest())
            self.assertTrue(lg_act_oracle(root,meta,rows))
            rows[0]['attrs']['service_id']=31
            self.assertFalse(lg_act_oracle(root,meta,rows))
            p.write_bytes(content.replace(b'Test',b'Fake'))
            self.assertFalse(lg_act_oracle(root,meta))

    def test_file_import_unchanged(self):
        raw=payload('LT380H')
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'channel.tll';p.write_bytes(raw)
            rows,family=load_device_file(p)
            self.assertEqual(family,'LG binary TLL (ACT)')
            self.assertFalse(rows[0]['attrs']['device_export_supported'])
            self.assertEqual(p.read_bytes(),raw)
