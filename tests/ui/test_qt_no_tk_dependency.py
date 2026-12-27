"""The Qt entrypoint must never require TkinterDnD or Tk widgets."""
import subprocess
import sys
import unittest

class QtImportBoundaryTests(unittest.TestCase):
    def test_qt_core_without_tkinterdnd2(self):
        code = """
import sys
class DenyTk: 
    def find_spec(self, fullname, path=None, target=None):
        if fullname.startswith(('tkinter','tkinterdnd2','zapsnap_app','legacy')):
            raise AssertionError('Qt imported legacy GUI: ' + fullname)
sys.meta_path.insert(0, DenyTk())
from src.channels.zapsnap_legacy_core import Channel, load_file, save_file, classification_state, DEFAULT_CATEGORIES
from src.ui.qt_classification import build_classification_report
assert build_classification_report([Channel('TRT 1')])[0]['Kanal'] == 'TRT 1'
"""
        result = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

if __name__ == '__main__':
    unittest.main()
