import struct
import tempfile
import unittest
import zlib
from pathlib import Path
from src.devices.lg_satellite_tll import read_sat, read_tll
from src.devices.cmdb_analog import read_cmdb
from src.devices.device_import import load_device_file
from src.channels.zapsnap_legacy_core import load_file, detect_file_format


def sat_block(change=None):
    parts=[bytearray(n) for n in (16,20+64+64*44,14+300+2400*6+2+2400*40,
                                  16+940+7520*8+7520*68,12+40*44)]
    parts[0][4:12]=b'DVBS-S2\0'
    sat=84
    parts[1][sat:sat+4]=b'Test'
    parts[1][sat+32:sat+34]=bytes((42,16))
    tp=14+300+2400*6+2
    struct.pack_into('<H',parts[2],tp+12,12000)
    struct.pack_into('<H',parts[2],tp+25,27500)
    p=parts[3]
    struct.pack_into('<4H',p,8,0,0,0,1)
    p[16]=1
    chain=16+940
    struct.pack_into('<H',p,chain+2,65535)
    r=chain+7520*8
    struct.pack_into('<H',p,r+8,7)
    p[r+14]=4
    struct.pack_into('<H',p,r+16,123)
    p[r+18:r+24]=b'\x02\x04Test'
    if change:change(parts,chain,r,tp)
    for part in parts:
        struct.pack_into('<I',part,0,zlib.crc32(part[4:])^0xffffffff)
    return b''.join(parts)


def tll():
    fw=bytearray(16024)
    fw[8:12]=b'UED\0'
    return b'ZZZZ'+b''.join(struct.pack('<I',len(p))+p for p in (b'\0'*4,fw,b'\0'*4,sat_block(),b'\0'))


def cmdb():
    p=bytearray(3148)
    p[0]=1
    p[1:3]=bytes((1,0))
    p[3:102]=b'\xfd'*99
    p[102]=3
    for slot,name in enumerate((b'First',b'Second')):
        r=116+slot*30
        struct.pack_into('<H',p,r,4000)
        p[r+16:r+16+len(name)]=name
    p[-2:]=b'\xaa\0'
    return bytes(p)


class LgSatCmdbTests(unittest.TestCase):
    def test_sat_metadata_and_integration(self):
        data=tll()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'channels.TLL'
            p.write_bytes(data)
            rows,family=load_device_file(p)
            self.assertEqual(family,'LG binary TLL (ACT/DVB-S)')
            row,=rows
            self.assertEqual(row['name'],'Test')
            for key,value in dict(frequency_mhz=12000,orbital_position='42.0E',symbol_rate=27500,
                                  service_id=123,service_type=2,device_program_number=7).items():
                self.assertEqual(row['attrs'][key],value)
            self.assertTrue(row['favorite'])
            self.assertEqual(detect_file_format(p),'device')
            loaded,=load_file(p)
            self.assertFalse(loaded.attrs['device_export_supported'])
            self.assertEqual(p.read_bytes(),data)
    def test_sat_crc(self):
        data=bytearray(sat_block())
        data[-1]^=1
        with self.assertRaisesRegex(ValueError,'CRC'):
            read_sat(data,'Test')
    def test_sat_bad_chain_and_allocation(self):
        for change in (lambda p,c,r,t:struct.pack_into('<H',p[3],c+2,0),
                       lambda p,c,r,t:p[3].__setitem__(16,3),
                       lambda p,c,r,t:struct.pack_into('<H',p[3],10,1)):
            with self.assertRaises(ValueError):
                read_sat(sat_block(change),'Test')
    def test_sat_bad_reference(self):
        for change in (lambda p,c,r,t:struct.pack_into('<H',p[3],r+5,2400),
                       lambda p,c,r,t:p[2].__setitem__(t+36,255)):
            with self.assertRaises(ValueError):
                read_sat(sat_block(change),'Test')
    def test_tll_truncated(self):
        with self.assertRaises(ValueError):
            read_tll(tll()[:-1])
    def test_cmdb_order_and_source_unchanged(self):
        data=cmdb()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'channels.bin'
            p.write_bytes(data)
            rows,family=load_device_file(p)
            self.assertEqual(family,'CMDB analog cable')
            self.assertEqual({r['name']:r['attrs']['device_program_number'] for r in rows},{'First':2,'Second':1})
            self.assertEqual(rows[0]['attrs']['frequency_mhz'],200)
            self.assertEqual(p.read_bytes(),data)
    def test_cmdb_invalid(self):
        for offset,value in ((1,0),(102,7),(3,12),(3147,1)):
            p=bytearray(cmdb())
            p[offset]=value
            with self.assertRaises(ValueError):
                read_cmdb(p)
