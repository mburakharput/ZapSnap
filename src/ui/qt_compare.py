"""Pure, read-only channel identity comparison for the Qt interface."""
from collections import Counter


def compare_channels(current, other):
    """Compare identities as multisets so duplicate channels are not silently lost."""
    first = Counter(c.identity() for c in current)
    second = Counter(c.identity() for c in other)
    a_names = {c.identity(): c.name for c in current}
    b_names = {c.identity(): c.name for c in other}
    only_a = first - second
    only_b = second - first
    return {
        'current': len(current), 'other': len(other),
        'common': sum((first & second).values()),
        'only_current': [a_names[key] for key, count in only_a.items() for _ in range(count)],
        'only_other': [b_names[key] for key, count in only_b.items() for _ in range(count)],
    }
