import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
from src.devices.satcodx import read_text, read_json
from src.devices.grundig_config import read_config
from src.channels.zapsnap_legacy_core import detect_file_format, load_file


def fixed(version=b'103'):
    width=127 if version==b'103' else 132
    row=bytearray(b' '*width)
    for offset,value in [(0,b'SATCODX'+version),(10,b'Example (42.0E)'),(28,b'RMPG1'),
                         (33,b'012000000'),(42,b'1'),(43,b'Test'),(51,b'0420'),
                         (69,b'27500'),(74,b'3'),(75,b'____'*3),(87,b'001230000100002'),
                         (111,b'____')]:
        row[offset:offset+len(value)]=value
    return bytes(row)+b'\n'


def cdx():
    data=[
        {'satellite_object_0':{'SatName':'Test','SatAngle':420,'uiSet':{'uiBit':{'SatDir':0}}}},
        {'transponder_object_0':{'usStartCode':43690,'Freq':12000,'SR':27500,'stFlag':{'TPIndex':0,'SatIndex':0,'POL':0}}},
        {'program_radio_object_0':{'uiStartCode':21845,'FavBit':0,'ServiceName':'Radio','stProgNo':{'unShort':{'sLo16':123,'sHi16':0}},'AudioArray':[{'PID':35}],'AudioSelected':0,'VideoPID':0,'PCRPID':35,'TSID':1,'ONID':2}},
    ]
    content=''.join(json.dumps(o,separators=(',',':')) for o in data)
    header={'szMark':'CDX','szDatabaseName':'MSTDatabaseV1.00.sdx','sDataBaseVer':100,
            'uiOriginalSize':len(content),'uiFileLength':len(content),'uiCRC32':0,
            'sSatellite':1,'sTransponder':1,'sTVNumber':0,'sRadioNumber':1}
    return (content+json.dumps({'database_header_object':header},separators=(',',':'))).encode()


CONFIG=b'''<CONFIG Source="Cable" TV_Model="TEST"><Digital type="DVBC"><channels>
<network><mux frq="122000" sym="6900" pol="1" onid="1" tsid="2">
<service name="Test" num="1" del="0" sid="123" typ="2" ca="0" vis="1" lck="0" skp="0" f1="1" f2="0" f3="0" f4="0"/>
<service name="Deleted" num="2" del="1"/>
</mux></network></channels></Digital></CONFIG>'''


class SdxTests(unittest.TestCase):
    def test_fixed_versions(self):
        for version in (b'103',b'105'):
            with self.subTest(version=version):
                row,=read_text(fixed(version))
                self.assertEqual(row['name'],'Test')
                self.assertEqual(row['attrs']['service_type'],2)
                self.assertEqual(row['attrs']['frequency_mhz'],12000)
                self.assertEqual(row['attrs']['orbital_position'],'42.0E')
                self.assertEqual(row['attrs']['encryption'],'unknown')
    def test_fixed_reject_mixed_corrupt_and_invalid_padding(self):
        for raw in (fixed()[:-5],fixed()+fixed(b'105'),fixed(b'105')+b'\0evil',
                    fixed().replace(b'012000000',b'XXXXXXXXX')):
            with self.subTest(raw=raw[:10]), self.assertRaises(ValueError):
                read_text(raw)
    def test_cdx_integration(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'example.sdx'
            raw=cdx()
            p.write_bytes(raw)
            self.assertEqual(detect_file_format(p),'device')
            channel,=load_file(p)
            self.assertEqual(channel.name,'Radio')
            self.assertEqual(channel.attrs['orbital_position'],'42.0E')
            self.assertEqual(channel.attrs['audio_pid'],35)
            self.assertFalse(channel.attrs['device_export_supported'])
            self.assertEqual(p.read_bytes(),raw)
    def test_cdx_reject_bad_header_references_and_favorites(self):
        for raw in (cdx().replace(b'"sRadioNumber":1',b'"sRadioNumber":2'),
                    cdx().replace(b'"sHi16":0',b'"sHi16":9'),
                    cdx().replace(b'"FavBit":0',b'"FavBit":1'),
                    cdx().replace(b'"Freq":12000',b'"Freq":12000,"Freq":12001')):
            with self.assertRaises(ValueError):
                read_json(raw)
    def test_grundig_valid_and_deleted(self):
        row,=read_config(ET.fromstring(CONFIG))
        self.assertEqual(row['attrs']['frequency_mhz'],122)
        self.assertEqual(row['attrs']['service_type'],2)
        self.assertTrue(row['favorite'])
        self.assertEqual(row['attrs']['service_id'],123)
    def test_grundig_mixed_and_empty(self):
        for raw in (CONFIG.replace(b'DVBC',b'DVBS'),CONFIG.replace(b'vis="1"',b'vis="9"'),
                    CONFIG.replace(b'</Digital>',b'<service name="extra"/></Digital>')):
            with self.assertRaises(ValueError):
                read_config(ET.fromstring(raw))
