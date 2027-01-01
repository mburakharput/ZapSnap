import copy
import csv
import io
import unittest
from types import SimpleNamespace
from src.satellites.transponders import parse_transponders,matching_rows
from src.satellites.rf_audit import (audit_channels,rf_orbit,rf_band,channel_orbit,
                                     export_audit_csv,code_label,FEC,MODULATION)

XML=b'''<satellites>
<sat name="42.0E Ku-band Example 4A" position="420"><transponder frequency="12000000" symbol_rate="27500000" polarization="0" system="1" fec_inner="3" modulation="2"/>
<transponder frequency="12100000" symbol_rate="30000000" polarization="1" system="1" is_id="5"/>
<transponder frequency="12200000" symbol_rate="30000000" polarization="0" system="1" is_id="1"/>
<transponder frequency="12200000" symbol_rate="30000000" polarization="0" system="1" is_id="2"/></sat>
<sat name="42.0E C-band Example 4A" position="421"><transponder frequency="4000000" symbol_rate="20000000" polarization="0" system="0"/></sat>
<sat name="28.2E Astra 2E" position="282"><transponder frequency="12000000" symbol_rate="27500000" polarization="0" system="1"/></sat>
</satellites>'''


def channel(**fields):
    attrs=dict(orbital_position='42.0E',frequency_mhz=12000,symbol_rate=27500,polarization='H',delivery_system='DVB-S2')
    attrs.update(fields)
    return SimpleNamespace(name='=Test',attrs=attrs)


class RfAuditTests(unittest.TestCase):
    def setUp(self):self.catalog=parse_transponders(XML).rows

    def test_orbit_band_and_raw_code(self):
        self.assertEqual((rf_orbit(self.catalog[4]),self.catalog[4].position,rf_band(self.catalog[4])),(420,421,'C'))
        self.assertEqual(rf_orbit(self.catalog[5]),282)
        self.assertEqual(channel_orbit({'satellite':'Astra 2E'}),None)
        self.assertEqual(channel_orbit({'satellite':'ASTRA 19.2E'}),192)
        self.assertEqual(channel_orbit({'orbital_position_tenths':-130}),-130)
        self.assertIsNone(channel_orbit({'orbital_position':'42E','satellite':'28.2E'}))

    def test_exact_near_missing_and_non_sat(self):
        channels=[channel(),channel(frequency_mhz='12001',symbol_rate=27400),channel(frequency_mhz=13000),
                  channel(orbital_position='',satellite='Astra 2E'),channel(delivery_system='DVB-C')]
        before=copy.deepcopy(channels)
        rows=audit_channels(channels,self.catalog)
        self.assertEqual([r.status for r in rows],['exact','near','no_match','missing','non_satellite'])
        self.assertEqual(channels,before)

    def test_stream_identity_and_ambiguity(self):
        rows=audit_channels([channel(frequency_mhz=12100,symbol_rate=30000,polarization='V'),
                             channel(frequency_mhz=12200,symbol_rate=30000),
                             channel(frequency_mhz=12200,symbol_rate=30000,is_id=2),
                             channel(frequency_mhz=12200,symbol_rate=30000,is_id=8)],self.catalog)
        self.assertEqual([r.status for r in rows],['stream_unknown','ambiguous','exact','no_match'])

    def test_invalid_values_and_conflicting_system(self):
        rows=audit_channels([channel(symbol_rate='NaN'),channel(frequency_mhz=True),
                             channel(orbital_position='42E',orbital_position_tenths=282),
                             channel(system='DVB-S')],self.catalog)
        self.assertEqual([r.status for r in rows],['missing','missing','missing','no_match'])
        with self.assertRaises(ValueError):audit_channels([],self.catalog,frequency_tolerance_khz=10001)

    def test_search_and_csv(self):
        self.assertEqual(code_label('3',FEC),'3/4')
        self.assertEqual(code_label('2',MODULATION),'8PSK')
        self.assertEqual(len(tuple(matching_rows(self.catalog,search='3/4 8psk'))),1)
        self.assertEqual(len(tuple(matching_rows(self.catalog,search='is_id=5'))),1)
        report=list(csv.DictReader(io.StringIO(export_audit_csv(audit_channels([channel()],self.catalog)))))
        self.assertEqual((report[0]['channel'],report[0]['frequency_khz'],report[0]['status']),("'=Test",'12000000','exact'))

    def test_suggest_rf_updates_only_unique_near_matches(self):
        from src.satellites.rf_audit import suggest_rf_updates
        rows = audit_channels([channel(frequency_mhz='12000'), channel(frequency_mhz='12001')], self.catalog)
        suggestions = suggest_rf_updates(rows)
        self.assertEqual(len(suggestions), 1)
        s = suggestions[0]
        self.assertEqual(s.old_frequency_khz, 12001000)
        self.assertEqual(s.new_frequency_khz, 12000000)
        self.assertEqual(s.system, 'DVB-S2')
