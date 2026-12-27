"""Conservative country and review matching; all tests use in-memory channels."""
from copy import deepcopy
import unittest
from legacy import zapsnap_app as app


class CountryAndReviewTests(unittest.TestCase):
    def category(self, name, group='İncelenecek'):
        return app.classification_state(app.Channel(name, group=group),
                                        app.DEFAULT_CATEGORIES)

    def test_exact_domestic_names_and_quality_variants(self):
        for name in ('TRT 1 HD', 'TRT HABER (HD)', 'TRT WORLD FHD',
                     'ATV AVRUPA', 'CNN TÜRK', 'TRT FM', 'TRT HABER RADYO',
                     'TRTSPOR UHD', 'TRTCOCUK SD', 'KANAL FIRAT HD'):
            with self.subTest(name=name):
                self.assertEqual(app.country_info(app.Channel(name))[0], 'Türkiye')
        self.assertEqual(app.country_info(app.Channel('TRT WORLD'))[0], 'Türkiye')
        self.assertEqual(self.category('TRT WORLD')[0], 'Haber Kanalları')

    def test_foreign_country_does_not_replace_content_category(self):
        for name, country, category in (
            ('BBC NEWS HD', 'Birleşik Krallık', 'Haber Kanalları'),
            ('RUSSIA 1 HD', 'Rusya', 'Genel Kanallar'),
            ('AL JAZEERA INTERNATINAL HD', 'Katar', 'Haber Kanalları'),
            ('BRT 1', 'KKTC', 'Yerel Kanallar'),
            ('TV5 MONDE EUROPE HD', 'Fransa', 'Genel Kanallar'),
            ('TV 5', 'Türkiye', 'Genel Kanallar'),
            ('TÜRKMENELİ TV', 'Irak', 'Genel Kanallar'),
        ):
            with self.subTest(name=name):
                self.assertEqual(app.country_info(app.Channel(name))[0], country)
                self.assertEqual(self.category(name)[0], category)

    def test_unknown_country_never_inferred_from_language_or_satellite(self):
        for name in ('TRT UNKNOWN', 'Konya TV', 'Türk Haber Spor TV',
                     'English Channel', 'BBC HD NEWS', 'ABC', 'ITV', 'TV1'):
            with self.subTest(name=name):
                channel = app.Channel(name, attrs={'satellite': 'Türksat 4A',
                                                   'provider': 'TRT', 'language': 'tr'})
                self.assertEqual(app.country_info(channel)[0], 'Belirlenmedi')

    def test_country_metadata_and_user_preference_keep_priority(self):
        channel = app.Channel('TRT 1 HD', attrs={'country': 'Germany'})
        self.assertEqual(app.country_info(channel), ('Almanya', 'Dosyadan'))
        key = app.category_override_key(channel)
        self.assertEqual(app.country_info(channel, {key: 'TR'}),
                         ('Türkiye', 'Kullanıcı tercihi'))
        self.assertEqual(app.country_info(channel, {key: 'Belirlenmedi'}),
                         ('Belirlenmedi', 'Kullanıcı tercihi'))
        channel.attrs['country'] = 'Custom region'
        self.assertEqual(app.country_info(channel)[0], 'Custom region')

    def test_unknown_metadata_falls_back_to_exact_directory(self):
        for country in ('unknown', 'Bilinmiyor', 'Belirlenmedi', '?', '—', 'N/A', ''):
            with self.subTest(country=country):
                channel = app.Channel('TRT 1', attrs={'country': country})
                self.assertEqual(app.country_info(channel)[0], 'Türkiye')

    def test_review_aliases_are_exact_and_not_user_verified(self):
        for alias, target in app.CHANNEL_ALIASES.items():
            with self.subTest(alias=alias):
                result = self.category(alias + ' HD')
                self.assertEqual(result[0], self.category(target)[0])
                self.assertEqual(result[2], 'Sözlük')
        for name in ('TRT1 EXTRA', 'BBC HD NEWS', 'MINIKA EXTRA',
                     'BEIN SPORTS 1 EXTRA', 'ABC', 'ITV', 'TV1'):
            with self.subTest(name=name):
                self.assertEqual(self.category(name)[2], 'İncele')
        self.assertEqual(self.category('TRT1 EXTRA')[0], 'İncelenecek')

    def test_review_matches_remain_bounded(self):
        self.assertEqual(self.category('SEMERKAND HD TV')[0], 'Dini Kanallar')
        for name in ('TV 5 EXTRA', 'TV5 MONDE EUROPE EXTRA', 'SEMERKAND HD UNKNOWN TV'):
            with self.subTest(name=name):
                self.assertEqual(self.category(name)[0], 'İncelenecek')
        self.assertEqual(app.country_info(app.Channel('TV 5 EXTRA'))[0], 'Belirlenmedi')

    def test_quality_labels_only_removed_at_end(self):
        self.assertEqual(app.category_name_key('BBC News (Full HD)'), 'bbc news')
        self.assertEqual(app.category_name_key('BBC NEWS HD SD'), 'bbc news')
        self.assertEqual(app.category_name_key('BBC HD NEWS'), 'bbc hd news')
        self.assertEqual(app.category_name_key('TRT1HD'), 'trt1hd')
        self.assertEqual(app.category_name_key('HDKARADENİZ'), 'hdkaradeniz')

    def test_conflicting_genres_do_not_fall_through_to_family(self):
        self.assertEqual(self.category('MINIKA HABER SPOR')[0], 'İncelenecek')
        self.assertEqual(self.category('MINIKA EXTRA')[0], 'İncelenecek')
        self.assertEqual(self.category('Konya Spor TV')[0], 'Spor Kanalları')
        self.assertEqual(self.category('Konya TV')[0], 'Yerel Kanallar')

    def test_user_category_and_verification_survive_alias_resolution(self):
        channel = app.Channel('TRT1', group='İncelenecek')
        key = app.category_override_key(channel)
        result = app.classification_state(channel, app.DEFAULT_CATEGORIES,
                                           {key: 'Belgesel'})
        self.assertEqual(result[0], 'Belgesel')
        result = app.classification_state(
            channel, app.DEFAULT_CATEGORIES,
            verified={app.verification_key(channel): {'category': 'Belgesel'}})
        self.assertEqual(result, ('Belgesel', 'Elle doğrulandı', 'Onaylı'))

    def test_classification_is_read_only(self):
        channel = app.Channel('TRT1 HD', group='İncelenecek',
                              attrs={'country': 'unknown', 'bouquets': ['Favoriler']})
        before = deepcopy(app.asdict(channel))
        for _ in range(2):
            app.country_info(channel)
            app.classification_state(channel, app.DEFAULT_CATEGORIES)
            app.scope_info(channel)
        self.assertEqual(app.asdict(channel), before)

    def test_directory_countries_available_as_filters(self):
        expected = {country for country, _ in app.FOREIGN_DIRECTORY.values()}
        expected.update(app.REPORT_COUNTRIES.values())
        expected.update(app.V045_COUNTRIES.values())
        expected.update(app.DOMESTIC_COUNTRIES.values())
        self.assertTrue(expected.issubset(set(app.REGION_OPTIONS)))


if __name__ == '__main__':
    unittest.main()
