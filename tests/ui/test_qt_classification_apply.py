"""Safe Qt classification application does not require a Qt runtime."""
import unittest
from src.channels.zapsnap_legacy_core import Channel
from src.ui.qt_channel_state import ChannelState
from src.ui.qt_classification import classification_proposal, TRUSTED_CONFIDENCES


def entry(name, old, new, confidence):
    return {'Kanal': name, 'Mevcut kategori': old,
            'Önerilen kategori': new, 'Güven düzeyi': confidence}


class ClassificationApplyTests(unittest.TestCase):
    def test_only_trusted_suggestions_by_default(self):
        state = ChannelState([Channel('A', group='Diğer'), Channel('B', group='Diğer')])
        rows = [entry('A', 'Diğer', 'Haber', 'Sözlük'),
                entry('B', 'Diğer', 'Spor', 'İncele')]
        proposed, changed, skipped = classification_proposal(state.snapshot(), rows)
        self.assertEqual((changed, skipped), (1, 1))
        self.assertEqual([c.group for c in proposed], ['Haber', 'Diğer'])
        self.assertFalse(state.dirty)
        self.assertTrue(state.apply_proposal(proposed))
        self.assertTrue(state.undo())
        self.assertEqual([c.group for c in state.channels], ['Diğer', 'Diğer'])
        self.assertTrue(state.redo())
        self.assertEqual(state.channels[0].group, 'Haber')

    def test_uncertain_requires_opt_in(self):
        c = Channel('A', group='Diğer', attrs={'satellite': 'Türksat'})
        proposed, changed, skipped = classification_proposal(
            [c], [entry('A', 'Diğer', 'Spor', 'İncele')], include_uncertain=True)
        self.assertEqual((changed, skipped), (1, 0))
        proposed[0].attrs['satellite'] = 'Other'
        self.assertEqual(c.attrs['satellite'], 'Türksat')

    def test_stale_report_must_be_regenerated(self):
        channels = [Channel('A', group='Haber')]
        with self.assertRaisesRegex(ValueError, 'yenileyin'):
            classification_proposal(channels, [entry('A', 'Diğer', 'Spor', 'Sözlük')])
        with self.assertRaisesRegex(ValueError, 'yenileyin'):
            classification_proposal(channels, [])

    def test_empty_and_no_change(self):
        self.assertEqual(classification_proposal([], []), ([], 0, 0))
        rows = [entry('A', 'Haber', 'Haber', 'Onaylı')]
        result = classification_proposal([Channel('A', group='Haber')], rows)
        self.assertEqual(result[1:], (0, 0))

    def test_unknown_confidence_is_skipped(self):
        self.assertEqual(TRUSTED_CONFIDENCES, {'Onaylı', 'Sözlük', 'Biçim'})
        p, changed, skipped = classification_proposal(
            [Channel('A', group='Diğer')], [entry('A', 'Diğer', 'Spor', 'Bilinmiyor')])
        self.assertEqual((changed, skipped), (0, 1))
        self.assertEqual(p[0].group, 'Diğer')

if __name__ == '__main__':
    unittest.main()
