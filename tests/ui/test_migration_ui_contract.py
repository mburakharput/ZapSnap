"""Static checks: migration is opt-in and user paths move to ZapSnap."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class MigrationUIContract(unittest.TestCase):
    def test_active_settings_use_new_profile(self):
        app = (ROOT / 'legacy/zapsnap_app.py').read_text(encoding='utf-8')
        self.assertIn("CONFIG_PATH = Path.home() / '.zapsnap'", app)
        self.assertIn("LOGO_DIR = Path.home() / '.zapsnap'", app)
        self.assertIn("('Eski Ayarları Aktar',self.migrate_legacy_settings)", app)
        self.assertIn('zapsnap_data_migration.migrate_settings(approved=True)', app)

    def test_no_migration_on_import_or_startup(self):
        app = (ROOT / 'legacy/zapsnap_app.py').read_text(encoding='utf-8')
        self.assertEqual(app.count('zapsnap_data_migration.migrate_settings('), 1)
        migration = (ROOT / 'src/storage/zapsnap_data_migration.py').read_text(encoding='utf-8')
        self.assertIn('with settings_lock(new):', migration)
        self.assertIn("with destination.open('xb')", migration)


if __name__ == '__main__':
    unittest.main()
