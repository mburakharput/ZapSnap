import unittest
from dataclasses import dataclass, field
from src.ui.qt_channel_state import ChannelState


@dataclass
class ExampleChannel:
    name: str
    url: str = ''
    tvg_id: str = ''
    group: str = ''
    favorite: bool = False
    attrs: dict = field(default_factory=dict)


class QtChannelStateTests(unittest.TestCase):
    def test_edit_undo_redo_and_saved_status(self):
        state = ChannelState([ExampleChannel('A')])
        self.assertFalse(state.dirty)
        self.assertTrue(state.edit(0, 'name', 'B'))
        self.assertTrue(state.dirty)
        self.assertTrue(state.undo())
        self.assertEqual(state.channels[0].name, 'A')
        self.assertFalse(state.dirty)
        self.assertTrue(state.redo())
        self.assertEqual(state.channels[0].name, 'B')

    def test_snapshot_does_not_share_attrs(self):
        channel = ExampleChannel('A', attrs={'satellite': 'Türksat'})
        state = ChannelState([channel])
        channel.attrs['satellite'] = 'Other'
        self.assertEqual(state.channels[0].attrs['satellite'], 'Türksat')
        snapshot = state.snapshot()
        snapshot[0].attrs['satellite'] = 'Other'
        self.assertEqual(state.channels[0].attrs['satellite'], 'Türksat')

    def test_delete_undo_and_replace(self):
        state = ChannelState([ExampleChannel('A'), ExampleChannel('B')])
        self.assertTrue(state.remove([0]))
        self.assertEqual([c.name for c in state.channels], ['B'])
        self.assertTrue(state.undo())
        self.assertEqual([c.name for c in state.channels], ['A', 'B'])
        state.replace_all([ExampleChannel('C')])
        self.assertFalse(state.undo())
        self.assertFalse(state.dirty)

    def test_bulk_proposal_is_one_undo_step(self):
        state = ChannelState([ExampleChannel('A'), ExampleChannel('B')])
        proposed = state.snapshot()
        proposed[0].favorite = True
        proposed[1].group = 'Haber'
        self.assertTrue(state.apply_proposal(proposed))
        proposed[0].favorite = False  # no aliasing
        self.assertTrue(state.channels[0].favorite)
        self.assertEqual(state.channels[1].group, 'Haber')
        self.assertTrue(state.undo())
        self.assertFalse(state.channels[0].favorite)
        self.assertEqual(state.channels[1].group, '')
        self.assertTrue(state.redo())
        self.assertTrue(state.channels[0].favorite)

    def test_bulk_proposal_rejects_channel_count_change(self):
        state = ChannelState([ExampleChannel('A')])
        with self.assertRaises(ValueError):
            state.apply_proposal([])
        self.assertFalse(state.dirty)

    def test_reject_empty_name_and_unknown_fields(self):
        state = ChannelState([ExampleChannel('A')])
        with self.assertRaises(ValueError):
            state.edit(0, 'name', '')
        with self.assertRaises(ValueError):
            state.edit(0, 'attrs', {})
        self.assertFalse(state.dirty)


if __name__ == '__main__':
    unittest.main()
