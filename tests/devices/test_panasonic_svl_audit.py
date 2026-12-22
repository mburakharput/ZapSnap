"""Panasonic forensics: fail closed; no guessed channel decoding."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

P = Path(__file__).resolve().parents[2] / 'packaging' / 'panasonic_svl_audit.py'
spec = importlib.util.spec_from_file_location('panasonic_svl_audit', P)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


class PanasonicAuditTests(unittest.TestCase):
    def test_known_digests_are_pinned_and_no_reader_claimed(self):
        with tempfile.TemporaryDirectory() as d:
            c, s = Path(d) / 'cable.db', Path(d) / 'sat.db'
            c.write_bytes(b'bad'); s.write_bytes(b'bad')
            result = audit.audit(c, s)
            self.assertFalse(result['channel_reader'])
            self.assertFalse(result['device_write'])
            self.assertEqual(result['status'], 'unverified')
            self.assertNotIn(str(d), json.dumps(result))
            for v in audit.SAMPLES.values():
                self.assertEqual(len(v['sha256']), 64)

    def test_verified_sample_still_not_a_channel_reader(self):
        sample = b'public fixture test'
        expected = {'size': len(sample), 'sha256': hashlib.sha256(sample).hexdigest()}
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'sample.db'
            path.write_bytes(sample)
            with patch.dict(audit.SAMPLES, {'cable': expected}):
                self.assertEqual(audit.inspect('cable', path)['status'], 'verified_binary_not_decoded')
                path.write_bytes(sample + b'X')
                self.assertEqual(audit.inspect('cable', path)['status'], 'not_verified')

    def test_rejects_links_and_missing(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'actual.db'
            path.write_bytes(b'data')
            link = Path(d) / 'link.db'
            try:
                link.symlink_to(path)
            except (OSError, NotImplementedError):
                pass
            else:
                self.assertEqual(audit.inspect('cable', link)['status'], 'unavailable_or_unsafe')
            self.assertEqual(audit.inspect('cable', Path(d) / 'none')['status'], 'unavailable_or_unsafe')

    def test_oversize_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'too-big.db'
            with path.open('wb') as f:
                f.truncate(audit.LIMIT + 1)
            self.assertEqual(audit.inspect('sat', path)['status'], 'unavailable_or_unsafe')


if __name__ == '__main__':
    unittest.main()
