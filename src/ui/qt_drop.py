"""Validate local file drops independently of Qt and device readers.

Never silently select the first of several device files: that can discard edits
or make users believe multiple lists were imported.
"""
from pathlib import Path


def select_drop_file(paths):
    """Return the sole existing regular file or raise a human-readable error.

    The device loader (not the extension) is responsible for format validation.
    """
    candidates = list(paths)
    if len(candidates) != 1:
        raise ValueError('Bir seferde yalnızca tek kanal dosyası bırakın.')
    raw = candidates[0]
    if not isinstance(raw, (str, Path)) or not str(raw).strip():
        raise ValueError('Geçerli bir yerel dosya seçin.')
    path = Path(raw)
    if not path.is_file():
        raise ValueError('Sürüklenen öğe mevcut bir dosya değil.')
    return path
