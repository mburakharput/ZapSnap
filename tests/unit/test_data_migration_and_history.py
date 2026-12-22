"""No local user data is required for these regression tests."""
import json
import tempfile
import unittest
from pathlib import Path
from src.storage.zapsnap_data_migration import inventory, migrate_settings
from src.recovery.zapsnap_history import EditHistory


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.old = self.home / '.tv_kanal_duzenleyici'
        self.new = self.home / '.zapsnap'
        self.old.mkdir()
        (self.old / 'kategori_sablonu.json').write_text(json.dumps(['Haber','Spor']), encoding='utf-8')

    def test_inventory_does_not_copy(self):
        self.assertTrue(inventory(self.home)[0]['available'])
        self.assertFalse(self.new.exists())

    def test_approval_required_and_old_file_unchanged(self):
        before = (self.old / 'kategori_sablonu.json').read_bytes()
        with self.assertRaises(PermissionError):migrate_settings(self.home)
        self.assertEqual(migrate_settings(self.home, approved=True), ['kategori_sablonu.json'])
        self.assertEqual((self.old / 'kategori_sablonu.json').read_bytes(), before)
        self.assertEqual((self.new / 'kategori_sablonu.json').read_bytes(), before)

    def test_existing_destination_never_overwritten(self):
        self.new.mkdir()
        (self.new / 'kategori_sablonu.json').write_text('["my-new-values"]', encoding='utf-8')
        self.assertEqual(migrate_settings(self.home, approved=True), [])
        self.assertEqual((self.new / 'kategori_sablonu.json').read_text(), '["my-new-values"]')

    def test_invalid_and_unlisted_settings_not_copied(self):
        (self.old / 'kategori_sablonu.json').write_text('{broken', encoding='utf-8')
        (self.old / 'personal_channels.json').write_text('[]', encoding='utf-8')
        self.assertEqual(migrate_settings(self.home, approved=True), [])
        self.assertFalse(self.new.exists())

    def test_symlink_source_is_rejected(self):
        (self.old / 'kategori_sablonu.json').unlink()
        external = self.home / 'external.json'
        external.write_text('{}', encoding='utf-8')
        try:
            (self.old / 'kategori_sablonu.json').symlink_to(external)
        except (OSError, NotImplementedError):
            self.skipTest('Symlink unavailable')
        self.assertEqual(migrate_settings(self.home, approved=True), [])


class HistoryTests(unittest.TestCase):
    def test_undo_redo_and_branch_clear(self):
        h = EditHistory(['A'])
        h.record(['A','B'])
        h.record(['B','A'])
        self.assertEqual(h.undo(), ['A','B'])
        self.assertEqual(h.undo(), ['A'])
        self.assertIsNone(h.undo())
        self.assertEqual(h.redo(), ['A','B'])
        h.record(['A','C'])
        self.assertFalse(h.can_redo)

    def test_deep_copy_and_bounded_history(self):
        original = [{'attrs':{'channel':'A'}}]
        h = EditHistory(original, limit=2)
        original[0]['attrs']['channel'] = 'modified'
        self.assertEqual(h.states[0][0]['attrs']['channel'], 'A')
        for i in range(10):h.record([i])
        self.assertEqual(len(h.states), 3)

if __name__ == '__main__':unittest.main()
