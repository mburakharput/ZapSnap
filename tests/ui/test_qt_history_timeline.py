"""Session history is accurate, reversible and bounded for large channel lists."""
import unittest
from dataclasses import dataclass, field
from src.ui.qt_channel_state import ChannelState


@dataclass
class Channel:
    name: str
    group: str = ''
    url: str = ''
    tvg_id: str = ''
    favorite: bool = False
    attrs: dict = field(default_factory=dict)


class HistoryTimelineTests(unittest.TestCase):
    def test_labels_follow_undo_redo_and_new_edit_clears_redo(self):
        state = ChannelState([Channel('Kanal A'), Channel('Kanal B')])
        state.edit(0, 'name', 'Haber')
        state.remove([1])
        self.assertEqual(len(state.undo_labels), 2)
        self.assertIn('silindi', state.undo_labels[0])
        self.assertTrue(state.undo())
        self.assertIn('silindi', state.redo_labels[0])
        self.assertIn('düzenlendi', state.undo_labels[0])
        self.assertTrue(state.redo())
        self.assertEqual(len(state.redo_labels), 0)
        self.assertTrue(state.undo())
        state.edit(0, 'group', 'Haber')
        self.assertFalse(state.redo())
        self.assertEqual(state.redo_labels, ())

    def test_bulk_label_is_atomic(self):
        state = ChannelState([Channel('A'), Channel('B')])
        proposal = state.snapshot()
        for c in proposal:
            c.favorite = True
        state.apply_proposal(proposal, label='2 favori güncellendi')
        self.assertEqual(state.undo_labels, ('2 favori güncellendi',))
        state.undo()
        self.assertFalse(any(c.favorite for c in state.channels))

    def test_bounded_history_and_replace(self):
        state = ChannelState([Channel('A')], history_limit=2)
        for label in ('B', 'C', 'D'):
            state.edit(0, 'name', label)
        self.assertEqual(len(state.undo_labels), 2)
        state.undo()
        state.undo()
        self.assertFalse(state.undo())
        self.assertEqual(state.channels[0].name, 'B')
        state.replace_all([Channel('Yeni')])
        self.assertEqual(state.undo_labels, ())
        self.assertEqual(state.redo_labels, ())
        self.assertFalse(state.dirty)

    def test_invalid_limit_rejected(self):
        for invalid in (0, -1, True, 1.5):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    ChannelState(history_limit=invalid)

    def test_noop_does_not_enter_timeline(self):
        state = ChannelState([Channel('A')])
        self.assertFalse(state.edit(0, 'name', 'A'))
        self.assertFalse(state.apply_proposal(state.snapshot()))
        self.assertEqual(state.undo_labels, ())


if __name__ == '__main__':
    unittest.main()
