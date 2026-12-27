"""Download only explicitly pinned public upstream test samples; never handle user files.

No network access is required on import. CI invokes main() before regression tests.
"""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'format-research' / 'upstream' / 'source'
MAX_FIXTURE_BYTES = 64 * 1024 * 1024
URL_PREFIX = 'https://raw.githubusercontent.com/PredatH0r/ChanSort/'
HASH_RE = re.compile(r'^[0-9a-f]{64}$')
COMMIT_RE = re.compile(r'^[0-9a-f]{40}$')


def checked_fixture(item, upstream_commit, base=BASE):
    """Return safe target and verified upstream URL without following filesystem links."""
    if not isinstance(item, dict) or not isinstance(upstream_commit, str) or not COMMIT_RE.fullmatch(upstream_commit):
        raise ValueError('Invalid pinned fixture manifest.')
    raw_path, digest, url = item.get('path'), item.get('sha256'), item.get('url')
    if not all(isinstance(v, str) for v in (raw_path, digest, url)) or not HASH_RE.fullmatch(digest):
        raise ValueError('Invalid fixture fields.')
    if '\\' in raw_path or ':' in raw_path or raw_path.startswith('/'):
        raise ValueError('Unsafe fixture path.')
    parts = PurePosixPath(raw_path).parts
    if not parts or any(part in ('', '.', '..') for part in parts) or raw_path != '/'.join(parts):
        raise ValueError('Unsafe fixture path.')
    expected_url = URL_PREFIX + upstream_commit + '/source/' + raw_path
    if url != expected_url:
        raise ValueError('Unexpected fixture origin or revision.')
    base = Path(base)
    # Reject symlinked intermediate directories, including an already-present base.
    for parent in (base, *base.parents):
        if parent.exists() and parent.is_symlink():
            raise ValueError('Symlinked fixture directory.')
    target = base.joinpath(*parts)
    for parent in list(target.parents):
        if parent == base.parent:
            break
        if parent.exists() and parent.is_symlink():
            raise ValueError('Symlinked fixture path.')
    if target.is_symlink() or target.exists() and not target.is_file():
        raise ValueError('Unsafe fixture target.')
    return target, url, digest


def download_fixture(item, commit, base=BASE, opener=None):
    target, url, expected_digest = checked_fixture(item, commit, base)
    if target.is_file():
        if hashlib.sha256(target.read_bytes()).hexdigest() == expected_digest:
            return 'verified'
        raise ValueError('Existing fixture SHA-256 mismatch; refusing overwrite.')
    open_url = opener or urllib.request.urlopen
    # Bound the in-memory download; limit the exact bytes consumed.
    with open_url(url, timeout=60) as response:
        if hasattr(response, 'geturl') and response.geturl() != url:
            raise ValueError('Unexpected fixture download redirect.')
        payload = response.read(MAX_FIXTURE_BYTES + 1)
    if len(payload) > MAX_FIXTURE_BYTES:
        raise ValueError('Fixture exceeds size limit.')
    if hashlib.sha256(payload).hexdigest() != expected_digest:
        raise ValueError('Fixture SHA-256 mismatch.')
    # Never clobber existing fixtures; another process may have written it after the first check.
    target.parent.mkdir(parents=True, exist_ok=True)
    checked_fixture(item, commit, base)  # recheck before writing
    fd, temp = tempfile.mkstemp(prefix='.fixture-', dir=target.parent)
    try:
        with os.fdopen(fd, 'wb') as output:
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())
        checked_fixture(item, commit, base)
        # Windows rename fails on collision; on POSIX rename could overwrite.
        # Both branches publish the complete, verified file atomically.
        if os.name == "nt":
            os.rename(temp, target)
        else:
            os.link(temp, target, follow_symlinks=False)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    return 'downloaded'


def main():
    manifest = json.loads((ROOT / 'data' / 'test-fixtures.json').read_text(encoding='utf-8'))
    items, commit = manifest['fixtures'], manifest['upstream_commit']
    if not isinstance(items, list) or not items:
        raise ValueError('Empty fixture manifest.')
    targets = set()
    for item in items:
        target, _, _ = checked_fixture(item, commit)
        if target in targets:
            raise ValueError('Duplicate fixture path.')
        targets.add(target)
    for item in items:
        status = download_fixture(item, commit)
        print(status, item['path'])


if __name__ == '__main__':
    main()
