"""Explicit conflict-resolution previews for imported channel lists.

No source file is written; an ambiguous identity is *never* silently updated.
"""
from collections import Counter
from copy import deepcopy

MAX_CONFLICTS = 200


def plan_merge(existing, incoming):
    old = Counter(ch.identity() for ch in existing)
    new = Counter(ch.identity() for ch in incoming)
    ambiguous = sorted(key for key in old.keys() | new.keys()
                       if old[key] > 1 or new[key] > 1)
    if len(ambiguous) > MAX_CONFLICTS:
        raise ValueError('200 üzerinde belirsiz kimlik var; önce kaynak listeleri ayırın.')
    return ambiguous


def resolve_merge(existing, incoming, decisions):
    """Return a new merged list and summary. Decisions: keep / append.

    Existing unique matches get refreshed URLs/logos only; all old records
    and preferences are preserved, new unique records are appended.
    Ambiguous input records are appended only with explicit per-key consent.
    """
    ambiguous = plan_merge(existing, incoming)
    ambiguous_set = set(ambiguous)
    if set(decisions) - ambiguous_set or any(x not in ('keep', 'append') for x in decisions.values()):
        raise ValueError('Geçersiz birleştirme kararı.')
    if any(key not in decisions for key in ambiguous):
        raise ValueError('Bütün belirsiz kimlikler için karar gerekli.')
    old_count = Counter(ch.identity() for ch in existing)
    new_count = Counter(ch.identity() for ch in incoming)
    unique_new = {ch.identity(): ch for ch in incoming if new_count[ch.identity()] == 1
                  and ch.identity() not in ambiguous_set}
    old_keys = {ch.identity() for ch in existing}
    proposed = deepcopy(existing)
    updated = 0
    for idx, original in enumerate(existing):
        key = original.identity()
        if key in unique_new and old_count[key] == 1:
            source = unique_new[key]
            if proposed[idx].url != source.url or (source.logo and proposed[idx].logo != source.logo):
                proposed[idx].url = source.url
                proposed[idx].logo = source.logo or proposed[idx].logo
                updated += 1
    added = 0
    for item in incoming:
        key = item.identity()
        if key not in old_keys and key not in ambiguous_set:
            proposed.append(deepcopy(item)); added += 1
        elif key in ambiguous_set and decisions[key] == 'append':
            # Avoid exact copies, even when the user asked to append a group.
            if item not in proposed:
                proposed.append(deepcopy(item)); added += 1
    return proposed, {'updated': updated, 'added': added,
                      'conflicts': len(ambiguous), 'preserved': len(existing)}
