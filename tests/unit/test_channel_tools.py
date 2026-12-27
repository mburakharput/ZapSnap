"""Safe side-effect-free batch edit, advanced search and sort regressions."""
import importlib.util
import sys
import unittest
from dataclasses import dataclass, field
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from src.channels import zapsnap_channel_tools as tools


@dataclass
class Channel:
    name:str
    group:str=''
    tvg_id:str=''
    url:str=''
    logo:str=''
    favorite:bool=False
    attrs:dict=field(default_factory=dict)


class AdvancedSearch(unittest.TestCase):
    def test_plain_terms_and_phrase(self):
        terms=tools.parse_search('TRT "Haber HD"')
        self.assertTrue(tools.matches_query(terms, {'name':'TRT Haber HD'}))
        self.assertFalse(tools.matches_query(terms, {'name':'TRT Spor HD'}))

    def test_field_filter_and_negation(self):
        terms=tools.parse_search('kategori:Haber kalite:HD -favori:hayır')
        self.assertTrue(tools.matches_query(terms,{'group':'Haber','quality':'HD','favorite':'evet'}))
        self.assertFalse(tools.matches_query(terms,{'group':'Haber','quality':'HD','favorite':'hayır'}))

    def test_turkish_aliases_and_quotes(self):
        terms=tools.parse_search('ülke:"Türkiye" uydu:"Türksat 42E" şifre:şifresiz')
        self.assertTrue(tools.matches_query(terms,{'country':'Türkiye','satellite':'Türksat 42E','encryption':'Şifresiz'}))

    def test_bad_field_and_unclosed_quote_are_rejected(self):
        for query in ('what:abc','ad:', 'ad:"unfinished','-' ,'a '*30):
            with self.subTest(query=query),self.assertRaises(ValueError):
                tools.parse_search(query)

    def test_query_length_is_bounded(self):
        with self.assertRaises(ValueError):tools.parse_search('a'*513)


class BulkEditor(unittest.TestCase):
    def setUp(self):
        self.items=[Channel('TRT 1',group='Ulusal',favorite=True),Channel('TRT Haber',group='Haber'),Channel('TRT Spor',group='Spor')]

    def test_multiple_fields_single_preview(self):
        proposal,changes=tools.bulk_preview(self.items,[0,2],group='Yeni',name_prefix='HD ',favorite='no')
        self.assertEqual(len(changes),2)
        self.assertEqual([x.name for x in proposal],['HD TRT 1','TRT Haber','HD TRT Spor'])
        self.assertEqual(proposal[0].group,'Yeni')
        self.assertFalse(proposal[0].favorite)
        self.assertEqual(self.items[0].name,'TRT 1')
        self.assertEqual(self.items[0].group,'Ulusal')

    def test_unchanged_preview_returns_no_changes(self):
        proposal,changes=tools.bulk_preview(self.items,[0],favorite='keep')
        self.assertEqual(changes,[])
        self.assertEqual(proposal,self.items)
        self.assertIsNot(proposal,self.items)

    def test_invalid_selection_does_not_touch_input(self):
        for indices in ([0,0],[-1],[3],[]):
            with self.subTest(indices=indices),self.assertRaises(ValueError):tools.bulk_preview(self.items,indices,group='Yeni')
        self.assertEqual(self.items[0].group,'Ulusal')

    def test_logo_validation(self):
        for url in ('file:///etc/passwd','https://user:secret@example.com/logo','javascript:alert(1)'):
            with self.subTest(url=url),self.assertRaises(ValueError):tools.bulk_preview(self.items,[0],logo=url)
        proposal,_=tools.bulk_preview(self.items,[0],logo='https://example.com/logo.png')
        self.assertEqual(proposal[0].logo,'https://example.com/logo.png')

    def test_bad_name_prefix_does_not_mutate(self):
        with self.assertRaises(ValueError):tools.bulk_preview(self.items,[1],name_prefix='\n')
        self.assertEqual(self.items[1].name,'TRT Haber')


class Sorting(unittest.TestCase):
    def setUp(self):
        self.items=[Channel('Z',group='Spor'),Channel('B',group='Diğer'),Channel('A',group='Haber'),Channel('C',group='Diğer')]

    def test_priority_preserves_unknown_group_order(self):
        proposal,changed=tools.sort_preview(self.items,'tv')
        self.assertEqual([x.name for x in proposal],['A','Z','B','C'])
        self.assertGreater(changed,0)
        self.assertEqual([x.name for x in self.items],['Z','B','A','C'])

    def test_name_and_custom(self):
        self.assertEqual([c.name for c in tools.sort_preview(self.items,'name_asc')[0]],['A','B','C','Z'])
        self.assertEqual([c.name for c in tools.sort_preview(self.items,'name_desc')[0]],['Z','C','B','A'])
        self.assertEqual([c.name for c in tools.sort_preview(self.items,'custom',custom_categories=['Spor','Haber'])[0]],['Z','A','B','C'])

    def test_favorites_are_stable(self):
        self.items[1].favorite=True
        self.items[3].favorite=True
        proposal,_=tools.sort_preview(self.items,'favorites')
        self.assertEqual([x.name for x in proposal],['B','C','Z','A'])

    def test_invalid_sort_choice_rejected(self):
        with self.assertRaises(ValueError):tools.sort_preview(self.items,'remove-all')


class GUIContract(unittest.TestCase):
    def test_tools_wired_to_existing_unified_history(self):
        source=(ROOT/'legacy/zapsnap_app.py').read_text(encoding='utf-8')
        self.assertIn("('Toplu Düzenle…',self.bulk_edit)",source)
        self.assertIn("('Akıllı Sıralama…',self.smart_sort)",source)
        self.assertIn('self._record_channel_edit()',source)
        self.assertIn('matches_query(terms,fields)',source)
        self.assertIn('self._commit_preferences(preferences,defer_history=True)',source)

if __name__=='__main__': unittest.main()
