"""Recovery behavior without Qt or real user data."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.channels.zapsnap_legacy_core import Channel
from src.recovery.qt_session import QtRecoveryStore, encode_state
from src.recovery.zapsnap_recovery import recovery_path, save_session
from src.ui.qt_channel_state import ChannelState


def restore(state, record):
    def steps(key):
        return [(step['label'], [Channel(**row) for row in step['channels']])
                for step in record[key]]
    state.restore([Channel(**row) for row in record['channels']],
                  undo=steps('undo'), redo=steps('redo'))


class QtRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)

    def test_preserves_undo_and_redo_after_restart(self):
        state = ChannelState([Channel('A'), Channel('B')])
        state.edit(0, 'name', 'C')
        state.remove([1])
        state.undo()
        store = QtRecoveryStore(self.home)
        self.assertFalse(store.save(state, 'source.m3u'))
        record, token = QtRecoveryStore(self.home).load()
        self.assertTrue(token)
        self.assertEqual(record['source'], 'source.m3u')
        restored = ChannelState()
        restore(restored, record)
        self.assertEqual(restored.channels, state.channels)
        self.assertEqual(restored.undo_labels, state.undo_labels)
        self.assertEqual(restored.redo_labels, state.redo_labels)
        self.assertTrue(restored.dirty)
        restored.redo()
        self.assertEqual([c.name for c in restored.channels], ['C'])
        restored.undo()
        restored.undo()
        self.assertEqual([c.name for c in restored.channels], ['A', 'B'])
        self.assertTrue(restored.dirty)
        restored.mark_saved()
        self.assertFalse(restored.dirty)

    def test_empty_recovery_is_unsaved(self):
        state = ChannelState([Channel('A')])
        state.remove([0])
        store = QtRecoveryStore(self.home)
        store.save(state)
        record, _ = store.load()
        restored = ChannelState()
        restore(restored, record)
        self.assertEqual(restored.channels, [])
        self.assertTrue(restored.dirty)
        self.assertTrue(restored.undo())
        self.assertTrue(restored.dirty)

    def test_legacy_record_is_never_changed(self):
        save_session([Channel('legacy')], home=self.home)
        legacy = recovery_path(self.home)
        original = legacy.read_bytes()
        store = QtRecoveryStore(self.home)
        store.save(ChannelState([Channel('Qt')]))
        store.clear_owned()
        self.assertEqual(legacy.read_bytes(), original)

    def test_declined_existing_record_cannot_be_overwritten_or_cleared(self):
        first = QtRecoveryStore(self.home)
        first.save(ChannelState([Channel('first')]))
        second = QtRecoveryStore(self.home)
        second.clear_owned()
        before = first.path.read_bytes()
        with self.assertRaises(ValueError):
            second.save(ChannelState([Channel('second')]))
        self.assertEqual(first.path.read_bytes(), before)

    def test_accepted_record_can_be_updated_and_old_owner_cannot_delete(self):
        first = QtRecoveryStore(self.home)
        first.save(ChannelState([Channel('first')]))
        second = QtRecoveryStore(self.home)
        _, token = second.load()
        second.adopt(token)
        second.save(ChannelState([Channel('second')]))
        with self.assertRaises(ValueError):
            first.clear_owned()
        self.assertEqual(second.load()[0]['channels'][0]['name'], 'second')
        second.clear_owned()
        self.assertIsNone(second.load()[0])

    def test_explicit_delete_checks_original_digest(self):
        first = QtRecoveryStore(self.home)
        first.save(ChannelState([Channel('first')]))
        second = QtRecoveryStore(self.home)
        token = second.deletion_token()
        first.save(ChannelState([Channel('newer')]))
        with self.assertRaises(ValueError):
            second.delete_confirmed(token)
        second.delete_confirmed(second.deletion_token())
        self.assertFalse(second.path.exists())

    def test_corrupt_record_is_not_replaced_without_confirmation(self):
        store = QtRecoveryStore(self.home)
        store.path.parent.mkdir()
        store.path.write_bytes(b'not json')
        with self.assertRaises(ValueError):
            store.load()
        with self.assertRaises(ValueError):
            store.save(ChannelState([Channel('new')]))
        self.assertEqual(store.path.read_bytes(), b'not json')
        store.delete_confirmed(store.deletion_token())
        self.assertFalse(store.path.exists())

    def test_budget_keeps_current_channels_and_contiguous_nearest_steps(self):
        state = ChannelState([Channel('A', url='x' * 200)])
        for name in ('B', 'C', 'D', 'E'):
            state.edit(0, 'name', name)
        state.undo()
        current_only = ChannelState(state.channels)
        bare, _ = encode_state(current_only)
        raw, truncated = encode_state(state, limit=len(bare) + 380)
        self.assertTrue(truncated)
        self.assertLessEqual(len(raw), len(bare) + 380)
        record = json.loads(raw)
        restored = ChannelState()
        restore(restored, record)
        self.assertEqual(restored.channels[0].name, 'D')
        self.assertTrue(restored.undo())
        self.assertEqual(restored.channels[0].name, 'C')
        self.assertFalse(restored.undo())

    def test_oversize_current_preserves_previous_recovery(self):
        store = QtRecoveryStore(self.home)
        store.save(ChannelState([Channel('first')]))
        before = store.path.read_bytes()
        with patch('src.recovery.qt_session.encode_state', side_effect=ValueError('size')):
            with self.assertRaises(ValueError):
                store.save(ChannelState([Channel('new')]))
        self.assertEqual(store.path.read_bytes(), before)

    def test_invalid_history_schema_rejected(self):
        store = QtRecoveryStore(self.home)
        store.save(ChannelState([Channel('A')]))
        record = json.loads(store.path.read_bytes())
        record['undo'] = [{'label': 1, 'channels': []}]
        store.path.write_text(json.dumps(record), encoding='utf-8')
        with self.assertRaises(ValueError):
            store.load()

    def test_nested_channel_attributes_do_not_share_snapshot(self):
        state = ChannelState([Channel('A', attrs={'data': {'number': 1}})])
        state.edit(0, 'name', 'B')
        state.channels[0].attrs['data']['number'] = 2
        state.undo()
        self.assertEqual(state.channels[0].attrs['data']['number'], 1)


if __name__ == '__main__':
    unittest.main()
