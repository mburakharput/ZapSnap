"""Regression checks for consistent modern scrollbars and accessible long pages."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]

class ScrollbarContractTests(unittest.TestCase):
    def test_both_themes_define_scroll_states(self):
        source = (ROOT / 'src/ui/qt_design.py').read_text(encoding='utf-8')
        tree = ast.parse(source)
        palettes = next(node.value for node in tree.body
                        if isinstance(node, ast.Assign) and any(
                            isinstance(target, ast.Name) and target.id == 'PALETTES'
                            for target in node.targets))
        for theme in palettes.values:
            names = {kw.arg for kw in theme.keywords}
            self.assertTrue({'scroll_track','scroll_thumb','scroll_hover','scroll_press'} <= names)
        for part in ('QScrollBar::handle:vertical:hover',
                     'QScrollBar::handle:vertical:pressed',
                     'QScrollBar::handle:horizontal:hover',
                     'QScrollBar::add-page:vertical',
                     'QListWidget#mainNavigation QScrollBar:vertical',
                     'QScrollArea#pageScrollArea'):
            self.assertIn(part, source)

    def test_scrolling_is_per_page_and_nav_does_not_move(self):
        source = (ROOT / 'src/ui/qt_app.py').read_text(encoding='utf-8')
        ast.parse(source)
        for part in ('QScrollArea()', "scroll.setObjectName('pageScrollArea')",
                     'scroll.setWidgetResizable(True)', 'scroll.setWidget(page)',
                     'return scroll, layout', 'self.nav.setVerticalScrollMode(',
                     'self.nav.setHorizontalScrollBarPolicy(',
                     'self.table.setVerticalScrollMode('):
            self.assertIn(part, source)

if __name__ == '__main__':
    unittest.main()
