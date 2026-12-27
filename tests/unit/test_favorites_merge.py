"""Read-only merge decisions and reversible named favorites."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import types
import tkinter as tk
try:
    import tkinterdnd2
except ImportError:
    sys.modules['tkinterdnd2'] = types.SimpleNamespace(DND_FILES='DND_Files', COPY='copy', REFUSE_DROP='refuse_drop', TkinterDnD=types.SimpleNamespace(Tk=tk.Tk))
from legacy.zapsnap_app import Channel, save_file, load_file
from src.favorites.zapsnap_favorites import (KEY, validate_name, groups_for, available_groups,
                               edit_membership, rename_group)
from src.favorites.zapsnap_merge import plan_merge, resolve_merge
from src.recovery.zapsnap_history import EditHistory


class Favorites(unittest.TestCase):
    def setUp(self):
        self.channels = [Channel('TRT 1', tvg_id='id1'), Channel('TRT Spor', tvg_id='id2')]

    def test_multi_list_round_trip_json_csv_m3u(self):
        proposed, count = edit_membership(self.channels, [0, 1], 'Aile', add=True)
        proposed, count2 = edit_membership(proposed, [0], 'Haber', add=True)
        self.assertEqual((count, count2), (2, 1))
        self.assertEqual(groups_for(proposed[0]), ('Aile', 'Haber'))
        self.assertEqual(available_groups(proposed), ['Aile', 'Haber'])
        self.assertNotIn(KEY, self.channels[0].attrs)
        with tempfile.TemporaryDirectory() as temp:
            for suffix in ('.json', '.csv'):
                path = Path(temp) / ('test'+suffix)
                save_file(path, proposed)
                self.assertEqual(groups_for(load_file(path)[0]), ('Aile', 'Haber'))
            # M3U requires URLs; custom tags can survive ZapSnap round trip.
            for ch in proposed: ch.url = 'https://example.invalid/stream'
            path = Path(temp) / 'test.m3u'
            save_file(path, proposed)
            self.assertEqual(groups_for(load_file(path)[0]), ('Aile', 'Haber'))

    def test_undo_redo_and_rename(self):
        history = EditHistory(self.channels)
        proposed, _ = edit_membership(self.channels, [0], 'Aile', add=True)
        history.record(proposed)
        renamed, n = rename_group(proposed, 'Aile', 'Çocuk')
        self.assertEqual(n, 1)
        history.record(renamed)
        self.assertEqual(groups_for(history.undo()[0]), ('Aile',))
        self.assertEqual(groups_for(history.redo()[0]), ('Çocuk',))
        deleted, n = edit_membership(renamed, [0], 'Çocuk', add=False)
        self.assertEqual((n,groups_for(deleted[0])), (1,()))

    def test_bad_names_indices_and_capacity(self):
        for name in ('', 'x|y', '../child', 'a,b', 'a'*41):
            with self.subTest(name=name),self.assertRaises(ValueError): validate_name(name)
        with self.assertRaises(ValueError): edit_membership(self.channels,[3],'Aile',add=True)
        with self.assertRaises(ValueError): edit_membership(self.channels,[0,0],'Aile',add=True)
        ch = self.channels[0]
        ch.attrs[KEY] = '|'.join('List'+str(i) for i in range(16))
        with self.assertRaises(ValueError): edit_membership([ch],[0],'Daha',add=True)


class Merge(unittest.TestCase):
    def setUp(self):
        self.old = [Channel('TRT 1',url='https://old',tvg_id='id1',favorite=True),
                    Channel('Kanal D',tvg_id='duplicate'),
                    Channel('Kanal D HD',tvg_id='duplicate')]
        self.new = [Channel('TRT 1',url='https://new',tvg_id='id1'),
                    Channel('Kanal D',url='https://a',tvg_id='duplicate'),
                    Channel('Kanal D HD',url='https://b',tvg_id='duplicate'),
                    Channel('Yeni',tvg_id='id2')]

    def test_conflicts_require_explicit_decisions(self):
        self.assertEqual(plan_merge(self.old,self.new), ['id:duplicate'])
        with self.assertRaises(ValueError): resolve_merge(self.old,self.new,{})
        with self.assertRaises(ValueError): resolve_merge(self.old,self.new,{'id:duplicate':'delete'})
        keep, summary = resolve_merge(self.old,self.new,{'id:duplicate':'keep'})
        self.assertEqual(len(keep),4)
        self.assertTrue(keep[0].favorite)
        self.assertEqual(keep[0].url,'https://new')
        self.assertEqual(self.old[0].url,'https://old')
        self.assertEqual(summary['added'],1)
        extra, summary = resolve_merge(self.old,self.new,{'id:duplicate':'append'})
        self.assertEqual(len(extra),6)
        self.assertEqual(summary['added'],3)

    def test_no_automatic_deletion_and_duplicate_suppression(self):
        copy = self.old + [Channel('Yeni',tvg_id='id2')]
        merged, summary = resolve_merge(copy,self.new,{'id:duplicate':'append'})
        self.assertEqual(len(merged),6)  # two reviewed incoming conflicts appended
        self.assertEqual(sum(ch.tvg_id=='id2' for ch in merged),1)

    def test_conflict_cap(self):
        old=[Channel('a',tvg_id=f'id{i}') for i in range(201)]
        fresh=[Channel('b',tvg_id=f'id{i}') for i in range(201)]*2
        with self.assertRaises(ValueError): plan_merge(old,fresh)

if __name__=='__main__': unittest.main()
