import unittest
from dataclasses import dataclass

@dataclass
class Channel:
    name: str
    tvg_id: str = ""
    def identity(self):
        return "id:" + self.tvg_id.casefold() if self.tvg_id else "name:" + self.name.casefold()
from src.ui.qt_compare import compare_channels


class QtComparisonTests(unittest.TestCase):
    def test_duplicate_counts_and_names(self):
        left = [Channel('Alpha', tvg_id='a'), Channel('Alpha', tvg_id='a'), Channel('Beta', tvg_id='b')]
        right = [Channel('Alpha', tvg_id='a'), Channel('Gamma', tvg_id='c')]
        found = compare_channels(left, right)
        self.assertEqual(found['current'], 3)
        self.assertEqual(found['other'], 2)
        self.assertEqual(found['common'], 1)
        self.assertCountEqual(found['only_current'], ['Alpha', 'Beta'])
        self.assertEqual(found['only_other'], ['Gamma'])

    def test_identical_lists(self):
        rows = [Channel('One'), Channel('Two')]
        result = compare_channels(rows, rows)
        self.assertEqual(result['common'], 2)
        self.assertFalse(result['only_current'])
        self.assertFalse(result['only_other'])
