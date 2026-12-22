"""Conservative read-only channel list analysis.

A match is evidence for review, not permission to delete or merge records.
The module never opens or writes device files.
"""
from collections import defaultdict
from dataclasses import asdict
from difflib import SequenceMatcher


def _text(value):
    return ' '.join(str(value or '').casefold().split())


def duplicate_candidates(channels, *, limit=2000):
    """Return possible duplicate pairs, grouped by evidence strength.

    Multiple identical names alone are weak evidence; HD and SD are not merged.
    """
    if not isinstance(limit, int) or limit < 1:
        raise ValueError('Geçersiz rapor kapasitesi')
    indexes = {'service_id': defaultdict(list), 'stream_url': defaultdict(list),
               'name': defaultdict(list)}
    for i, channel in enumerate(channels):
        for kind, value in (
            ('service_id', getattr(channel, 'tvg_id', '')),
            ('stream_url', getattr(channel, 'url', '')),
            ('name', getattr(channel, 'name', '')),
        ):
            key = _text(value)
            if key:
                indexes[kind][key].append(i)
    pairs = {}
    for kind, values in indexes.items():
        for matching in values.values():
            for a_index, a in enumerate(matching):
                for b in matching[a_index + 1:]:
                    key = (a, b)
                    if key in pairs:
                        pairs[key].add(kind)
                    elif len(pairs) < limit:
                        pairs[key] = {kind}
                    else:
                        break
                if len(pairs) >= limit:
                    break
            if len(pairs) >= limit:
                break
    return [{'indexes': key, 'evidence': sorted(reasons),
             'review_required': True} for key, reasons in sorted(pairs.items())]


def list_changes(before, after):
    """Summarize changes only for uniquely identifiable channels.

    Ambiguous IDs are deliberately excluded from destructive conclusions.
    """
    def buckets(seq):
        result = defaultdict(list)
        for idx, item in enumerate(seq):
            identity = item.identity()
            result[identity].append((idx, item))
        return result
    old = buckets(before)
    new = buckets(after)
    ambiguous = sorted(key for key in (old.keys() | new.keys())
                       if len(old.get(key, ())) > 1 or len(new.get(key, ())) > 1)
    unique_old = {key: value[0] for key, value in old.items() if len(value) == 1 and key not in ambiguous}
    unique_new = {key: value[0] for key, value in new.items() if len(value) == 1 and key not in ambiguous}
    added = sorted(unique_new.keys() - unique_old.keys())
    removed = sorted(unique_old.keys() - unique_new.keys())
    shared = unique_old.keys() & unique_new.keys()
    moved = sorted(key for key in shared if unique_old[key][0] != unique_new[key][0])
    modified = sorted(key for key in shared if asdict(unique_old[key][1]) != asdict(unique_new[key][1]))
    return {'added': added, 'removed': removed, 'moved': moved,
            'modified': modified, 'ambiguous': ambiguous}
