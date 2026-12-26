import struct
import tempfile
import unittest
from pathlib import Path
from src.devices.device_import import load_device_file


def record(satellite=False, identifier=7, position=1, kind=2):
    row = bytearray(212 if satellite else 156)
    struct.pack_into('<14I', row, 0, identifier, 12000250 if satellite else 450000,
                     position, 1, 10, 20, 30, 27500000 if satellite else 6900000,
                     0, 1, 1, 0, 0, kind)
    start = 80 if satellite else 88
    name = 'Türkçe Radyo'.encode('utf-16-le')
    row[start:start+len(name)] = name
    if satellite:
        struct.pack_into('<I', row, 72, 1)
        sat = 'Test 42.0E'.encode('utf-16-le')
        row[146:146+len(sat)] = sat
    return bytes(row)


def binary(*rows, marker=2000, stride=0):
    return struct.pack('<III', marker, stride, len(rows)) + b''.join(rows)


class PhilipsBinaryTests(unittest.TestCase):
    def load(self, blob, filename='CableDb.bin'):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/filename
            path.write_bytes(blob)
            try:
                return load_device_file(path)
            finally:
                self.assertEqual(path.read_bytes(), blob)

    def test_cable_fields_and_unknown_favorites(self):
        (row,), family = self.load(binary(record()))
        self.assertEqual(family, 'Philips ChannelMap 30 binary')
        self.assertEqual(row['name'], 'Türkçe Radyo')
        attrs = row['attrs']
        self.assertEqual((attrs['source_list'], attrs['service_id'], attrs['frequency_mhz'],
                          attrs['symbol_rate'], attrs['service_type']), ('DVB-C', 30, 450, 6900, 2))
        self.assertTrue(attrs['locked'])
        self.assertEqual(attrs['encryption'], 'scrambled')
        self.assertEqual(attrs['favorite_state'], 'unknown')
        self.assertFalse(attrs['device_export_supported'])

    def test_satellite_fields(self):
        (row,), _ = self.load(binary(record(True)), 'SatelliteDb.bin')
        attrs = row['attrs']
        self.assertEqual((attrs['source_list'], attrs['frequency_mhz'], attrs['symbol_rate'],
                          attrs['polarization'], attrs['orbital_position']),
                         ('DVB-S', 12000.25, 27500, 'V', '42.0E'))

    def test_untrusted_data_name_is_not_displayed(self):
        (row,), _ = self.load(binary(record(True, kind=3)), 'SatelliteDb.bin')
        self.assertTrue(row['attrs']['name_missing'])
        self.assertEqual(row['attrs']['service_type'], 3)

    def test_invalid_length_header_or_duplicate(self):
        examples = [binary(), binary(record(), marker=2001), binary(record(), stride=156),
                    binary(record())[:-1], binary(record())+b'\0',
                    binary(record(), record(position=2)), binary(record(), record(identifier=8)),
                    binary(record(True))]
        for blob in examples:
            with self.subTest(length=len(blob)):
                with self.assertRaises(ValueError):
                    self.load(blob)

    def test_invalid_digital_and_wrong_name(self):
        row = bytearray(record())
        struct.pack_into('<I', row, 12, 0)
        with self.assertRaises(ValueError):
            self.load(binary(row))
        with self.assertRaises(ValueError):
            self.load(binary(record()), 'TerrestrialDb.bin')
