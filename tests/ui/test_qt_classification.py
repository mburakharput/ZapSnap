"""Qt classification adapter is independent of an installed Qt runtime."""
import csv
import io
import unittest
try:
    from legacy.zapsnap_app import Channel
    from src.ui.qt_classification import build_classification_report, classification_csv
    READY = True
except ImportError:
    READY = False


@unittest.skipUnless(READY, 'TkinterDnD bağımlılığı kurulmadı')
class QtClassificationTests(unittest.TestCase):
    def test_report_preserves_original(self):
        channels = [Channel(name='TRT 1', group='Diğer', url='http://example.com/live')]
        original = (channels[0].name, channels[0].group, channels[0].url)
        rows = build_classification_report(channels)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['Kanal'], 'TRT 1')
        self.assertEqual((channels[0].name, channels[0].group, channels[0].url), original)
        self.assertEqual(len(rows[0]), 5)

    def test_csv_escapes_values(self):
        channels = [Channel(name='Haber, "HD"', group='Diğer', url='http://example.com')]
        rows = build_classification_report(channels)
        result = list(csv.DictReader(io.StringIO(classification_csv(rows))))
        self.assertEqual(result[0]['Kanal'], 'Haber, "HD"')

    def test_empty(self):
        self.assertEqual(build_classification_report([]), [])
        self.assertEqual(len(classification_csv([]).splitlines()), 1)


if __name__ == '__main__':
    unittest.main()
