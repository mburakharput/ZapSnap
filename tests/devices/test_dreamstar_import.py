import io
import tarfile
import tempfile
import unittest
from pathlib import Path
from src.devices.dreamstar_import import read_backup, parse_lamedb, inspect_backup

SAMPLE = b'eDVB services /4/\ntransponders\n01a40000:0001:0002\n\ts 12345000:27500000:1:3:420:0:0:1:0\n/\nend\nservices\n00ab:01a40000:0001:0002:2:7:0:0:0:0\nRadio\np:Provider\nend\n'

class ImportTests(unittest.TestCase):
    def archive(self, name, data=SAMPLE, kind=tarfile.REGTYPE):
        buf=io.BytesIO()
        with tarfile.open(fileobj=buf,mode='w') as t:
            m=tarfile.TarInfo(name);m.type=kind
            m.size=len(data) if kind==tarfile.REGTYPE else 0
            t.addfile(m,io.BytesIO(data) if m.size else None)
        return buf.getvalue()

    def test_units_and_identity(self):
        rows,tp=parse_lamedb(SAMPLE)
        self.assertEqual(rows[0]['tvg_id'],'dvb:01a40000:0001:0002:00ab')
        self.assertEqual(rows[0]['attrs']['frequency_mhz'],12345)
        self.assertEqual(rows[0]['attrs']['symbol_rate'],27500)
        self.assertEqual(rows[0]['attrs']['polarization'],'V')
        self.assertEqual(rows[0]['attrs']['broadcast_format'],'RD')
        self.assertEqual(rows[0]['attrs']['encryption'],'unknown')

    def test_dangling_and_truncated(self):
        for data in (SAMPLE.replace(b'00ab:01a40000:0001', b'00ab:01a40000:0003'), SAMPLE[:-5]):
            with self.assertRaises(ValueError):
                parse_lamedb(data)

    def test_paths_and_links_rejected(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            p=Path(folder)/'test.tar'
            for name,kind in [('../escape',tarfile.REGTYPE),('/escape',tarfile.REGTYPE),('C:escape',tarfile.REGTYPE),('link',tarfile.SYMTYPE)]:
                p.write_bytes(self.archive(name,kind=kind))
                with self.assertRaises(ValueError):read_backup(p)

    def test_duplicate_member_rejected(self):
        buf=io.BytesIO()
        with tarfile.open(fileobj=buf,mode='w') as t:
            for _ in range(2):t.addfile(tarfile.TarInfo('./same'))
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            p=Path(folder)/'test.tar';p.write_bytes(buf.getvalue())
            with self.assertRaises(ValueError):read_backup(p)

    def test_bouquet_matches_channel_without_writing_backup(self):
        bouquet = b'#NAME Favoriler\n#SERVICE 1:0:2:ab:1:2:01a40000:0:0:0:\n'
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf,mode='w') as archive:
            for name,data in [('enigma_db/lamedb',SAMPLE),
                              ('enigma_db/userbouquet.favourites.radio',bouquet)]:
                item=tarfile.TarInfo(name)
                item.size=len(data)
                archive.addfile(item,io.BytesIO(data))
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            p=Path(folder)/'backup.tar'
            original=buf.getvalue()
            p.write_bytes(original)
            rows, report=inspect_backup(p)
            self.assertEqual(rows[0]['attrs']['favorite_state'],'yes')
            self.assertEqual(rows[0]['attrs']['bouquets'],['Favoriler'])
            self.assertEqual(report['bouquets'][0]['matched_channels'],1)
            self.assertTrue(rows[0]['favorite'])
            # Exercise the actual application adapter, not only import metadata.
            from legacy.zapsnap_app import load_file, save_file
            channels=load_file(p)
            self.assertTrue(channels[0].favorite)
            for suffix in ('json','csv'):
                copy=Path(folder)/('working-copy.'+suffix)
                save_file(copy,channels)
                self.assertTrue(load_file(copy)[0].favorite)
                self.assertEqual(load_file(copy)[0].attrs['bouquets'],['Favoriler'])
            self.assertEqual(p.read_bytes(),original)

    def test_radio_bouquet_does_not_mark_other_channels_not_favorite(self):
        second = b'00ac:01a40000:0001:0002:1:8:0:0:0:0\nSecond TV\np:Provider\n'
        lamedb = SAMPLE.replace(b'p:Provider\nend\n', b'p:Provider\n'+second+b'end\n')
        bouquet = b'#NAME Radyo\n#SERVICE 1:0:2:ab:1:2:01a40000:0:0:0:\n'
        buffer=io.BytesIO()
        with tarfile.open(fileobj=buffer,mode='w') as archive:
            for name, data in [('enigma_db/lamedb', lamedb),
                               ('enigma_db/userbouquet.radio.radio', bouquet)]:
                member=tarfile.TarInfo(name)
                member.size=len(data)
                archive.addfile(member,io.BytesIO(data))
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            path=Path(folder)/'backup.tar'
            path.write_bytes(buffer.getvalue())
            rows,_=inspect_backup(path)
            self.assertEqual(rows[0]['attrs']['favorite_state'],'yes')
            self.assertEqual(rows[1]['attrs']['favorite_state'],'unknown')
            self.assertTrue(rows[0]['favorite'])
            self.assertFalse(rows[1].get('favorite',False))

    def test_unknown_bouquet_reference_fails_closed(self):
        bouquet=b'#NAME Favoriler\n#SERVICE 1:0:2:ffff:1:2:01a40000:0:0:0:\n'
        buf=io.BytesIO()
        with tarfile.open(fileobj=buf,mode='w') as archive:
            for name,data in [('enigma_db/lamedb',SAMPLE),
                              ('enigma_db/userbouquet.favourites.radio',bouquet)]:
                item=tarfile.TarInfo(name)
                item.size=len(data)
                archive.addfile(item,io.BytesIO(data))
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            p=Path(folder)/'backup.tar'
            p.write_bytes(buf.getvalue())
            with self.assertRaises(ValueError):
                inspect_backup(p)

    def test_read_only_and_missing_database(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            p=Path(folder)/'test.tar';original=self.archive('./enigma_db/lamedb');p.write_bytes(original)
            rows,report=inspect_backup(p)
            self.assertEqual(len(rows),1);self.assertEqual(p.read_bytes(),original)
            self.assertEqual(list(Path(folder).iterdir()),[p])
            p.write_bytes(self.archive('other'))
            with self.assertRaises(ValueError):inspect_backup(p)

if __name__=='__main__':unittest.main()

