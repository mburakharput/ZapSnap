"""Reviewable acquisition of public channel-list sample candidates.

Candidates are NOT active regression fixtures, and a verified Git blob does not
establish an application's compatibility with the device or redistribution rights.
No automatic download, no personal filesystem traversal, no secret logging.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import os
import re
import tempfile
import urllib.request
import sys

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / 'data' / 'device-fixture-candidates.json'
DEST = ROOT / 'format-research' / 'candidate-fixtures'
UPSTREAM = 'PredatH0r/ChanSort'
COMMIT = re.compile(r'^[0-9a-f]{40}$')
BLOB = re.compile(r'^[0-9a-f]{40}$')
MAX_SIZE = 16 * 1024 * 1024


def validate_catalog(catalog):
    if not isinstance(catalog, dict) or catalog.get('upstream_repository') != UPSTREAM:
        raise ValueError('Unknown upstream repository')
    commit = catalog.get('upstream_commit')
    if not isinstance(commit, str) or not COMMIT.fullmatch(commit):
        raise ValueError('Commit must be a full SHA-1')
    fixtures = catalog.get('fixtures')
    if not isinstance(fixtures, list) or not fixtures:
        raise ValueError('Empty candidate list')
    seen = set()
    for item in fixtures:
        if not isinstance(item, dict):
            raise ValueError('Invalid candidate')
        name, blob, size = item.get('path'), item.get('git_blob_sha'), item.get('size')
        if not isinstance(name, str) or '\\' in name or ':' in name or name.startswith('/'):
            raise ValueError('Unsafe candidate path')
        parts = PurePosixPath(name).parts
        if not parts or any(p in ('', '.', '..') for p in parts) or '/'.join(parts) != name:
            raise ValueError('Unsafe candidate path')
        if not isinstance(blob, str) or not BLOB.fullmatch(blob):
            raise ValueError('Unpinned Git blob')
        if type(size) is not int or not 0 < size <= MAX_SIZE:
            raise ValueError('Invalid candidate size')
        if name in seen:
            raise ValueError('Duplicate candidate')
        seen.add(name)
    return commit, fixtures


def candidate_url(commit, name):
    return f'https://raw.githubusercontent.com/{UPSTREAM}/{commit}/source/{name}'


def verify_payload(item, payload):
    if not isinstance(payload, bytes) or len(payload) != item['size']:
        raise ValueError('Candidate byte count differs from pinned Git metadata')
    git_object = b'blob ' + str(len(payload)).encode('ascii') + b'\0' + payload
    if hashlib.sha1(git_object).hexdigest() != item['git_blob_sha']:
        raise ValueError('Candidate Git blob SHA-1 mismatch')
    return hashlib.sha256(payload).hexdigest()


def _safe_target(root, name):
    """Reject link traversal and collisions before any candidate write/read."""
    root = Path(root)
    target = root.joinpath(*PurePosixPath(name).parts)
    for path in (root, *root.parents, *target.parents):
        if path.is_symlink():
            raise ValueError('Symlinked candidate directory')
    if target.exists() or target.is_symlink():
        if target.is_symlink() or not target.is_file():
            raise ValueError('Unsafe candidate target')
    return target


def _publish_verified(item, payload, root):
    """Publish atomically without overwriting existing files."""
    digest = verify_payload(item, payload)
    target = _safe_target(root, item['path'])
    if target.exists():
        raise ValueError('Candidate target already exists; refusing overwrite')
    target.parent.mkdir(parents=True, exist_ok=True)
    _safe_target(root, item['path'])
    fd, temp = tempfile.mkstemp(prefix='.candidate-', dir=target.parent)
    try:
        with os.fdopen(fd, 'wb') as output:
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())
        _safe_target(root, item['path'])
        # Windows rename fails on collision; on POSIX rename could overwrite.
        # Both branches publish the complete, verified file atomically.
        if os.name == "nt":
            os.rename(temp, target)
        else:
            os.link(temp, target, follow_symlinks=False)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    return {'path': item['path'], 'sha256': digest, 'size': len(payload),
            'git_blob_sha': item['git_blob_sha'], 'status': 'git_blob_and_sha256_verified'}


def acquire(item, commit, root=DEST, opener=None):
    """Fetch one pinned candidate; preserve existing data on any failure."""
    validate_catalog({'upstream_repository': UPSTREAM, 'upstream_commit': commit, 'fixtures': [item]})
    target = _safe_target(root, item['path'])
    if target.exists():
        raise ValueError('Candidate target already exists; refusing overwrite')
    url = candidate_url(commit, item['path'])
    with (opener or urllib.request.urlopen)(url, timeout=60) as response:
        if hasattr(response, 'geturl') and response.geturl() != url:
            raise ValueError('Unexpected download redirect')
        payload = response.read(item['size'] + 1)
    return _publish_verified(item, payload, root)


def import_candidate(item, commit, source_root, root=DEST):
    """Import an already-downloaded exact relative path, with no network access."""
    validate_catalog({'upstream_repository': UPSTREAM, 'upstream_commit': commit, 'fixtures': [item]})
    src = _safe_target(source_root, item['path'])
    if not src.is_file():
        raise FileNotFoundError('Candidate source does not exist')
    with src.open('rb') as stream:
        payload = stream.read(item['size'] + 1)
    return _publish_verified(item, payload, root)


def audit_candidates(catalog, root=DEST):
    """Read-only audit; never report a candidate as parser-compatible."""
    _, items = validate_catalog(catalog)
    results = []
    for item in items:
        try:
            path = _safe_target(root, item['path'])
            if not path.is_file():
                status = 'missing'
                sha = None
            else:
                with path.open('rb') as stream:
                    payload = stream.read(item['size'] + 1)
                sha = verify_payload(item, payload)
                status = 'byte_verified_not_parser_validated'
        except (ValueError, OSError):
            status, sha = 'invalid_or_unsafe', None
        results.append({'path': item['path'], 'status': status, 'sha256': sha})
    return results



def probe_candidates(catalog, root=DEST, loader=None):
    """Read-only, content-verified parser probe; never expose channel names or URLs.

    A successfully parsed fixture is evidence only for that precise sample/schema,
    not for write-back compatibility or for other models of the same brand.
    """
    if loader is None:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from src.devices.device_import import load_device_file
        loader = load_device_file
    _, items = validate_catalog(catalog)
    audited = audit_candidates(catalog, root)
    results = []
    for item, verified in zip(items, audited):
        status = verified['status']
        outcome = {'path': item['path'], 'integrity': status,
                   'parser_status': 'not_tested'}
        if status == 'byte_verified_not_parser_validated':
            try:
                target = _safe_target(root, item['path'])
                rows, family = loader(target)
                if not isinstance(rows, list) or not rows or not isinstance(family, str):
                    raise ValueError('Invalid parser result')
                outcome.update(parser_status='parsed_read_only', channel_count=len(rows),
                               format_family=family, device_write_supported=False)
            except Exception:
                # Do not display exception strings: upstream parser errors may embed
                # channel names, identifiers or paths.
                outcome['parser_status'] = 'reader_rejected_or_unsupported'
        results.append(outcome)
    return results

def main(argv=None):
    parser = argparse.ArgumentParser(description='Audit, import or fetch pinned public fixture candidates')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--download', action='store_true', help='Explicitly download into research folder')
    action.add_argument('--import-dir', type=Path, help='Import files from an existing same-layout directory')
    action.add_argument('--audit', action='store_true', help='Read-only verification of locally saved candidates')
    action.add_argument('--probe', action='store_true', help='Read-only parser check, verified files only; sanitized results')
    args = parser.parse_args(argv)
    catalog = json.loads(CATALOG.read_text(encoding='utf-8'))
    commit, items = validate_catalog(catalog)
    print(f'{len(items)} candidates at commit {commit}; NOT active regression fixtures')
    if args.probe:
        for result in probe_candidates(catalog):
            print(json.dumps(result, sort_keys=True))
    elif args.audit:
        for result in audit_candidates(catalog):
            print(json.dumps(result, sort_keys=True))
    elif args.download or args.import_dir is not None:
        for item in items:
            result = (acquire(item, commit) if args.download else
                      import_candidate(item, commit, args.import_dir))
            print(json.dumps(result, sort_keys=True))
    else:
        for item in items:
            print('pending_sha256', item['path'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
