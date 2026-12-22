"""Side-effect-free channel tools for search, previewed edits and stable sorting.

Only the caller commits approved changes to the live list or preferences.
No device file or user setting is read or written here.
"""
from copy import deepcopy
import re
import shlex
from urllib.parse import urlsplit


FIELD_NAMES = {
    'ad': 'name', 'name': 'name', 'kategori': 'group', 'group': 'group',
    'id': 'tvg_id', 'servis': 'tvg_id', 'url': 'url', 'logo': 'logo',
    'kalite': 'quality', 'quality': 'quality',
    'ulke': 'country', 'ülke': 'country', 'country': 'country',
    'uydu': 'satellite', 'satellite': 'satellite',
    'frekans': 'frequency', 'frequency': 'frequency',
    'sifre': 'encryption', 'şifre': 'encryption', 'encryption': 'encryption',
    'favori': 'favorite', 'favorite': 'favorite',
    'kapsam': 'scope', 'scope': 'scope',
}


def parse_search(value):
    """Terms can use field:value, a quoted value, or -field:value.

    Unknown fields and syntax errors are rejected rather than silently ignored.
    A bare word searches the textual fields. Multiple terms are AND-ed.
    """
    if not isinstance(value, str) or len(value) > 512:
        raise ValueError('Arama en fazla 512 karakter olabilir.')
    try:
        tokens = shlex.split(value)
    except ValueError:
        raise ValueError('Arama tırnakları kapatılmamış.') from None
    if len(tokens) > 24:
        raise ValueError('En fazla 24 arama koşulu kullanılabilir.')
    conditions = []
    for token in tokens:
        negative = token.startswith('-')
        if negative:
            token = token[1:]
        if not token:
            raise ValueError('Boş arama koşulu.')
        if ':' in token:
            field, val = token.split(':', 1)
            key = FIELD_NAMES.get(field.casefold())
            if key is None:
                raise ValueError('Bilinmeyen arama alanı: ' + field)
            if not val:
                raise ValueError('Boş arama değeri: ' + field)
        else:
            key, val = '*', token
        conditions.append((key, val.casefold(), negative))
    return tuple(conditions)


def matches_query(conditions, fields):
    """fields is a mapping of canonical keys to strings; never mutates input."""
    values = {key: str(v or '').casefold() for key, v in fields.items()}
    for key, val, negative in conditions:
        if key == '*':
            found = any(val in x for x in values.values())
        else:
            found = val in values.get(key, '')
        if found == negative:
            return False
    return True


def _validate_logo(value):
    if not value:
        return ''
    if len(value) > 2048 or any(ord(char) < 32 for char in value):
        raise ValueError('Logo adresi geçersiz.')
    url = urlsplit(value)
    if url.scheme not in ('https', 'http') or not url.hostname or url.username or url.password:
        raise ValueError('Logo için geçerli HTTP(S) adresi kullanın.')
    return value


def bulk_preview(channels, indices, *, group=None, name_prefix='', name_suffix='',
                 favorite='keep', logo=None):
    """Return a new list and change details. Unselected records stay unchanged.

    UI must confirm the result before assigning it. No persistent preference writes.
    """
    if favorite not in ('keep', 'yes', 'no'):
        raise ValueError('Favori seçimi geçersiz.')
    if any(not isinstance(part, str) or len(part) > 80 or any(ord(c) < 32 for c in part)
           for part in (name_prefix, name_suffix)):
        raise ValueError('Kanal adı eki geçersiz.')
    if group is not None and (not isinstance(group, str) or len(group) > 120 or any(ord(c) < 32 for c in group)):
        raise ValueError('Kategori adı geçersiz.')
    if logo is not None:
        logo = _validate_logo(logo.strip())
    chosen = list(indices)
    if not chosen or len(set(chosen)) != len(chosen) or any(type(i) is not int or i < 0 or i >= len(channels) for i in chosen):
        raise ValueError('Geçersiz kanal seçimi.')
    proposed = deepcopy(channels)
    changes = []
    for idx in chosen:
        channel = proposed[idx]
        old = deepcopy(channel)
        if group is not None:
            channel.group = group.strip()
        if name_prefix or name_suffix:
            channel.name = name_prefix + channel.name + name_suffix
            if not channel.name.strip() or len(channel.name) > 250:
                raise ValueError('Kanal adı boş veya çok uzun.')
        if favorite != 'keep':
            channel.favorite = (favorite == 'yes')
        if logo is not None:
            channel.logo = logo
        if channel != old:
            changes.append((idx, old, deepcopy(channel)))
    return proposed, changes


PRESETS = {
    'tv': ('Ulusal', 'Haber', 'Spor', 'Çocuk', 'Belgesel', 'Müzik', 'Sinema', 'Eğlence'),
    'news': ('Haber', 'Ulusal', 'Spor', 'Belgesel'),
    'family': ('Çocuk', 'Belgesel', 'Ulusal', 'Eğlence'),
}


def sort_preview(channels, preset, *, custom_categories=()):
    """Stable sort; unknown groups retain their original relative order."""
    proposed = deepcopy(channels)
    if preset == 'favorites':
        proposed.sort(key=lambda c: not bool(c.favorite))
    elif preset in ('name_asc', 'name_desc'):
        proposed.sort(key=lambda c: c.name.casefold(), reverse=(preset == 'name_desc'))
    elif preset in PRESETS or preset == 'custom':
        ordering = custom_categories if preset == 'custom' else PRESETS[preset]
        if not isinstance(ordering, (tuple, list)) or len(ordering) > 100 or any(not isinstance(x, str) for x in ordering):
            raise ValueError('Sıralama şablonu geçersiz.')
        rank = {x.strip().casefold(): i for i, x in enumerate(ordering) if x.strip()}
        proposed.sort(key=lambda c: rank.get(c.group.casefold(), len(rank)))
    else:
        raise ValueError('Bilinmeyen sıralama şablonu.')
    changed = sum(a != b for a, b in zip(channels, proposed))
    return proposed, changed
