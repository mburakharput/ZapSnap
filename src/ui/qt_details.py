"""Safe, UI-independent display data for the Qt channel inspector."""
from __future__ import annotations

from collections.abc import Mapping

BASIC = (
    ('name', 'Kanal adı'),
    ('group', 'Grup'),
    ('tvg_id', 'TVG kimliği'),
    ('url', 'Yayın adresi'),
    ('logo', 'Logo'),
    ('favorite', 'Favori'),
)

def display_value(value: object) -> str:
    """Render arbitrary channel metadata without interpreting HTML or scripts."""
    if value is None:
        return '—'
    if isinstance(value, bool):
        return 'Evet' if value else 'Hayır'
    if isinstance(value, (list, tuple, set)):
        text = ', '.join(str(x) for x in sorted(value, key=str) if x is not None)
        return text or '—'
    if isinstance(value, Mapping):
        return ', '.join(f'{k}: {v}' for k, v in sorted(value.items(), key=lambda x: str(x[0]))) or '—'
    return str(value) or '—'

def describe_channel(channel: object) -> list[tuple[str, str]]:
    """Return stable, read-only rows for channel and device-specific metadata."""
    result = [(label, display_value(getattr(channel, key, None))) for key, label in BASIC]
    attrs = getattr(channel, 'attrs', None)
    if isinstance(attrs, Mapping):
        for key, value in sorted(attrs.items(), key=lambda x: str(x[0]).casefold()):
            if str(key).startswith('_') or value is None:
                continue
            result.append((str(key), display_value(value)))
    return result
