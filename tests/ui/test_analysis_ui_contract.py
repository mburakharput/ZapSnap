"""Headless regression checks for read-only report integration and bounded output."""
import ast
import unittest
from pathlib import Path
from dataclasses import dataclass, field
from src.channels.zapsnap_analysis import duplicate_candidates, list_changes
from src.recovery.zapsnap_history import EditHistory

ROOT = Path(__file__).resolve().parents[2]

@dataclass
class Channel:
    name: str
    tvg_id: str = ''
    url: str = ''
    attrs: dict = field(default_factory=dict)

    def identity(self):
        return ('id:' + self.tvg_id.casefold()) if self.tvg_id else 'name:' + self.name.casefold()


class AnalysisUiContract(unittest.TestCase):
    def test_analysis_is_read_only(self):
        before = [Channel('A', '1'), Channel('B', '2')]
        current = [Channel('B', '2'), Channel('A', '1'), Channel('A', '3')]
        result = list_changes(before, current)
        candidates = duplicate_candidates(current)
        self.assertEqual(len(before), 2)
        self.assertEqual(len(current), 3)
        self.assertEqual(result['added'], ['id:3'])
        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0]['evidence'], ['name'])

    def test_duplicate_report_is_bounded_even_with_many_matches(self):
        channels = [Channel('Repeated', str(i)) for i in range(1000)]
        candidates = duplicate_candidates(channels, limit=35)
        self.assertLessEqual(len(candidates), 35)
        self.assertTrue(all(x['review_required'] for x in candidates))
        with self.assertRaises(ValueError):
            duplicate_candidates(channels, limit=0)

    def test_template_undo_redo_branches(self):
        templates = EditHistory(['Haber', 'Spor'])
        templates.record(['Spor', 'Haber'])
        self.assertEqual(templates.undo(), ['Haber', 'Spor'])
        self.assertEqual(templates.redo(), ['Spor', 'Haber'])
        self.assertEqual(templates.undo(), ['Haber', 'Spor'])
        templates.record(['Haber', 'Çocuk'])
        self.assertFalse(templates.can_redo)

    def test_ui_has_both_reports_and_unified_template_history(self):
        source = (ROOT / 'legacy/zapsnap_app.py').read_text(encoding='utf-8')
        ast.parse(source)
        for name in ('show_change_report', 'show_duplicate_report',
                     'undo_category_template', 'redo_category_template'):
            self.assertIn('def ' + name + '(self', source)
        self.assertIn('analysis_baseline=deepcopy(new)', source)
        self.assertIn('self.analysis_baseline=deepcopy(self.channels)', source)
        self.assertIn("self._commit_preferences({'template': list(cats)})", source)
        self.assertIn("'template': CONFIG_PATH", source)
        self.assertNotIn('self.template_history', source)

if __name__ == '__main__':
    unittest.main()
