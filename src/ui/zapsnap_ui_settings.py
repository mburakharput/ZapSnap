"""Validated, atomic, app-local UI preferences; never mutate channel files."""
import json
import os
import tempfile
from pathlib import Path

from src.favorites.zapsnap_favorites import MAX_GROUPS, validate_name
from src.ui.zapsnap_columns import COLUMNS, normalize_layout

DEFAULT = {'theme': 'system', 'pane_widths': [180, 310], 'empty_favorites': [],
           'column_visible': list(COLUMNS), 'column_order': list(COLUMNS)}


def normalize(data):
    if not isinstance(data, dict):
        raise ValueError('Arayüz ayarları nesne olmalı.')
    theme = data.get('theme', 'system')
    if theme not in ('system', 'light', 'dark'):
        raise ValueError('Geçersiz görünüm seçimi.')
    widths = data.get('pane_widths', [180, 310])
    if (not isinstance(widths, list) or len(widths) != 2 or
            any(type(v) is not int or not 130 <= v <= 650 for v in widths)):
        raise ValueError('Geçersiz panel boyutları.')
    raw = data.get('empty_favorites', [])
    if not isinstance(raw, list) or len(raw) > MAX_GROUPS:
        raise ValueError('Geçersiz boş favori listeleri.')
    names = []
    for item in raw:
        name = validate_name(item)
        if name.casefold() in {x.casefold() for x in names}:
            raise ValueError('Tekrarlanan favori listesi.')
        names.append(name)
    columns = normalize_layout(data.get('column_visible'), data.get('column_order'))
    return {'theme': theme, 'pane_widths': widths[:], 'empty_favorites': names, **columns}


def read(path):
    target = Path(path)
    if target.is_symlink():
        raise ValueError('Sembolik bağlantı arayüz ayarı okunamaz.')
    if not target.exists():
        return normalize(DEFAULT)
    if target.stat().st_size > 32768:
        raise ValueError('Arayüz ayarları boyut sınırını aştı.')
    return normalize(json.loads(target.read_text(encoding='utf-8')))


def write(path, data):
    target = Path(path)
    payload = json.dumps(normalize(data), ensure_ascii=False, indent=2).encode('utf-8')
    if target.is_symlink() or target.parent.is_symlink():
        raise ValueError('Sembolik bağlantıya arayüz ayarı yazılamaz.')
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix='.ui-', suffix='.tmp')
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        if target.is_symlink():
            raise ValueError('Ayar hedefi değişti.')
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
