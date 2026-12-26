"""Non-Windows checks for the independent build contract."""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('zapsnap_build', ROOT / 'packaging' / 'build_windows.py')
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


class BuildContract(unittest.TestCase):
    def test_version_validation(self):
        self.assertEqual(build.validate_version('1.0.0')[1], (1,0,0,0))
        self.assertEqual(build.validate_version('1.2.3.4')[1], (1,2,3,4))
        for bad in ('', 'v1.0.0', '1', '1.2-beta', '1.2.3.4.5', '../1.2.3', '70000.0.0'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                build.validate_version(bad)

    def test_exe_version_resource_matches(self):
        resource = build.version_resource('1.2.3', (1,2,3,0))
        self.assertIn("StringStruct('ProductVersion', '1.2.3')", resource)
        self.assertIn('prodvers=(1, 2, 3, 0)', resource)
        self.assertIn('filevers=(1, 2, 3, 0)', resource)

    def test_windows_build_manifest_and_no_setup_in_build_script(self):
        self.assertEqual(json.loads((ROOT/'windows-build.json').read_text())['executable'], 'ZapSnap.exe')
        ps = (ROOT/'build-windows.ps1').read_text(encoding='utf-8')
        self.assertIn('param(',ps)
        self.assertIn('$Version',ps)
        self.assertIn('Split-Path -Parent $MyInvocation.MyCommand.Path',ps)
        for forbidden in ('ISCC', 'Inno Setup', 'build-setup.ps1'):
            self.assertNotIn(forbidden,ps)
        source = (ROOT/'packaging'/'build_windows.py').read_text(encoding='utf-8')
        self.assertIn("'--version-file'",source)
        self.assertIn("choices=('tk', 'qt')", source)
        self.assertIn("default='qt'", source)
        self.assertNotIn('ISCC',source)
        self.assertNotIn('INNO_COMPILER',source)

if __name__ == '__main__': unittest.main()
