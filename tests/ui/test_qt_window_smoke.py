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
            win.close()
        finally:
            ZapSnapWindow.offer_recovery = old


if __name__ == '__main__':
    unittest.main()
