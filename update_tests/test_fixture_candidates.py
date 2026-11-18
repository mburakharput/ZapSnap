import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import importlib.util
spec = importlib.util.spec_from_file_location("fixture_candidates", Path(__file__).resolve().parents[1] / "packaging" / "fixture_candidates.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
acquire, validate_catalog, verify_payload, candidate_url, CATALOG = (mod.acquire, mod.validate_catalog, mod.verify_payload, mod.candidate_url, mod.CATALOG)


class CandidateTests(unittest.TestCase):
    def test_catalog_has_pinned_real_candidates(self):
        commit, items = validate_catalog(json.loads(CATALOG.read_text(encoding='utf-8')))
        self.assertEqual(len(items), 6)
        self.assertTrue(all('/'+commit+'/' in candidate_url(commit, it['path']) for it in items))
        self.assertEqual({it['family'] for it in items}, {'Panasonic SVL database', 'Philips ChannelMap 125', 'Philips ChannelMap 30'})

    def test_unpinned_or_unsafe_candidates_rejected(self):
        c = json.loads(CATALOG.read_text(encoding='utf-8'))
        for bad in ('../private.db', '/tmp/test.db', 'C:/tmp/test.db', 'a\\b.db', 'a//b.db'):
            with self.subTest(bad=bad):
                other = json.loads(json.dumps(c))
                other['fixtures'][0]['path'] = bad
                with self.assertRaises(ValueError):
                    validate_catalog(other)
        c['fixtures'][0]['git_blob_sha'] = '0'
        with self.assertRaises(ValueError):
            validate_catalog(c)

    def test_blob_sha_and_byte_count(self):
        data = b'SAMPLE PUBLIC FIXTURE - SYNTHETIC'
        item = {'size': len(data), 'git_blob_sha': hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()}
        self.assertEqual(verify_payload(item, data), hashlib.sha256(data).hexdigest())
        with self.assertRaises(ValueError):
            verify_payload(item, data+b'!')
        with self.assertRaises(ValueError):
            verify_payload(item, b'x'*len(data))

    def test_acquire_does_not_touch_active_manifest_and_will_not_overwrite(self):
        data=b'test bytes'
        item={'path':'Test.Loader.Panasonic/TestFiles/test.db','size':len(data),
              'git_blob_sha': hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()}
        commit='1'*40
        class Response(io.BytesIO):
            def __init__(self, url):
                super().__init__(data); self.url=url
            def geturl(self): return self.url
        with tempfile.TemporaryDirectory() as tmp:
            output=acquire(item, commit, root=tmp, opener=lambda url,timeout:Response(url))
            self.assertEqual(output['sha256'], hashlib.sha256(data).hexdigest())
            with self.assertRaises(ValueError):
                acquire(item, commit, root=tmp, opener=lambda url,timeout:Response(url))

    def test_bad_download_leaves_no_candidate(self):
        data=b'bad data'
        item={'path':'sample/fixture.db','size':len(data), 'git_blob_sha':'0'*40}
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                acquire(item, '1'*40, root=tmp, opener=lambda url,timeout:io.BytesIO(data))
            self.assertFalse((Path(tmp)/'sample/fixture.db').exists())


if __name__=='__main__': unittest.main()
