"""Portable, non-destructive named favorite sets stored in channel attributes.

The built-in Channel.favorite flag remains the default list. Extra lists are
metadata only and are never written into proprietary device backup formats.
"""
from copy import deepcopy
import re

KEY = 'zapsnap-favorite-groups'
MAX_GROUPS = 16
MAX_NAME = 40


def validate_name(name):
    if not isinstance(name, str):
        raise ValueError('Favori liste adı metin olmalı.')
    name = name.strip()
    if not (1 <= len(name) <= MAX_NAME) or not re.fullmatch(r'[\w\- ]+', name, flags=re.UNICODE):
        raise ValueError('Liste adı 1–40 karakter olmalı; harf, sayı, boşluk, - veya _ kullanın.')
    return name


def groups_for(channel):
    raw = channel.attrs.get(KEY, '') if isinstance(channel.attrs, dict) else ''
    if not isinstance(raw, str) or len(raw) > 1024:
        return ()
    parts = raw.split('|') if raw else []
    clean = []
    for part in parts:
        try:
            name = validate_name(part)
        except ValueError:
            return ()
        if name.casefold() not in {x.casefold() for x in clean}:
            clean.append(name)
    return tuple(clean) if len(clean) <= MAX_GROUPS else ()


def available_groups(channels):
    names = {}
    for channel in channels:
        for name in groups_for(channel):
            names.setdefault(name.casefold(), name)
    return sorted(names.values(), key=str.casefold)


def edit_membership(channels, indexes, group, *, add):
    """Preview list membership change without mutating caller objects."""
    group = validate_name(group)
    selected = tuple(indexes)
    if not selected or len(set(selected)) != len(selected) or any(type(i) is not int or i < 0 or i >= len(channels) for i in selected):
        raise ValueError('Geçersiz kanal seçimi.')
    proposed = deepcopy(channels)
    changed = 0
    for idx in selected:
        channel = proposed[idx]
        names = list(groups_for(channel))
        matching = [x for x in names if x.casefold() == group.casefold()]
        if add and not matching:
            if len(names) >= MAX_GROUPS:
                raise ValueError('Bir kanal en fazla 16 favori listesine eklenebilir.')
            names.append(group)
        elif not add and matching:
            names = [x for x in names if x.casefold() != group.casefold()]
        else:
            continue
        if not isinstance(channel.attrs, dict):
            raise ValueError('Kanalın özellik verileri geçersiz.')
        if names:
            channel.attrs[KEY] = '|'.join(names)
        else:
            channel.attrs.pop(KEY, None)
        changed += 1
    return proposed, changed


def rename_group(channels, old_name, new_name):
    old_name, new_name = validate_name(old_name), validate_name(new_name)
    proposed = deepcopy(channels)
    count = 0
    for channel in proposed:
        names = list(groups_for(channel))
        if not any(n.casefold() == old_name.casefold() for n in names):
            continue
        if any(n.casefold() == new_name.casefold() for n in names if n.casefold() != old_name.casefold()):
            raise ValueError('Kanal zaten yeni favori listesine ait.')
        channel.attrs[KEY] = '|'.join(new_name if n.casefold() == old_name.casefold() else n for n in names)
        count += 1
    return proposed, count
