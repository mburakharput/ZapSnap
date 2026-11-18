"""Read-only, evidence-limited Panasonic SVL binary family audit.

This is NOT a channel reader. Never emit raw bytes, names, channel content or paths.
Expected digests are for the public ChanSort examples only.
"""
import argparse
import hashlib
import json
from pathlib import Path

SAMPLES = {
    'cable': {'size': 222212, 'sha256': 'fad7bc288fb902e1452dfbfce4a59f240a60475f9a0446a8f3612f69ffdaf2a4'},
    'sat': {'size': 441348, 'sha256': 'aea880768feb29da22395cabee8812d709f658c62ca5ae24ed6a914617be903e'},
}
LIMIT = 8 * 1024 * 1024


def inspect(label, path):
    """Return privacy-safe evidence only, rejecting links and unbounded input."""
    if label not in SAMPLES:
        raise ValueError('Unknown SVL sample label')
    source = Path(path)
    if source.is_symlink() or not source.is_file() or source.stat().st_size > LIMIT:
        return {'sample': label, 'status': 'unavailable_or_unsafe'}
    try:
        with source.open('rb') as stream:
            data = stream.read(LIMIT + 1)
    except OSError:
        return {'sample': label, 'status': 'unavailable_or_unsafe'}
    expectation = SAMPLES[label]
    valid = len(data) == expectation['size'] and hashlib.sha256(data).hexdigest() == expectation['sha256']
    return {'sample': label, 'status': 'verified_binary_not_decoded' if valid else 'not_verified',
            'byte_count': len(data), 'sqlite': data.startswith(b'SQLite format 3\x00') if valid else None}


def audit(cable, sat):
    results = [inspect('cable', cable), inspect('sat', sat)]
    return {'format': 'Panasonic SVL', 'channel_reader': False, 'device_write': False,
            'samples': results,
            'status': 'both_samples_verified_not_decoded' if all(x['status'] == 'verified_binary_not_decoded' for x in results) else 'unverified'}


def main(argv=None):
    parser = argparse.ArgumentParser(description='Offline, read-only Panasonic SVL fixture audit')
    parser.add_argument('--cable', required=True)
    parser.add_argument('--sat', required=True)
    args = parser.parse_args(argv)
    result = audit(args.cable, args.sat)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0 if result['status'] == 'both_samples_verified_not_decoded' else 1


if __name__ == '__main__':
    raise SystemExit(main())
