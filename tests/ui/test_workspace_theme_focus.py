"""Headless tests for shared palettes, workspace ancestor focus and UI wiring."""
import unittest
from pathlib import Path

from src.ui.zapsnap_theme import PALETTES, palette_for, panel_index


class Dummy:
    def __init__(self, master=None):
        self.master = master


class ThemeFocusTests(unittest.TestCase):
    def test_palette_defensive_copy_and_system(self):
        self.assertEqual(palette_for('system', True), PALETTES['dark'])
        self.assertEqual(palette_for('system', False), PALETTES['light'])
        choice = palette_for('dark')
        choice['ink'] = 'changed'
        self.assertNotEqual(palette_for('dark')['ink'], 'changed')

    def test_invalid_theme_refused(self):
        with self.assertRaises(ValueError):
            palette_for('unknown')

    def test_palette_has_the_same_complete_keys(self):
        self.assertEqual(set(PALETTES['light']), set(PALETTES['dark']))
        for mode in ('light','dark'):
            self.assertTrue(all(v.startswith('#') and len(v) == 7 for v in PALETTES[mode].values()))

    def test_focus_detects_descendant_panel_not_only_panel_root(self):
        root = Dummy()
        panels = [Dummy(root) for _ in range(3)]
        child = Dummy(Dummy(panels[2]))
        self.assertEqual(panel_index(child, panels), 2)
        self.assertEqual(panel_index(panels[0], panels), 0)
        self.assertEqual(panel_index(Dummy(root), panels), -1)
        self.assertEqual(panel_index(None, panels), -1)

    def test_theme_and_focus_wired(self):
        source = (Path(__file__).resolve().parents[2] / 'legacy/zapsnap_app.py').read_text(encoding='utf-8')
        for fragment in (
            'def refresh_system_theme(self):',
            'def show_keyboard_help(self, event=None):',
            "self.bind_all('<Shift-F6>',self._reverse_panel_focus)",
            "self.bind_all('<F1>',self.show_keyboard_help)",
            'def _theme_native_widgets(self, root, colors):',
            'def _theme_dialog(self, dialog):',
            'zapsnap_theme.panel_index(self.focus_get(),self.responsive_panels)',
            "('Sistem Temasını Yeniden Algıla',self.refresh_system_theme)",
        ):
            self.assertIn(fragment,source)

if __name__ == '__main__':
    unittest.main()
