import base64
import sqlite3
import tempfile
import unittest
from pathlib import Path
from src.devices.device_import import load_device_file
from src.devices.sony_new import JAVA_MAGIC,SONY_CLASS,kdl_checksum
from src.devices.toshiba_settings import read_settings


def mtk(marker=SONY_CLASS,record='service://SERVICE_LIST_CABLE/2/1'):
    header=base64.b64encode(JAVA_MAGIC+b'sr\0'+bytes([len(marker)])+marker+b'1234567890').decode()
    return f'''<service_list_transfer><service_list_infos><service_list_info service_list_id="SERVICE_LIST_CABLE/2" service_list_type="SERVICE_LIST_TYPE_DVB_CABLE">
    <service_info><major_channel_number>1</major_channel_number><service_name>Radio</service_name><sdt_service_type>10</sdt_service_type><record_id>{record}</record_id><visible_service>3</visible_service></service_info>
    </service_list_info></service_list_infos><internal><summary>{header}</summary><service_database>opaque</service_database></internal></service_list_transfer>'''.encode()


def fields(**items):
    return ''.join(f'<{key} loop="{len(values)}">\n'+'\n'.join(map(str,values))+f'\n</{key}>' for key,values in items.items())


def kdl_doc():
    mux=fields(MuxRowId=[0],Onid=[1],Tsid=[2])
    rf=fields(Freq=[12000000])+'<DvbS>'+fields(SymbolRate=[27500000],Pola=['H_L'])+'</DvbS>'
    svc=fields(ServiceRowId=[0,1],Type=[2,1],Name=['Radio','Unassigned'],Onid=[1,1],Tsid=[2,2],Sid=[3,4],MuxRowId=[0,0],Attribute=[8,0])
    prog=fields(ServiceRowId=[0],No=[7],Flag=[1],ListNo=[0],MuxRowId=[65535])
    return ('<SdbXml><FormatVer>1.2.0</FormatVer><SdbGS><Multiplex>'+mux+'<RfParam>'+rf+
            '</RfParam></Multiplex><Service>'+svc+'</Service><Programme>'+prog+'</Programme></SdbGS></SdbXml>').encode()


def with_crc(data):
    return b'<SdbRoot>'+data+f'<CheckSum>0x{kdl_checksum(data):08X}</CheckSum></SdbRoot>'.encode()


def settings_blob(change=''):
    c=sqlite3.connect(':memory:')
    try:
        c.executescript('''
CREATE TABLE EASISerTable(m_handle INTEGER,m_rsn INTEGER,m_name_serialized TEXT);
CREATE TABLE DVBSerTable(m_handle INTEGER,m_channel_no INTEGER,m_onid INTEGER,m_tsid INTEGER,m_id INTEGER,m_type INTEGER,m_provider_serialized TEXT);
CREATE TABLE AnalogSerTable(m_handle INTEGER,m_channel_no INTEGER,m_name_serialized TEXT);
CREATE TABLE ChanDataTable(handle INTEGER,frequency INTEGER,symbol_rate INTEGER,channel_no INTEGER,network INTEGER);
CREATE TABLE TADTunerDataTable(channel INTEGER,frequency_in_multiples_of_10Hz INTEGER);
INSERT INTO EASISerTable VALUES(1,7,'Test'),(2,8,'Analog');
INSERT INTO DVBSerTable VALUES(1,10,1,131074,10301,2,'Provider');
INSERT INTO AnalogSerTable VALUES(2,11,'Analog');
INSERT INTO ChanDataTable VALUES(10,12000000,27500,0,34),(11,0,0,13,8);
INSERT INTO TADTunerDataTable VALUES(13,47926500);
'''+change)
        return c.serialize()
    finally:c.close()


class NewSonyToshibaTests(unittest.TestCase):
    def read(self,raw,suffix='.xml'):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/('fixture'+suffix);p.write_bytes(raw)
            result=load_device_file(p)
            self.assertEqual(p.read_bytes(),raw)
            return result

    def test_bravia_vendor_and_radio(self):
        rows,family=self.read(mtk())
        self.assertEqual(family,'Sony Bravia MediaTek XML (DVB-C)')
        row,=rows
        self.assertEqual(row['attrs']['service_type'],2)
        self.assertEqual(row['attrs']['dvb_service_type'],10)
        self.assertNotIn('frequency_mhz',row['attrs'])
        self.assertEqual(row['attrs']['favorite_state'],'unknown')
        self.assertFalse(row['attrs']['device_export_supported'])

    def test_bravia_bad_marker_or_reference(self):
        for raw in (mtk(b'unrecognized'),mtk(record='service://SERVICE_LIST_CABLE/1/1')):
            with self.assertRaises(ValueError):self.read(raw)

    def test_kdl_crc_metadata_and_programmed_only(self):
        rows,family=self.read(with_crc(kdl_doc()))
        self.assertEqual(family,'Sony KDL SdbXml 1.2.0')
        row,=rows
        self.assertEqual(row['attrs']['frequency_mhz'],12000)
        self.assertEqual(row['attrs']['symbol_rate'],27500)
        self.assertEqual(row['attrs']['device_program_number'],7)
        self.assertEqual(row['attrs']['polarization_code'],'H_L')
        self.assertTrue(row['favorite'])
        self.assertEqual(row['attrs']['encryption'],'scrambled')
        self.assertNotIn('polarization',row['attrs'])

    def test_kdl_corruption_and_invalid_refs(self):
        data=kdl_doc()
        with self.assertRaises(ValueError):self.read(with_crc(data).replace(b'Radio',b'Other'))
        with self.assertRaises(ValueError):self.read(with_crc(data.replace(b'<ServiceRowId loop="1">\n0',b'<ServiceRowId loop="1">\n9')))
        with self.assertRaises(ValueError):self.read(with_crc(data.replace(b'<Type loop="2">',b'<Type loop="3">')))

    def test_settingsdb_preserve_ids_and_analog(self):
        rows,family=self.read(settings_blob(),'.db')
        self.assertEqual(family,'Toshiba settingsDB SQLite')
        self.assertEqual(len(rows),2)
        d,a=rows
        self.assertEqual(d['attrs']['service_id'],10301)
        self.assertEqual(d['attrs']['transport_stream_id'],2)
        self.assertEqual(d['attrs']['symbol_rate'],27500)
        self.assertEqual(a['attrs']['frequency_mhz'],479.265)
        self.assertEqual(d['attrs']['encryption'],'unknown')
        self.assertNotIn('satellite',d['attrs'])

    def test_settingsdb_bad_ref_and_packed_type(self):
        for change in ('DELETE FROM ChanDataTable WHERE handle=10;', 'UPDATE DVBSerTable SET m_tsid=65538;',
                       'INSERT INTO AnalogSerTable VALUES(1,11,"Ambiguous");'):
            with self.assertRaises(ValueError):read_settings(settings_blob(change))
