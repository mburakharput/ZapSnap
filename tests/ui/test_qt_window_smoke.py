"""Non-destructive Qt navigation smoke test; needs PySide6 and a GUI platform."""
import os
import unittest
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
try:
    from PySide6.QtWidgets import QApplication
    from src.ui.qt_app import ZapSnapWindow
    READY = True
except (ImportError, OSError):
    READY = False


@unittest.skipUnless(READY, 'PySide6 veya uygulama bağımlılıkları kurulu değil')
class QtWindowSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_navigation_and_staged_features(self):
        # Avoid touching local recovery data during a smoke test.
        old = ZapSnapWindow.offer_recovery
        ZapSnapWindow.offer_recovery = lambda self: None
        try:
            win = ZapSnapWindow()
            self.assertEqual(win.nav.count(), win.pages.count())
            for title in ('Sınıflandırma', 'Güncellemeler', 'Kurtarma', 'Ayarlar'):
                matches = win.nav.findItems(title, __import__('PySide6').QtCore.Qt.MatchFlag.MatchExactly)
                self.assertEqual(len(matches), 1)
            self.assertFalse(win.install_update_button.isEnabled())
            for row in range(win.nav.count()):
                win.nav.setCurrentRow(row)
                self.app.processEvents()
                self.assertEqual(win.pages.currentIndex(), row)
            win.close()
        finally:
            ZapSnapWindow.offer_recovery = old

    def test_device_capability_matrix_matches_support_count(self):
        from src.devices.zapsnap_device_matrix import CAPABILITIES
        old = ZapSnapWindow.offer_recovery
        ZapSnapWindow.offer_recovery = lambda self: None
        try:
            win = ZapSnapWindow()
            self.assertEqual(len(CAPABILITIES), 22)
            self.assertTrue(all(not c.write_supported for c in CAPABILITIES))
            win.close()
        finally:
            ZapSnapWindow.offer_recovery = old

    def test_qt_cli_smoke_test_contract(self):
        import json, tempfile
        from pathlib import Path
        from src.ui.qt_app import main as qt_main
        from src.updates.update_config import CONFIG
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / 'result.json'
            self.assertEqual(qt_main(['zapsnap_qt.py', '--smoke-test', str(report)]), 0)
            data = json.loads(report.read_text(encoding='utf-8'))
            self.assertEqual(data['version'], CONFIG['version'])
            self.assertEqual(data['channels'], 0)
            self.assertTrue(data['updater'])


if __name__ == '__main__':
    unittest.main()
