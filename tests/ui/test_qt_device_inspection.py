"""Qt device-page integration contract; real window tests remain optional."""
import ast
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2] / 'src/ui/qt_app.py'


class DeviceInspectionUiTests(unittest.TestCase):
    def test_readonly_worker_and_opt_in_preview(self):
        code = SOURCE.read_text(encoding='utf-8')
        root = ast.parse(code)
        classes = {node.name: node for node in root.body if isinstance(node, ast.ClassDef)}
        worker = ast.get_source_segment(code, classes['DeviceInspectionWorker'])
        self.assertIn('inspect_channel_source', worker)
        self.assertNotIn('save_file', worker)
        self.assertIn('self.update_pool.start(self.device_worker)', code)
        self.assertIn('self.device_preview.isChecked()', code)
        self.assertIn('text.setPlainText(format_report', code)
        self.assertIn('text.setReadOnly(True)', code)
        self.assertNotIn('self.device_preview.setChecked(True)', code)

    def test_inspection_does_not_replace_editor_state(self):
        code = SOURCE.read_text(encoding='utf-8')
        for method in ('inspect_device_file', 'device_inspection_finished', 'device_inspection_failed'):
            section = code.split('    def '+method+'(', 1)[1].split('\n    def ', 1)[0]
            self.assertNotIn('self.state.', section)
            self.assertNotIn('self.open_path(', section)
            self.assertNotIn('save_file(', section)
