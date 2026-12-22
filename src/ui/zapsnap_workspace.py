"""Pure sidebar and named favorites ordering helpers.

Views never mutate channel data; favorite sorting preserves all non-member slots.
"""
from copy import deepcopy
from src.favorites.zapsnap_favorites import available_groups, groups_for


def sidebar_entries(channels, categories, empty_favorites=()):
    """Return (type, identifier, label) entries with stable non-display keys."""
    entries = [('all', '', f'📺 Tüm Kanallar  ({len(channels)})'),
               ('default', '', f'★ Favoriler  ({sum(bool(c.favorite) for c in channels)})')]
    for category in categories:
        entries.append(('category', category, f'{category}  ({sum(c.group == category for c in channels)})'))
    groups = available_groups(channels)
    present = {x.casefold() for x in groups}
    groups = sorted(groups + [x for x in empty_favorites if x.casefold() not in present], key=str.casefold)
    if groups:
        entries.append(('heading', '', '── ÖZEL FAVORİ LİSTELERİ ──'))
        for name in groups:
            count = sum(name.casefold() in {g.casefold() for g in groups_for(c)} for c in channels)
            entries.append(('named', name, f'☆ {name}  ({count})'))
    return entries


def visible_in_view(channel, view):
    kind, value = view
    if kind == 'all': return True
    if kind == 'default': return bool(channel.favorite)
    if kind == 'category': return channel.group == value
    if kind == 'named': return value.casefold() in {g.casefold() for g in groups_for(channel)}
    return False


def sort_named_favorites(channels, name, *, reverse=False):
    """Sort only member slots alphabetically, retaining other slots exactly."""
    if not isinstance(name, str) or not name.strip() or name not in available_groups(channels):
        raise ValueError('Geçerli bir özel favori listesi seçin.')
    slots = [i for i, c in enumerate(channels) if visible_in_view(c, ('named', name))]
    result = deepcopy(channels)
    ordered = sorted((result[i] for i in slots), key=lambda c: c.name.casefold(), reverse=reverse)
    for i, c in zip(slots, ordered): result[i] = c
    return result, sum(a != b for a, b in zip(channels, result))
