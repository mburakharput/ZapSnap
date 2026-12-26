import io
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path

from src.devices.device_import import load_device_file
from src.devices.samsung_scm import read_scm
from src.devices.lg_binary_tll import read_tll, matches


def scm_payload():
    sat=bytearray(145)
    sat[0]=85
    struct.pack_into('<I',sat,1,1)
    sat[9:9+14]='Example'.encode('utf-16-le')
    struct.pack_into('<II',sat,137,1,420)
    tp=bytearray(45)
    tp[0]=85
    struct.pack_into('<IIII',tp,1,1,1,12_000_000,27_500_000)
    row=bytearray(168)
    struct.pack_into('<H',row,0,7)
    row[7]=1
    row[14]=2
    struct.pack_into('<HHH',row,16,101,1,1)
    row[36:44]='Test'.encode('utf-16-be')
    struct.pack_into('<5i',row,140,1,-1,-1,-1,-1)
    row[-1]=sum(row[:-1])%256
    return {'CloneInfo':b'UED\0UE55H6400','SatDataBase.dat':b'\0'*4+sat,
            'TransponderDataBase.dat':b'\0'*4+tp,'map-SateD':bytes(row)}


def tll_payload():
    def block(payload):
        return struct.pack('<I',len(payload))+payload
    fw=bytearray(6944)
    fw[4:8]=b'UEIF'
    r=bytearray(164)
    r[2]=2
    struct.pack_into('<H',r,10,0x4001)
    r[28:32]=b'Test'
    r[68]=4
    r[113]=4
    r[115]=2
    struct.pack_into('<I',r,96,666000)
    return block(b'\0'*4)+block(fw)+block(b'\x01\0\0\0'+r)


class ScmTests(unittest.TestCase):
    def test_zip_integration_and_satellite(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'list.unknown'
            with zipfile.ZipFile(p,'w') as z:
                for name,data in scm_payload().items():
                    z.writestr(name,data)
            before=p.read_bytes()
            rows,family=load_device_file(p)
            self.assertEqual(family,'Samsung SCM 1201')
            row,=rows
            self.assertEqual(row['name'],'Test')
            self.assertEqual(row['attrs']['frequency_mhz'],12000)
            self.assertEqual(row['attrs']['orbital_position'],'42.0E')
            self.assertEqual(row['attrs']['symbol_rate'],27500)
            self.assertTrue(row['favorite'])
            self.assertFalse(row['attrs']['device_export_supported'])
            self.assertEqual(before,p.read_bytes())

    def test_corrupt_checksum(self):
        members=scm_payload()
        row=bytearray(members['map-SateD'])
        row[36]^=1
        members['map-SateD']=row
        with self.assertRaises(ValueError):
            read_scm(members)

    def test_unknown_map_and_partial_record_rejected(self):
        for key,value in [('map-IP',b'X'),('map-SateD',b'X')]:
            members=scm_payload()
            members[key]=value
            with self.subTest(key=key), self.assertRaises(ValueError):
                read_scm(members)


class TllTests(unittest.TestCase):
    def test_file_roundtrip_as_read_only(self):
        payload=tll_payload()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'unknown.bin'
            p.write_bytes(payload)
            rows,family=load_device_file(p)
            self.assertEqual(family,'LG binary TLL (ACT)')
            row,=rows
            self.assertEqual(row['name'],'Test')
            self.assertEqual(row['attrs']['device_program_number'],1)
            self.assertEqual(row['attrs']['frequency_mhz'],666)
            self.assertEqual(row['attrs']['service_type'],2)
            self.assertTrue(row['favorite'])
            self.assertEqual(p.read_bytes(),payload)

    def test_bad_firmware_and_truncation(self):
        raw=tll_payload()
        for data in (raw[:-1],raw.replace(b'UEIF',b'FAKE'),raw+b'\0'*4):
            self.assertFalse(matches(data))
            with self.assertRaises(ValueError):
                read_tll(data)

    def test_bad_record_length_and_deleted(self):
        raw=tll_payload()
        damaged=bytearray(raw)
        # Digital record begins at the final 164 bytes.
        damaged[-164+68]=41
        with self.assertRaises(ValueError):
            read_tll(damaged)
        deleted=bytearray(raw)
        deleted[-164+113]|=0x40
        self.assertEqual(read_tll(deleted),[])
