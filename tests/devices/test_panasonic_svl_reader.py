"""Synthetic SVL structures, no vendor fixture contents or device writer."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.devices.device_import import load_device_file
from src.devices.panasonic_svl import MAGIC, crc32_mpeg2, unwrap_svl, read_svl
from src.devices.zapsnap_device_report import inspect_channel_source, format_report
from src.channels.zapsnap_legacy_core import load_file


def synthetic_image(*, kind=1, duplicate=False, missing=False, analog=False, wrong_schema=False):
    conn = sqlite3.connect(':memory:')
    try:
        if wrong_schema:
            conn.execute('CREATE TABLE SVL (irrelevant INTEGER)')
            conn.execute('CREATE TABLE TSL (irrelevant INTEGER)')
        else:
            conn.execute('CREATE TABLE SVL (ntype INTEGER, major_channel INTEGER, physical_ch INTEGER, sname BLOB, stype INTEGER, onid INTEGER, tsid INTEGER, svcid INTEGER, free_CA_mode INTEGER, child_lock INTEGER, skip INTEGER, profile1index INTEGER, profile2index INTEGER, profile3index INTEGER, profile4index INTEGER, ya_svcid INTEGER)')
            conn.execute('CREATE TABLE TSL (ntype INTEGER, physical_ch INTEGER, tsid INTEGER, onid INTEGER, freq INTEGER)')
            values = (kind, 7, 2, 3, 115000 if kind == 1 else 450000)
            if not missing:
                conn.execute('INSERT INTO TSL VALUES (?,?,?,?,?)', values)
            if duplicate:
                conn.execute('INSERT INTO TSL VALUES (?,?,?,?,?)', values)
            conn.execute('INSERT INTO SVL VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                         (kind, 2, 7, b'\x15Deneme TV', 1, 3, 2, 100, 0, 1, 0, 5, 0, 0, 0, -1))
            conn.execute('INSERT INTO SVL VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                         (kind, 1, 7, b'Deneme Radyo', 2, 3, 2, 101, 1, 0, 1, 0, 0, 0, 0, -1))
            conn.execute('INSERT INTO SVL VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                         (10, 1, 0, b'Analog' if analog else b'\0'*61, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1))
        conn.commit()
        return conn.serialize()
    finally:
        conn.close()


def synthetic_envelope(image):
    """Only for constructing synthetic test input; no application export path."""
    result = bytearray()
    for i in range(0, len(image), 256):
        state = 0x388
        for byte in image[i:i+256]:
            encrypted = byte ^ (state >> 8)
            result.append(encrypted)
            state = (state + encrypted + 0x96a3) % 65536
    return bytes(result) + crc32_mpeg2(result).to_bytes(4, 'big')


class PanasonicReaderTests(unittest.TestCase):
    def test_crc_reference_vector(self):
        self.assertEqual(crc32_mpeg2(b'123456789'), 0x0376E6E7)

    def test_synthetic_envelope_decodes_only_after_valid_crc(self):
        image = synthetic_image()
        envelope = synthetic_envelope(image)
        self.assertTrue(envelope.startswith(MAGIC))
        self.assertEqual(unwrap_svl(envelope), image)
        damaged = bytearray(envelope)
        damaged[500] ^= 1
        with self.assertRaisesRegex(ValueError, 'CRC'):
            unwrap_svl(damaged)

    def test_read_satellite_and_favorite_metadata_from_encrypted_file(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'not-a-db.bin'
            blob = synthetic_envelope(synthetic_image())
            p.write_bytes(blob)
            rows, family = load_device_file(p)
            self.assertIn('Panasonic SVL', family)
            self.assertEqual([r['name'] for r in rows], ['Deneme Radyo', 'Deneme TV'])
            self.assertEqual([r['attrs']['device_program_number'] for r in rows], [1, 2])
            self.assertEqual(rows[0]['attrs']['broadcast_format'], 'RD')
            self.assertEqual(rows[0]['attrs']['encryption'], 'scrambled')
            self.assertTrue(rows[0]['attrs']['skip'])
            self.assertTrue(rows[1]['attrs']['locked'])
            self.assertTrue(rows[1]['favorite'])
            self.assertEqual(rows[1]['attrs']['favorites'], [{'list':'A','position':5}])
            self.assertEqual(rows[1]['attrs']['frequency_mhz'], 11500)
            self.assertTrue(all(not r['attrs']['device_export_supported'] for r in rows))
            self.assertEqual(len(load_file(p)), 2)
            report = inspect_channel_source(p)
            self.assertTrue(report['supported'])
            self.assertEqual(report['schema_version'], 'SVL CRC zarfı')
            self.assertNotIn('Deneme TV', format_report(report))
            self.assertEqual(p.read_bytes(), blob)
            self.assertEqual(list(Path(directory).iterdir()), [p])

    def test_standalone_sqlite_underlying_cable_schema(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'cable.data'
            image = synthetic_image(kind=3)
            p.write_bytes(image)
            rows, _ = load_device_file(p)
            self.assertEqual({r['attrs']['source_list'] for r in rows}, {'DVB-C'})
            self.assertEqual({r['attrs']['frequency_mhz'] for r in rows}, {450})
            self.assertEqual(p.read_bytes(), image)

    def test_unknown_schema_and_delivery_type_fail_closed(self):
        for image in (synthetic_image(wrong_schema=True), synthetic_image(kind=2),
                      synthetic_image(analog=True), synthetic_image(duplicate=True),
                      synthetic_image(missing=True)):
            with self.subTest(image_size=len(image)):
                with self.assertRaises(ValueError):
                    read_svl(image)

    def test_size_and_header_rejected(self):
        with patch('src.devices.panasonic_svl.MAX_SVL_BYTES', 512):
            with self.assertRaises(ValueError):
                unwrap_svl(synthetic_envelope(synthetic_image()))
        with self.assertRaises(ValueError):
            unwrap_svl(b'PSDB'+b'\0'*1024)
        with self.assertRaises(ValueError):
            read_svl(synthetic_image() + b'bad')

    def test_wrong_envelope_not_supported_and_wal_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'svl-sat.db'
            path.write_bytes(MAGIC+b'\0'*1024)
            report = inspect_channel_source(path)
            self.assertFalse(report['supported'])
            self.assertEqual(report['diagnostic_code'], 'INVALID_SVL_CRC')
            original = synthetic_envelope(synthetic_image())
            path.write_bytes(original)
            path.with_name(path.name+'-wal').write_bytes(b'incomplete')
            with self.assertRaises(ValueError):
                load_device_file(path)
            self.assertEqual(path.read_bytes(), original)

    def test_preview_can_run_without_tk(self):
        import subprocess, sys
        result = subprocess.run([sys.executable, '-c', '''
import sys
class DenyTk:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.startswith(('tkinter','tkinterdnd2','zapsnap_app','legacy')):
            raise AssertionError(fullname)
sys.meta_path.insert(0,DenyTk())
from src.devices.zapsnap_device_report import inspect_channel_source
from tests.devices.test_panasonic_svl_reader import synthetic_image, synthetic_envelope
import tempfile
from pathlib import Path
with tempfile.TemporaryDirectory() as d:
    path = Path(d)/'fixture.bin'
    path.write_bytes(synthetic_envelope(synthetic_image()))
    assert inspect_channel_source(path)['supported']
'''], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main()
