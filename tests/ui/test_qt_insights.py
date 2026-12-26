import unittest
from dataclasses import dataclass
from src.ui.qt_insights import analyze_channels, render_analysis


@dataclass
class ChannelSample:
    name: str
    group: str = ''
    url: str = ''
    tvg_id: str = ''
    favorite: bool = False


class InsightsTests(unittest.TestCase):
    def test_empty(self):
        report = analyze_channels([])
        self.assertEqual(report['total'], 0)
        self.assertEqual(report['duplicates'], [])
        self.assertIn('Toplam kanal: 0', render_analysis(report))

    def test_duplicates_are_only_reported(self):
        channels = [ChannelSample('A', 'Haber', 'https://a', favorite=True),
                    ChannelSample('B', 'Haber', 'https://a'),
                    ChannelSample('C', 'Spor', 'https://c')]
        before = repr(channels)
        report = analyze_channels(channels)
        self.assertEqual(report['total'], 3)
        self.assertEqual(report['favorites'], 1)
        self.assertEqual(report['groups'][0], ('Haber', 2))
        self.assertEqual(report['duplicate_count'], 1)
        self.assertIn('stream_url', report['duplicates'][0]['evidence'])
        self.assertEqual(repr(channels), before)

    def test_bad_limit(self):
        with self.assertRaises(ValueError):
            analyze_channels([], sample_limit=0)


if __name__ == '__main__':
    unittest.main()
