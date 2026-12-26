import csv
import io
import unittest
from src.channels.zapsnap_legacy_core import Channel
from src.channels.channel_view_export import channels_csv_report, channels_tsv, safe_cell


class ChannelViewExportTests(unittest.TestCase):
    def test_formula_injection_is_escaped(self):
        for value in ('=1+2', '+cmd', '-2+5', '@evil', '  =SUM(A1)', '\t=42', '\n+10'):
            with self.subTest(value=value):
                self.assertTrue(safe_cell(value).startswith("'"))

    def test_report_quotes_delimiters_and_unicode(self):
        rows = [Channel(name='TRT, \"Özel\"', group='Türkçe', url='https://example.test/x', favorite=True),
                Channel(name='=HYPERLINK(1,2)', group='spor')]
        data = list(csv.reader(io.StringIO(channels_csv_report(rows))))
        self.assertEqual(len(data), 3)
        self.assertEqual(data[1][0], 'TRT, "Özel"')
        self.assertEqual(data[1][4], 'Evet')
        self.assertEqual(data[2][0], "'=HYPERLINK(1,2)")

    def test_tsv_escapes_newlines_tabs(self):
        text = channels_tsv([Channel(name='A\tB\nC', group='Genel')])
        self.assertEqual(len(text.splitlines()), 2)
        self.assertEqual(len(text.splitlines()[1].split('\t')), 5)
        self.assertIn('A B C', text)

    def test_empty_selection_contains_only_headers(self):
        self.assertEqual(len(list(csv.reader(io.StringIO(channels_csv_report([]))))), 1)
