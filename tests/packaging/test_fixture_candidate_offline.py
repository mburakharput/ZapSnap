"""Offline transfer and audit tests use ONLY synthetic byte strings."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

MODULE = Path(__file__).resolve().parents[2] / 'packaging' / 'fixture_candidates.py'
spec = importlib.util.spec_from_file_location('fixture_candidates_offline', MODULE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def sample(path='group/fixture.db', data=b'test fixture - not a real device'):
    sha = hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
    item = {'path': path, 'size': len(data), 'git_blob_sha': sha}
    catalog = {'upstream_repository': mod.UPSTREAM, 'upstream_commit': 'a'*40, 'fixtures': [item]}
    return item, catalog


class OfflineCandidates(unittest.TestCase):
    def test_offline_import_audit_and_no_clobber(self):
        data = b'synthetic private-free content'
        item, cat = sample(data=data)
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/'incoming'
            dest = Path(tmp)/'research'
            (src/'group').mkdir(parents=True)
            (src/'group/fixture.db').write_bytes(data)
            self.assertEqual(mod.audit_candidates(cat, dest)[0]['status'], 'missing')
            result = mod.import_candidate(item, cat['upstream_commit'], src, dest)
            self.assertEqual(result['sha256'], hashlib.sha256(data).hexdigest())
            self.assertEqual(mod.audit_candidates(cat, dest)[0]['status'], 'byte_verified_not_parser_validated')
            with self.assertRaises(ValueError):
                mod.import_candidate(item, cat['upstream_commit'], src, dest)
            self.assertEqual((dest/'group/fixture.db').read_bytes(), data)

    def test_bad_payload_never_published(self):
        item, cat = sample()
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/'incoming'
            dest = Path(tmp)/'research'
            (src/'group').mkdir(parents=True)
            (src/'group/fixture.db').write_bytes(b'bad')
            with self.assertRaises(ValueError):
                mod.import_candidate(item, cat['upstream_commit'], src, dest)
            self.assertFalse((dest/'group/fixture.db').exists())
            self.assertEqual(mod.audit_candidates(cat, dest)[0]['status'], 'missing')

    def test_symlink_parent_rejected_without_writes(self):
        item, cat = sample()
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/'incoming'
            dest = Path(tmp)/'research'
            external = Path(tmp)/'other'
            (src/'group').mkdir(parents=True)
            (src/'group/fixture.db').write_bytes(b'x')
            external.mkdir()
            dest.mkdir()
            try:
                (dest/'group').symlink_to(external, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest('symlink creation not available')
            with self.assertRaises(ValueError):
                mod.import_candidate(item, cat['upstream_commit'], src, dest)
            self.assertEqual(list(external.iterdir()), [])
            self.assertEqual(mod.audit_candidates(cat, dest)[0]['status'], 'invalid_or_unsafe')

    def test_corrupted_existing_file_is_not_overwritten(self):
        item, cat = sample()
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/'incoming'; dest = Path(tmp)/'research'
            (src/'group').mkdir(parents=True); (dest/'group').mkdir(parents=True)
            data = b'test fixture - not a real device'
            (src/'group/fixture.db').write_bytes(data)
            (dest/'group/fixture.db').write_bytes(b'changed')
            with self.assertRaises(ValueError):
                mod.import_candidate(item, cat['upstream_commit'], src, dest)
            self.assertEqual((dest/'group/fixture.db').read_bytes(), b'changed')
            self.assertEqual(mod.audit_candidates(cat, dest)[0]['status'], 'invalid_or_unsafe')

    def test_atomic_publish_failure_leaves_no_partial_target(self):
        item, cat = sample()
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)/'group/fixture.db'
            operation = 'rename' if mod.os.name == 'nt' else 'link'
            with mock.patch.object(mod.os, operation, side_effect=OSError('synthetic failure')):
                with self.assertRaises(OSError):
                    mod._publish_verified(item, b'test fixture - not a real device', tmp)
            self.assertFalse(target.exists())
            self.assertEqual(list(target.parent.glob('.candidate-*')), [])
    def test_atomic_publish_preserves_racing_target(self):
        item, cat = sample()
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)/'group/fixture.db'
            operation = 'rename' if mod.os.name == 'nt' else 'link'
            publish = getattr(mod.os, operation)

            def race(source, destination, **kwargs):
                Path(destination).write_bytes(b'concurrent fixture')
                return publish(source, destination, **kwargs)

            with mock.patch.object(mod.os, operation, side_effect=race):
                with self.assertRaises(FileExistsError):
                    mod._publish_verified(item, b'test fixture - not a real device', tmp)
            self.assertEqual(target.read_bytes(), b'concurrent fixture')
            self.assertEqual(list(target.parent.glob('.candidate-*')), [])


if __name__ == '__main__':
    unittest.main()
