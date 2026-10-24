import unittest,tempfile,json
from pathlib import Path
import kanal_editor_v04 as m
DATA=Path(__file__).resolve().parent/'Turksat_42E_Tum_Kayitlar_v03.json'
class Tests(unittest.TestCase):
 def test_dataset(self):
  a=m.load_file(DATA);self.assertEqual(len(a),753)
  self.assertEqual(sum(m.encryption_info(c)[0]=='Şifresiz' for c in a),477)
  self.assertEqual(sum(m.encryption_info(c)[0]=='Şifreli' for c in a),274)
  self.assertEqual(sum(m.encryption_info(c)[0]=='Bilinmiyor' for c in a),2)
  self.assertEqual(sum(m.format_quality(c)[0]=='Radyo' for c in a),213)
  self.assertTrue(any(m.encryption_info(c)[1]=='BISS' for c in a))
  self.assertTrue(any(m.satellite_display(c)=='Türksat 3A' for c in a))
 def test_round_trip(self):
  a=m.load_file(DATA)
  with tempfile.TemporaryDirectory() as d:
   for ext in ('json','csv'):
    p=Path(d)/('test.'+ext)
    m.save_file(p,a)
    b=m.load_file(p)
    self.assertEqual(len(a),len(b))
    self.assertEqual(a[250].attrs,b[250].attrs)
 def test_unknown(self):
  c=m.Channel('TEST',attrs={'encryption':'', 'broadcast_format':'RD'})
  self.assertEqual(m.encryption_info(c),('Bilinmiyor','Belirtilmemiş'))
  self.assertEqual(m.format_quality(c)[0],'Radyo')
if __name__=='__main__': unittest.main(verbosity=2)
