"""Headless integration contracts; actual Windows rendering remains untested."""
import unittest
from pathlib import Path
SRC=(Path(__file__).resolve().parents[2]/'legacy/zapsnap_app.py').read_text(encoding='utf-8')
class ThemeContract(unittest.TestCase):
    def test_theme_menu_and_widgets(self):
        for feature in ('def _apply_theme(self):','def set_theme(self, name):',
                        "lambda:self.set_theme('dark')",'self.cat_list.configure(bg=surface',
                        "self.tree.tag_configure('odd',background=stripe)"):
            self.assertIn(feature,SRC)
    def test_panels_and_empty_favorites(self):
        for feature in ('def _remember_panel_widths(self, event=None):',
                        'def reset_panel_widths(self):','def create_empty():',
                        'def delete_empty():','def _all_named_favorites(self):'):
            self.assertIn(feature,SRC)
if __name__=='__main__':unittest.main()
