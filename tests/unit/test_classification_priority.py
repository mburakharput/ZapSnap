"""Regression tests for non-destructive, conservative classification priorities."""
import unittest
from legacy import zapsnap_app as app


class ClassificationPriorityTests(unittest.TestCase):
    def category(self, name):
        return app.guess_category(app.Channel(name), app.DEFAULT_CATEGORIES)[0]

    def test_content_type_overrides_city_hint(self):
        self.assertEqual(self.category('Konya Spor TV'), 'Spor Kanalları')
        self.assertEqual(self.category('Trabzon Haber TV'), 'Haber Kanalları')

    def test_local_channel_without_genre_hint(self):
        self.assertEqual(self.category('Konya TV'), 'Yerel Kanallar')

    def test_ambiguous_genres_do_not_force_city(self):
        self.assertNotEqual(self.category('Konya Haber Spor TV'), 'Yerel Kanallar')


if __name__ == '__main__':
    unittest.main()
