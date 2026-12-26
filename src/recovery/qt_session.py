"""Qt-only crash recovery, with bounded channel history and optimistic ownership.

The Tk recovery file is never changed by this module. All writes are to the
application's private recovery directory, not to source/channel files.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import asdict
from pathlib import Path

from src.recovery.zapsnap_recovery import MAX_BYTES, _validate_channels, _validate_dir
from src.storage.zapsnap_file_lock import settings_lock

FILE_NAME = 'unfinished-qt-session.json'
MAX_STEPS = 40


def _encode(record):
    return json.dumps(record, ensure_ascii=False, separators=(',', ':'),
                      allow_nan=False).encode('utf-8')


def _rows(channels):
    return _validate_channels([asdict(channel) for channel in channels])


def validate(record):
    if (not isinstance(record, dict) or set(record) !=
            {'schema', 'source', 'channels', 'undo', 'redo', 'history_truncated'}
            or type(record['schema']) is not int or record['schema'] != 1
            or record['source'] is not None and not isinstance(record['source'], str)
            or type(record['history_truncated']) is not bool):
        raise ValueError('Qt kurtarma kaydı sürümü veya alanları geçersiz.')
    _validate_channels(record['channels'])
    for key in ('undo', 'redo'):
        steps = record[key]
        if not isinstance(steps, list) or len(steps) > MAX_STEPS:
            raise ValueError('Qt kurtarma geçmişi geçersiz.')
        for step in steps:
            if (not isinstance(step, dict) or set(step) != {'label', 'channels'}
                    or not isinstance(step['label'], str)):
                raise ValueError('Qt kurtarma işlem kaydı geçersiz.')
            _validate_channels(step['channels'])
    if len(record['undo']) + len(record['redo']) > MAX_STEPS:
        raise ValueError('Qt kurtarma geçmişi sınırı aşıldı.')
    return record


def encode_state(state, source=None, *, limit=MAX_BYTES):
    """Keep current channels first; fit nearest undo/redo steps within budget."""
    record = {'schema': 1, 'source': str(source) if source else None,
              'channels': _rows(state.channels), 'undo': [], 'redo': [],
              'history_truncated': True}
    raw = _encode(record)
    if len(raw) > limit:
        raise ValueError('Qt kurtarma kaydı boyut sınırını aşıyor.')
    retained = len(raw)
    stacks = state.recovery_steps()
    # Work from nearest to farthest across both directions. A skipped step
    # terminates that direction, so the saved timeline remains contiguous.
    active = {key: list(reversed(steps)) for key, steps in stacks.items()}
    total = sum(map(len, active.values()))
    count = 0
    while any(active.values()) and count < MAX_STEPS:
        for key in ('undo', 'redo'):
            if not active[key] or count >= MAX_STEPS:
                continue
            label, channels = active[key].pop(0)
            # Avoid serializing snapshots larger than the remaining budget.
            step = {'label': label, 'channels': _rows(channels)}
            size = len(_encode(step)) + bool(record[key])
            if retained + size > limit:
                active[key].clear()
                continue
            record[key].insert(0, step)
            retained += size
            count += 1
    record['history_truncated'] = count != total
    raw = _encode(record)
    # "false" is one byte longer than "true".
    if len(raw) > limit:
        record['history_truncated'] = True
        raw = _encode(record)
    validate(record)
    return raw, record['history_truncated']


class QtRecoveryStore:
    """Only replace/delete a record that this session wrote or explicitly adopted."""
    def __init__(self, home=None):
        self.path = (Path(home) if home is not None else Path.home()) / '.zapsnap' / FILE_NAME
        self._owned = None

    def _read(self):
        if not self.path.parent.exists():
            return None, None
        _validate_dir(self.path.parent)
        if self.path.is_symlink() or (self.path.exists() and not self.path.is_file()):
            raise ValueError('Qt kurtarma dosyası güvenli değil.')
        try:
            with self.path.open('rb') as stream:
                raw = stream.read(MAX_BYTES + 1)
        except FileNotFoundError:
            return None, None
        if len(raw) > MAX_BYTES:
            raise ValueError('Qt kurtarma dosyası çok büyük.')
        return raw, hashlib.sha256(raw).hexdigest()

    def load(self):
        raw, token = self._read()
        if raw is None:
            return None, None
        return validate(json.loads(raw.decode('utf-8'))), token

    def adopt(self, token):
        self._owned = token

    def _check(self):
        _, token = self._read()
        if token != self._owned:
            raise ValueError('Başka bir kurtarma kaydı var. Önce Kurtarma sayfasından yükleyin veya silin.')

    def save(self, state, source=None):
        raw, truncated = encode_state(state, source)
        _validate_dir(self.path.parent, create=True)
        with settings_lock(self.path.parent, timeout=0.2):
            self._check()
            fd, temporary = tempfile.mkstemp(dir=self.path.parent, prefix='.qt-session-', suffix='.tmp')
            try:
                with os.fdopen(fd, 'wb') as stream:
                    os.chmod(temporary, 0o600)
                    stream.write(raw)
                    stream.flush()
                    os.fsync(stream.fileno())
                self._check()
                os.replace(temporary, self.path)
                self._owned = hashlib.sha256(raw).hexdigest()
            finally:
                Path(temporary).unlink(missing_ok=True)
        return truncated

    def clear_owned(self):
        if self._owned is None:
            return False
        if not self.path.parent.exists():
            self._owned = None
            return False
        with settings_lock(self.path.parent, timeout=0.2):
            self._check()
            self.path.unlink(missing_ok=True)
            self._owned = None
            return True

    def delete_confirmed(self, token):
        # A corrupt record is deletable via explicit user approval, without
        # accepting it as a valid session. The same digest check still applies.
        previous = self._owned
        self.adopt(token)
        try:
            self.clear_owned()
        except (OSError, ValueError):
            self._owned = previous
            raise

    def deletion_token(self):
        return self._read()[1]
