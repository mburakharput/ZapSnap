import io
import struct
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path
from src.devices import philips_legacy_binary as reader
from src.devices.device_import import load_device_file


def crc32(data):
    return data+struct.pack('<I',zlib.crc32(data))


def table(size,count,records):
    blank=bytearray(size*count)
    for i,r in records.items():blank[i*size:(i+1)*size]=r
    return crc32(struct.pack('<III',0,size,count)+bytes(count*4)+blank)


def cable(size,records=()):
    return struct.pack('<4I',1,4,size,len(records))+bytes(4)+b''.join(
        struct.pack('<I',reader.record_crc(b'\0'*4+r[4:]))+r[4:] for r in records)


def anchor(files):
    model=b'TEST\0'
    data=b'\x01\0\x01\0'+bytes(14)+struct.pack('<I',len(model))+model
    for folder in ('channellib','s2channellib'):
        name=('/'+folder+'/\0').encode()
        data+=struct.pack('<I',len(name))+name
        for key,blob in files.items():
            if key.startswith(folder+'/'):
                name=(key.split('/')[-1]+'\0').encode()
                data+=struct.pack('<I',len(name))+name+struct.pack('<H',reader.modbus(blob[:0x6000]))
    return data


def fixture():
    sat=bytearray(36);sat[0]=1;sat[8]=42;sat[16:20]=b'Test'
    tp=bytearray(56);struct.pack_into('<HH',tp,0,27500,12000|0x4000)
    struct.pack_into('<HH',tp,16,20,10)
    service=bytearray(132);struct.pack_into('<3H',service,4,10,20,30)
    struct.pack_into('<H',service,20,2);service[17]=128
    service[28:35]=b'\x15Sample'
    deleted=bytes([255])*132
    records={i:deleted for i in range(5000)};records[0]=service
    fav=struct.pack('<IHH',20004,0,1)+bytes(4)+b'\xff'*19996
    rec=bytearray(416);struct.pack_into('<I',rec,24,6900000)
    struct.pack_into('<4H',rec,48,8000,10,30,20);struct.pack_into('<H',rec,122,1)
    rec[216:224]='Test'.encode('utf-16-le')
    preset=bytearray(24);struct.pack_into('<H',preset,8,1);struct.pack_into('<3H',preset,14,10,20,30)
    files={reader.CABLE:cable(416,[rec]),reader.PRESET:cable(24,[preset]),
           reader.ANALOG:cable(192),reader.ANTENNA:cable(416),reader.ANTENNA_ANALOG:cable(192),
           reader.SERVICE:table(132,5000,records),reader.TUNE:table(56,3000,{0:tp}),
           reader.SAT:table(36,250,{0:sat}),reader.FAVORITE:crc32(fav)}
    files[reader.ANCHOR]=anchor(files)
    return files


class LegacyPhilipsTests(unittest.TestCase):
    def test_zip_and_directory_equal(self):
        files=fixture()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);p=root/'backup.zip'
            with zipfile.ZipFile(p,'w') as z:
                for name,blob in files.items():z.writestr('ChannelList/'+name,blob)
            original=p.read_bytes()
            rows,family=load_device_file(p)
            self.assertEqual(p.read_bytes(),original)
            self.assertEqual(family,reader.FAMILY)
            self.assertEqual(len(rows),2)
            sat=rows[1]['attrs']
            self.assertEqual((sat['service_id'],sat['frequency_mhz'],sat['polarization']),(30,12000,'V'))
            self.assertEqual(sat['favorites'],[{'list':'FAV1','position':1}])
            self.assertFalse(sat['device_export_supported'])
            for name,blob in files.items():
                path=root/name;path.parent.mkdir(exist_ok=True);path.write_bytes(blob)
            directory_rows,_=load_device_file(root/reader.ANCHOR)
            self.assertEqual([x['attrs']['source_bundle_sha256'] for x in rows],
                             [x['attrs']['source_bundle_sha256'] for x in directory_rows])
            for name,blob in files.items():self.assertEqual((root/name).read_bytes(),blob)

    def test_corruption_beyond_manifest_window(self):
        files=fixture();data=bytearray(files[reader.SERVICE]);data[30000]^=1
        files[reader.SERVICE]=bytes(data)
        with self.assertRaisesRegex(ValueError,'CRC'):reader.read_backup(files)

    def test_missing_and_bad_manifest(self):
        files=fixture();del files[reader.TUNE]
        with self.assertRaises(ValueError):reader.read_backup(files)
        with self.assertRaises(ValueError):reader.manifest(b'\x01\0\x01\0'+bytes(30))

    def test_bad_favorite_link_with_valid_crc(self):
        files=fixture();data=bytearray(files[reader.FAVORITE][:-4]);struct.pack_into('<H',data,10,1)
        files[reader.FAVORITE]=crc32(data);files.pop(reader.ANCHOR)
        files[reader.ANCHOR]=anchor(files)
        with self.assertRaisesRegex(ValueError,'favori'):reader.read_backup(files)
