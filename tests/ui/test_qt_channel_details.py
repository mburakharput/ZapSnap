import unittest
from types import SimpleNamespace
from src.ui.qt_details import describe_channel, display_value

class DetailTests(unittest.TestCase):
    def test_fields_and_sorted_device_metadata(self):
        channel = SimpleNamespace(name='TRT', group='Haber', tvg_id='trt',
            url='https://example.test', logo='', favorite=True,
            attrs={'z_sid': 42, 'a_freq': 11747, '_internal': 'hidden', 'missing': None})
        rows = describe_channel(channel)
        self.assertEqual(rows[0], ('Kanal adı', 'TRT'))
        self.assertIn(('Favori', 'Evet'), rows)
        self.assertEqual(rows[-2:], [('a_freq', '11747'), ('z_sid', '42')])
        self.assertNotIn('_internal', [name for name, _ in rows])

    def test_does_not_modify_device_data(self):
        attrs = {'fec': '3/4', 'pids': [1, 5]}
        channel = SimpleNamespace(name='TV', attrs=attrs)
        describe_channel(channel)
        self.assertEqual(attrs, {'fec': '3/4', 'pids': [1, 5]})

    def test_missing_and_hazardous_display_values(self):
        self.assertEqual(display_value(None), '—')
        self.assertEqual(display_value(False), 'Hayır')
        self.assertEqual(display_value('<img src=x onerror=alert(1)>'),
            '<img src=x onerror=alert(1)>')

    def test_contract_has_readonly_qt_widget_and_persistence(self):
        from pathlib import Path
        source = (Path(__file__).parents[2] / 'src/ui/qt_app.py').read_text(encoding='utf-8')
        for name in ('QDockWidget', 'details_tree.setEditTriggers',
                     'remember_table_layout', 'restore_editor_layout',
                     'Ctrl+D', 'channel_details_visible'):
            self.assertIn(name, source)
