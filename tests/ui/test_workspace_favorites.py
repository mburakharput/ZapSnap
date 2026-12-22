"""Regression tests for sidebar views and non-destructive favorite sorting."""
import sys
import unittest
from dataclasses import dataclass, field
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from src.favorites.zapsnap_favorites import KEY
from src.ui.zapsnap_workspace import sidebar_entries, visible_in_view, sort_named_favorites

@dataclass
class MockChannel:
    name: str
    group: str = 'TV'
    favorite: bool = False
    attrs: dict = field(default_factory=dict)

class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.rows=[
            MockChannel('Zebra',attrs={KEY:'Aile|Spor'}),
            MockChannel('Leave Alone',group='Haber'),
            MockChannel('Alpha',favorite=True,attrs={KEY:'Aile'}),
            MockChannel('Other',group='Haber',favorite=True),
            MockChannel('Bravo',attrs={KEY:'Aile'}),
        ]

    def test_sidebar_counts_and_names(self):
        entries=sidebar_entries(self.rows,['TV','Haber'])
        self.assertEqual([(k,v) for k,v,_ in entries],
            [('all',''),('default',''),('category','TV'),('category','Haber'),
             ('heading',''),('named','Aile'),('named','Spor')])
        self.assertIn('(3)',entries[-2][2])
        self.assertIn('(2)',entries[1][2])

    def test_views(self):
        self.assertEqual([c.name for c in self.rows if visible_in_view(c,('named','aile'))],
                         ['Zebra','Alpha','Bravo'])
        self.assertEqual([c.name for c in self.rows if visible_in_view(c,('category','Haber'))],
                         ['Leave Alone','Other'])
        self.assertFalse(visible_in_view(self.rows[0],('heading','')))

    def test_sort_keeps_non_members_in_place(self):
        after,changed=sort_named_favorites(self.rows,'Aile')
        self.assertEqual([c.name for c in after],
                         ['Alpha','Leave Alone','Bravo','Other','Zebra'])
        self.assertEqual(changed,3)
        self.assertEqual([c.name for c in self.rows],
                         ['Zebra','Leave Alone','Alpha','Other','Bravo'])
        self.assertEqual([c.name for c in after if visible_in_view(c,('named','Aile'))],
                         ['Alpha','Bravo','Zebra'])
        self.assertEqual(after[1],self.rows[1])
        self.assertEqual(after[3],self.rows[3])

    def test_sort_reverse_and_invalid(self):
        after,_=sort_named_favorites(self.rows,'Aile',reverse=True)
        self.assertEqual([c.name for c in after if visible_in_view(c,('named','Aile'))],
                         ['Zebra','Bravo','Alpha'])
        with self.assertRaises(ValueError): sort_named_favorites(self.rows,'Missing')
        with self.assertRaises(ValueError): sort_named_favorites(self.rows,'')

    def test_empty_groups(self):
        self.assertEqual([k for k,_,_ in sidebar_entries([MockChannel('A')],[])],['all','default'])

if __name__=='__main__': unittest.main()
