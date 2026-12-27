"""Column personalization, backwards compatibility and display sizing checks."""
import tempfile
import unittest
from pathlib import Path
from src.ui.zapsnap_columns import COLUMNS, normalize_layout, display_columns, shift_column
from src.ui.zapsnap_layout import initial_geometry, table_row_height
from src.ui.zapsnap_ui_settings import DEFAULT, read, write

class ColumnLayoutTests(unittest.TestCase):
    def test_default_columns(self):
        self.assertEqual(display_columns(list(COLUMNS), list(COLUMNS)), list(COLUMNS))

    def test_hidden_columns_and_custom_order(self):
        order=shift_column(COLUMNS, 'name', -1)
        shown=display_columns(['name','no','quality'],order)
        self.assertEqual(shown,['no','name','quality'])
        self.assertEqual(COLUMNS[2],'name')

    def test_cannot_hide_name_or_accept_unknown_keys(self):
        for visible in ([],['no'],['name','other'],['name','name']):
            with self.subTest(visible=visible), self.assertRaises(ValueError):
                normalize_layout(visible,list(COLUMNS))

    def test_reject_bad_order(self):
        for order in (['name'],['name']*len(COLUMNS),list(COLUMNS)+['other']):
            with self.subTest(order=order),self.assertRaises(ValueError):
                normalize_layout(['name'],order)

    def test_move_edge_noop(self):
        self.assertEqual(shift_column(COLUMNS,'no',-1),list(COLUMNS))
        self.assertEqual(shift_column(COLUMNS,'cas',1),list(COLUMNS))

    def test_persists_without_losing_favorites(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'ui.json'
            obj={**DEFAULT,'empty_favorites':['Spor'],'column_visible':['name','quality'],
                 'column_order':shift_column(COLUMNS,'name',-1)}
            write(path,obj)
            loaded=read(path)
            self.assertEqual(loaded['empty_favorites'],['Spor'])
            self.assertEqual(display_columns(loaded['column_visible'],loaded['column_order']),['name','quality'])

    def test_old_settings_gain_columns(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'old.json'
            path.write_text('{"theme":"dark","pane_widths":[180,310],"empty_favorites":[]}',encoding='utf-8')
            self.assertEqual(read(path)['column_order'],list(COLUMNS))

    def test_invalid_layout_does_not_mutate_disk(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'ui.json';write(path,DEFAULT)
            before=path.read_bytes()
            with self.assertRaises(ValueError):write(path,{**DEFAULT,'column_visible':['no']})
            self.assertEqual(before,path.read_bytes())

class LayoutSizingTests(unittest.TestCase):
    def test_normal_monitor(self):
        self.assertEqual(initial_geometry(1920,1080)[:2],(1330,790))

    def test_small_screen_fits(self):
        w,h,x,y=initial_geometry(800,600)
        self.assertLessEqual(w+x,800)
        self.assertLessEqual(h+y,600)

    def test_dpi_bounded(self):
        self.assertLess(table_row_height(1.0),table_row_height(2.0))
        self.assertLessEqual(table_row_height(3.5),54)

class UiWiringTests(unittest.TestCase):
    def test_keyboard_and_sizing_wired(self):
        source=(Path(__file__).resolve().parents[2]/'legacy/zapsnap_app.py').read_text(encoding='utf-8')
        for item in ("self.bind_all('<F6>',self._cycle_panel_focus)",
                     "self.bind_all('<Escape>',self._escape_search)",
                     "self.tree.bind('<Home>',self._focus_first_channel)",
                     'initial_geometry(self.winfo_screenwidth(),self.winfo_screenheight())',
                     'self._save_ui_preferences(column_visible=visible)'):
            with self.subTest(item=item):self.assertIn(item,source)

if __name__=='__main__':unittest.main()
