"""Local, bounded, opt-in-to-restore crash recovery for ZapSnap work copies.

Writing is only performed after user edits, never on import. No source or device
backup is opened for writing. The recovery file is local and is never uploaded.
"""
from __future__ import annotations

import json
import hashlib
import os
import tempfile
from dataclasses import asdict
from pathlib import Path

MAX_BYTES = 16 * 1024 * 1024
MAX_CHANNELS = 100000
RECOVERY_FILE = 'unfinished-session.json'
_FIELDS = ('name', 'url', 'tvg_id', 'group', 'logo', 'favorite', 'attrs')


def recovery_path(home=None):
    return (Path(home) if home is not None else Path.home()) / '.zapsnap' / RECOVERY_FILE


def _validate_dir(folder, *, create=False):
    if folder.is_symlink():
        raise ValueError('Kurtarma klasörü sembolik bağlantı olamaz.')
    if create:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError('Kurtarma dizini güvenli değil.')


def _validate_channels(channels):
    if not isinstance(channels, list) or len(channels) > MAX_CHANNELS:
        raise ValueError('Kurtarma kaydı kanal sınırını aşıyor.')
    clean = []
    for channel in channels:
        if not isinstance(channel, dict) or set(channel) != set(_FIELDS):
            raise ValueError('Kurtarma kayıt alanları uyumsuz.')
        if any(not isinstance(channel[key], str) for key in ('name', 'url', 'tvg_id', 'group', 'logo')):
            raise ValueError('Kurtarma kaydı metin alanları geçersiz.')
        if not isinstance(channel['favorite'], bool) or not isinstance(channel['attrs'], dict):
            raise ValueError('Kurtarma kaydı alan türü geçersiz.')
        clean.append(channel)
    return clean


def _validate_history(history, channels):
    if history is None:
        return None
    if not isinstance(history, dict) or set(history) != {'states', 'cursor'}:
        raise ValueError('Kurtarma geçmişi geçersiz.')
    states = history['states']
    cursor = history['cursor']
    if (not isinstance(states, list) or not 1 <= len(states) <= 51
            or type(cursor) is not int or not 0 <= cursor < len(states)):
        raise ValueError('Kurtarma geçmişi sınırları geçersiz.')
    for state in states:
        _validate_channels(state)
    if states[cursor] != channels:
        raise ValueError('Kurtarma geçmişinin etkin kaydı kanallarla eşleşmiyor.')
    return history


def preference_fingerprint(paths):
    """Read-only bounded digest of ZapSnap's five persistent setting files.

    Missing files get distinct markers. No preference data is embedded in the
    recoverable channel session; stale histories cannot override disk settings.
    """
    if not isinstance(paths, dict) or set(paths) != {'category', 'country', 'scope', 'verified', 'template'}:
        raise ValueError('Tercih parmak izi dosyaları eksik.')
    digest = hashlib.sha256()
    for name in sorted(paths):
        path = Path(paths[name])
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise ValueError('Güvensiz tercih dosyası: ' + name)
        digest.update(name.encode('ascii') + b'\0')
        if not path.exists():
            digest.update(b'MISSING\0')
            continue
        with path.open('rb') as inp:
            data = inp.read(2 * 1024 * 1024 + 1)
        if len(data) > 2 * 1024 * 1024:
            raise ValueError('Tercih dosyası çok büyük: ' + name)
        digest.update(len(data).to_bytes(8, 'big'))
        digest.update(hashlib.sha256(data).digest())
    return digest.hexdigest()


def history_is_current(session, paths):
    """Legacy sessions never claim settings-safe history restoration."""
    token = session.get('preferences_sha256')
    if session.get('schema') != 3 or not isinstance(token, str):
        return False
    try:
        return token == preference_fingerprint(paths)
    except (OSError, ValueError):
        # Reading failed or a file was replaced unsafely. Never restore an
        # undo/redo sequence if its disk preference identity is uncertain.
        return False


def save_session(channels, *, source=None, home=None, history=None, preferences_sha256=None):
    """Atomically replace only ZapSnap's own recovery file, never the source."""
    clean = _validate_channels([asdict(c) if not isinstance(c, dict) else c for c in channels])
    safe_history = _validate_history(history, clean)
    if preferences_sha256 is not None and (not isinstance(preferences_sha256, str)
            or len(preferences_sha256) != 64 or any(c not in '0123456789abcdef' for c in preferences_sha256)):
        raise ValueError('Tercih parmak izi geçersiz.')
    record = {'schema': 3 if preferences_sha256 is not None else (2 if safe_history is not None else 1),
              'source': str(source) if source else None, 'channels': clean}
    if safe_history is not None:
        record['history'] = safe_history
    if preferences_sha256 is not None:
        record['preferences_sha256'] = preferences_sha256
    encoded = json.dumps(record, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')
    if len(encoded) > MAX_BYTES:
        raise ValueError('Oturum kurtarma kaydı boyut sınırını aşıyor.')
    path = recovery_path(home)
    _validate_dir(path.parent, create=True)
    if path.is_symlink():
        raise ValueError('Kurtarma dosyası sembolik bağlantı olamaz.')
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix='.session-', suffix='.tmp')
    try:
        with os.fdopen(descriptor, 'wb') as output:
            os.chmod(temporary, 0o600)
            output.write(encoded)
            output.flush()
            os.fsync(output.fileno())
        if path.is_symlink():
            raise ValueError('Kurtarma dosyası sembolik bağlantı olamaz.')
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return path


def load_session(*, home=None):
    """Read only; callers must explicitly ask before applying this to the UI."""
    path = recovery_path(home)
    if not path.parent.exists():
        return None
    _validate_dir(path.parent)
    if path.is_symlink():
        raise ValueError('Kurtarma dosyası sembolik bağlantı olamaz.')
    try:
        with path.open('rb') as data:
            raw = data.read(MAX_BYTES + 1)
    except FileNotFoundError:
        return None
    if len(raw) > MAX_BYTES:
        raise ValueError('Kurtarma kaydı çok büyük.')
    document = json.loads(raw.decode('utf-8'))
    if (not isinstance(document, dict) or type(document.get('schema')) is not int
            or document['schema'] not in (1, 2, 3)
            or set(document) != ({'schema', 'source', 'channels'} if document['schema'] == 1
                                else {'schema', 'source', 'channels', 'history'} if document['schema'] == 2
                                else {'schema', 'source', 'channels', 'preferences_sha256'}
                                     | ({'history'} if 'history' in document else set()))
            or document['source'] is not None and not isinstance(document['source'], str)):

        raise ValueError('Kurtarma kaydı sürümü veya alanları geçersiz.')
    _validate_channels(document['channels'])
    if document['schema'] == 3:
        token = document['preferences_sha256']
        if not isinstance(token, str) or len(token) != 64 or any(c not in '0123456789abcdef' for c in token):
            raise ValueError('Kurtarma tercih parmak izi geçersiz.')
    if 'history' in document:
        _validate_history(document['history'], document['channels'])
    return document


def discard_session(*, home=None):
    path = recovery_path(home)
    if not path.parent.exists():
        return
    _validate_dir(path.parent)
    if path.is_symlink():
        raise ValueError('Kurtarma dosyası sembolik bağlantı olamaz.')
    path.unlink(missing_ok=True)
