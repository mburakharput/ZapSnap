"""Offline Qt smoke when PySide6 is available; never touches real cache/network."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
try:
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import QSettings
    from src.ui.qt_transponders import TransponderDialog
    READY=True
except (ImportError,OSError):
    READY=False

from src.satellites.transponders import parse_transponders
XML=b'<satellites><sat name="Example" position="420"><transponder frequency="12000000" symbol_rate="27500000" polarization="0" system="1"/></sat><sat name="Other" position="130"><transponder frequency="11000000" symbol_rate="22000000" polarization="1"/></sat></satellites>'


@unittest.skipUnless(READY,'PySide6 kurulu değil')
class WorldCatalogQtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_filter_reset_and_failed_update_preserves_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings=QSettings(str(Path(tmp)/'scope.ini'),QSettings.Format.IniFormat)
            with patch('src.ui.qt_transponders.QSettings',return_value=settings), patch('src.ui.qt_transponders.load_transponders',return_value=parse_transponders(XML)):
                dialog=TransponderDialog()
                self.assertFalse(dialog.auto.isChecked())
                self.assertEqual(dialog.model.rowCount(),2)
                dialog.system.setCurrentIndex(dialog.system.findData('DVB-S2'))
                self.assertEqual(dialog.model.rowCount(),1)
                dialog.polarization.setCurrentIndex(dialog.polarization.findData('V'))
                self.assertEqual(dialog.model.rowCount(),0)
                self.assertFalse(dialog.export.isEnabled())
                dialog.reset_filters()
                self.assertEqual(dialog.model.rowCount(),2)
                dialog.show_result(None,'Test error')
                self.assertEqual(dialog.model.rowCount(),2)
                dialog.close()
