"""The Windows candidate build must require real-schema regression, not only checksums."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WindowsFixtureGateTests(unittest.TestCase):
    def test_real_schema_gate_is_mandatory_before_build(self):
        text = (ROOT / '.github/workflows/windows.yml').read_text(encoding='utf-8')
        fetch = text.index('run: python packaging/test_fixtures.py')
        candidate = text.index('run: python packaging/fixture_candidates.py --download')
        regression = text.index('run: python -m zapsnap_real_fixture_regression --root format-research')
        build = text.index('run: .\\build-windows.ps1')
        self.assertLess(fetch, regression)
        self.assertLess(candidate, regression)
        self.assertLess(regression, build)
        self.assertNotIn('continue-on-error: true', text)

    def test_panasonic_stays_explicitly_unsupported(self):
        from importlib.util import spec_from_file_location, module_from_spec
        spec = spec_from_file_location('panasonic_audit', ROOT/'packaging/panasonic_svl_audit.py')
        mod = module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertFalse(mod.audit('/nonexistent/cable', '/nonexistent/sat')['channel_reader'])

if __name__ == '__main__':
    unittest.main()
