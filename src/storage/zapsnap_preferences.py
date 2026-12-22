"""Crash-recoverable, best-effort atomic group updates for local preferences.

A small rollback journal is committed before individual JSON replacements. The
journal contains ONLY previous preference file bytes, never device backups.
If interrupted, recover() restores originals before any preferences are read.
A failed rollback deliberately retains the journal for a subsequent recovery.
"""
from __future__ import annotations

import base64
import json
import os
import tempfile
from pathlib import Path
from src.storage.zapsnap_file_lock import settings_lock

NAMES = ('category', 'country', 'scope', 'verified')
OPTIONAL_NAME = 'template'
MAX_BYTES = 2 * 1024 * 1024
JOURNAL = '.zapsnap-preferences-rollback.json'


def _safe_path(path: Path):
    if path.is_symlink():
        raise OSError('Sembolik bağlantılı tercih dosyası reddedildi: ' + str(path))
    if path.exists() and not path.is_file():
        raise OSError('Tercih yolu dosya değil: ' + str(path))


def _write_atomic(path: Path, content: bytes):
    path.parent.mkdir(parents=True, exist_ok=True)
    _safe_path(path)
    fd, tmp = tempfile.mkstemp(prefix='.zapsnap-', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def _read_original(path: Path):
    _safe_path(path)
    if not path.exists():
        return None
    if path.stat().st_size > MAX_BYTES:
        raise ValueError('Tercih dosyası güvenli boyut sınırını aşıyor')
    return path.read_bytes()


def _json_bytes(data, name=None):
    if name == OPTIONAL_NAME:
        if (not isinstance(data, list) or not data or len(data) > 1000
                or any(not isinstance(v, str) or not v.strip() or len(v) > 200 for v in data)
                or len(set(data)) != len(data)):
            raise ValueError('Geçersiz kategori şablonu')
        data = {'categories': data}
    if not isinstance(data, dict):
        raise ValueError('Tercih verisi sözlük olmalı')
    result = (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode('utf-8')
    if len(result) > MAX_BYTES:
        raise ValueError('Tercih verisi güvenli boyut sınırını aşıyor')
    return result


class PreferenceStore:
    def __init__(self, paths):
        if set(paths) not in (set(NAMES), set(NAMES) | {OPTIONAL_NAME}):
            raise ValueError('Geçersiz tercih dosyası listesi')
        self.names = NAMES + (OPTIONAL_NAME,) if OPTIONAL_NAME in paths else NAMES
        self.paths = {name: Path(paths[name]) for name in self.names}
        parent = self.paths['category'].parent.resolve()
        if any(p.parent.resolve() != parent for p in self.paths.values()):
            raise ValueError('Tercih dosyaları aynı dizinde olmalı')
        self.journal = parent / JOURNAL
        if any(p.name == JOURNAL for p in self.paths.values()):
            raise ValueError('Tercih dosyasıyla günlük çakışıyor')

    def recover(self):
        """Recover under the same cross-process lock used by writers."""
        with settings_lock(self.journal.parent):
            return self._recover_unlocked()

    def _recover_unlocked(self):
        """Restore pre-transaction bytes; caller must own the lock."""
        _safe_path(self.journal)
        if not self.journal.exists():
            return False
        if self.journal.stat().st_size > MAX_BYTES * (8 if OPTIONAL_NAME in self.names else 6):
            raise ValueError('Geri alma günlüğü çok büyük')
        raw = json.loads(self.journal.read_text(encoding='utf-8'))
        if (raw.get('schema') not in (1, 2) or not isinstance(raw.get('originals'), dict)
                or set(raw['originals']) not in (set(NAMES), set(self.names))
                or (raw['schema'] == 2 and (OPTIONAL_NAME not in self.names or set(raw['originals']) != set(self.names)))):
            raise ValueError('Geri alma günlüğü geçersiz')
        journal_names = tuple(raw['originals'])
        originals = {}
        for name in journal_names:
            encoded = raw['originals'][name]
            if encoded is None:
                originals[name] = None
            elif isinstance(encoded, str):
                decoded = base64.b64decode(encoded, validate=True)
                if len(decoded) > MAX_BYTES:
                    raise ValueError('Geri alma verisi çok büyük')
                originals[name] = decoded
            else:
                raise ValueError('Geri alma günlüğü geçersiz')
        # Verify every target before any write.
        for path in self.paths.values():
            _safe_path(path)
        for name in journal_names:
            previous = originals[name]
            path = self.paths[name]
            if previous is None:
                path.unlink(missing_ok=True)
            else:
                _write_atomic(path, previous)
        self.journal.unlink()
        return True

    def commit(self, values):
        """Persist all configured settings under a cross-process lock."""
        with settings_lock(self.journal.parent):
            return self._commit_unlocked(values)

    def _commit_unlocked(self, values):
        """Crash-recoverable transaction; caller must own the lock."""
        if set(values) != set(self.names):
            raise ValueError('Eksik tercih kaydı')
        self._recover_unlocked()
        prepared = {name: _json_bytes(values[name], name) for name in self.names}
        originals = {name: _read_original(self.paths[name]) for name in self.names}
        if all(originals[name] == prepared[name] for name in self.names):
            return False
        journal = {'schema': 2 if OPTIONAL_NAME in self.names else 1, 'originals': {name: (
            base64.b64encode(originals[name]).decode('ascii')
            if originals[name] is not None else None) for name in self.names}}
        _write_atomic(self.journal, (json.dumps(journal, sort_keys=True) + '\n').encode('utf-8'))
        try:
            for name in self.names:
                if originals[name] != prepared[name]:
                    _write_atomic(self.paths[name], prepared[name])
        except BaseException:
            # If recovery also fails, retain journal and surface the failure.
            self._recover_unlocked()
            raise
        self.journal.unlink()
        return True
