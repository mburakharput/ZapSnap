"""Structural checks for UI wiring when a display server isn't available."""
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
SOURCE=(ROOT/'legacy/zapsnap_app.py').read_text(encoding='utf-8')

class WorkspaceUiContract(unittest.TestCase):
    def test_named_list_available_in_sidebar(self):
        self.assertIn("self.sidebar_entries = sidebar_entries(self.channels, self.categories, self.ui_settings['empty_favorites'])", SOURCE)
        self.assertIn('if not visible_in_view(c,self.active_view):continue', SOURCE)
        self.assertIn('def sort_active_favorites(self):', SOURCE)
        self.assertIn('self._record_channel_edit()', SOURCE)

    def test_drag_disallowed_in_filtered_views(self):
        self.assertIn("if self.active_view != ('all', '') or self.search.get().strip()", SOURCE)
        self.assertIn("if abs(event.y-getattr(self,'_drag_start_y',event.y)) < 8: return", SOURCE)

    def test_search_keyboard_access(self):
        self.assertIn("self.bind_all('<Control-f>',self.focus_search)", SOURCE)
        self.assertIn('self.search_entry.focus_set()', SOURCE)

if __name__=='__main__': unittest.main()
