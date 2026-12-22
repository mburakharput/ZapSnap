"""Synthetic satellite-only v5 input: never use user's backups in automated tests."""
import io
import tarfile
import tempfile
import unittest
import sys
import types
import tkinter as tk
try:
    import tkinterdnd2  # noqa: F401
except ImportError:
    sys.modules['tkinterdnd2'] = types.SimpleNamespace(
        DND_FILES='DND_Files', COPY='copy', REFUSE_DROP='refuse_drop',
        TkinterDnD=types.SimpleNamespace(Tk=tk.Tk))
from pathlib import Path
from src.devices.dreamstar_import import parse_enigma_lamedb, inspect_backup
from src.devices.zapsnap_device_report import inspect_channel_source, format_report

SAT_V5 = (b'eDVB services /5/\n'
          b'# Transponders\n'
          b't:01a40000:0001:0002,s:12345000:27500000:1:3:420:0:0:1:2:0:2\n'
          b'# Services\n'
          b's:00ab:01a40000:0001:0002:2:7:0,"Radio, One",p:Provider,c:00abcd\n')


def backup(files):
    mem = io.BytesIO()
    with tarfile.open(fileobj=mem, mode='w') as archive:
        for name, content in files:
            info = tarfile.TarInfo(name)
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))
    return mem.getvalue()


class EnigmaV5SatelliteTests(unittest.TestCase):
    def test_read_v5_satellite_and_fields(self):
        rows, tps = parse_enigma_lamedb(SAT_V5)
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(tps), 1)
        self.assertEqual(rows[0]['name'], 'Radio, One')
        self.assertEqual(rows[0]['tvg_id'], 'dvb:01a40000:0001:0002:00ab')
        self.assertEqual(rows[0]['attrs']['frequency_mhz'], 12345)
        self.assertEqual(rows[0]['attrs']['polarization'], 'V')
        self.assertEqual(rows[0]['attrs']['favorite_state'], 'unknown')

    def test_standalone_read_and_report_are_read_only_private(self):
        with tempfile.TemporaryDirectory() as dir:
            path = Path(dir, 'lamedb5')
            path.write_bytes(SAT_V5)
            self.assertEqual(parse_enigma_lamedb(path.read_bytes())[0][0]['name'], 'Radio, One')
            report = inspect_channel_source(path)
            self.assertTrue(report['supported'])
            self.assertEqual(report['schema_version'], 'lamedb v5')
            self.assertEqual(report['diagnostic_code'], 'VERIFIED_READ')
            self.assertNotIn('Radio, One', format_report(report))
            self.assertNotIn('Provider', format_report(report))
            self.assertEqual(path.read_bytes(), SAT_V5)

    def test_v5_tar_and_bouquets(self):
        bouquet = b'#NAME Radio\n#SERVICE 1:0:2:ab:1:2:01a40000:0:0:0:\n'
        files = [('enigma_db/lamedb5', SAT_V5),
                 ('enigma_db/userbouquet.mylist.radio', bouquet)]
        with tempfile.TemporaryDirectory() as dir:
            path = Path(dir, 'backup.tar')
            raw = backup(files)
            path.write_bytes(raw)
            rows, meta = inspect_backup(path)
            self.assertEqual(rows[0]['attrs']['favorite_state'], 'yes')
            self.assertEqual(meta['schema_version'], '5')
            from src.devices.device_import import load_device_file
            self.assertTrue(load_device_file(path)[0][0]['favorite'])
            report = inspect_channel_source(path)
            self.assertEqual(report['schema_version'], 'lamedb v5')
            self.assertTrue(report['supported'])
            self.assertEqual(path.read_bytes(), raw)

    def test_reject_cable_terrestrial_duplicate_and_dangling(self):
        forms = [
            SAT_V5.replace(b',s:12345', b',c:12345'),
            SAT_V5.replace(b',s:12345', b',t:12345'),
            SAT_V5 + SAT_V5.splitlines()[-1] + b'\n',
            SAT_V5.replace(b's:00ab:01a40000:0001:0002', b's:00ab:01a40000:0003:0002'),
            SAT_V5 + b'x:unsupported\n',
        ]
        for item in forms:
            with self.subTest(sample=item[-20:]):
                with self.assertRaises(ValueError):
                    parse_enigma_lamedb(item)

    def test_non_satellite_v5_has_explicit_diagnostic(self):
        with tempfile.TemporaryDirectory() as dir:
            path = Path(dir, 'lamedb5')
            path.write_bytes(SAT_V5.replace(b',s:12345000', b',c:12345000'))
            report = inspect_channel_source(path)
            self.assertFalse(report['supported'])
            self.assertEqual(report['diagnostic_code'], 'UNSUPPORTED_SCHEMA_VARIANT')
            self.assertNotIn('Radio, One', format_report(report))

    def test_reject_ambiguous_v4_v5_backup(self):
        with tempfile.TemporaryDirectory() as dir:
            path = Path(dir, 'backup.tar')
            path.write_bytes(backup([('enigma_db/lamedb', SAT_V5),
                                     ('enigma_db/lamedb5', SAT_V5)]))
            with self.assertRaises(ValueError):
                inspect_backup(path)

    def test_limit_rejected(self):
        with self.assertRaisesRegex(ValueError, 'satırı boyut'):
            parse_enigma_lamedb(SAT_V5 + b'x' * 8193)


if __name__ == '__main__':
    unittest.main()
