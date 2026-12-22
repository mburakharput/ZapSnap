"""Explicit, non-destructive migration of legacy *settings* to ZapSnap.

No migration happens on import or during application startup.  Only the
listed application-owned settings may be copied, after caller approval.
Sources are never modified, and existing destinations are never overwritten.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path
from src.storage.zapsnap_file_lock import settings_lock

LEGACY_DIR = '.tv_kanal_duzenleyici'
NEW_DIR = '.zapsnap'
SETTINGS_FILES = (
    'kategori_sablonu.json',
    'kategori_tercihleri.json',
    'ulke_tercihleri.json',
    'kapsam_tercihleri.json',
    'dogrulanmis_kanallar_v046.json',
)
MAX_SETTINGS_SIZE = 2 * 1024 * 1024


def _dirs(home=None):
    home = Path(home) if home is not None else Path.home()
    return home / LEGACY_DIR, home / NEW_DIR


def _safe_source(path):
    return (path.is_file() and not path.is_symlink()
            and path.stat().st_size <= MAX_SETTINGS_SIZE)


def inventory(home=None):
    """Read-only inventory: never parse/return personal preference contents."""
    old, new = _dirs(home)
    result = []
    for name in SETTINGS_FILES:
        source = old / name
        target = new / name
        try:
            result.append({'name': name, 'available': _safe_source(source),
                           'already_exists': target.exists() or target.is_symlink()})
        except OSError:
            result.append({'name': name, 'available': False, 'already_exists': False})
    return result


def migrate_settings(home=None, *, approved=False):
    """Copy only validated JSON settings, with explicit approval and no overwrite."""
    if approved is not True:
        raise PermissionError('Ayar geçişi kullanıcı onayı gerektirir.')
    old, new = _dirs(home)
    if old.is_symlink() or new.is_symlink():
        raise ValueError('Sembolik bağlantılı ayar dizini kabul edilmedi.')
    # Invalid/nonexistent sources must not create even an empty destination directory.
    candidates = []
    for entry in inventory(home):
        if not entry['available'] or entry['already_exists']:
            continue
        try:
            json.loads((old / entry['name']).read_text(encoding='utf-8-sig'))
        except (OSError, UnicodeError, ValueError):
            continue
        candidates.append(entry['name'])
    if not candidates:
        return []
    with settings_lock(new):
        copied = []
        for entry in inventory(home):
            if not entry['available'] or entry['already_exists']:
                continue
            source = old / entry['name']
            # Confirm syntactic validity before copying a setting.
            try:
                data = source.read_bytes()
                json.loads(data.decode('utf-8-sig'))
            except (OSError, UnicodeError, ValueError):
                continue
            new.mkdir(parents=True, exist_ok=True)
            destination = new / entry['name']
            # 'x' prevents replacing a file created since the inventory.
            with destination.open('xb') as output:
                output.write(data)
                output.flush()
                os.fsync(output.fileno())
            copied.append(entry['name'])
        return copied
