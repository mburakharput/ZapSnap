"""Side-effect-free category suggestions and CSV for the Qt migration."""
from __future__ import annotations

import csv
import io

from src.channels.zapsnap_legacy_core import DEFAULT_CATEGORIES, classification_state

FIELDS = ('Kanal', 'Mevcut kategori', 'Önerilen kategori', 'Eşleşme nedeni', 'Güven düzeyi')


def build_classification_report(channels, categories=None, overrides=None, verified=None):
    categories = list(DEFAULT_CATEGORIES if categories is None else categories)
    output = []
    for channel in channels:
        suggestion, reason, confidence = classification_state(
            channel, categories, overrides, verified)
        output.append(dict(zip(FIELDS, (
            channel.name, channel.group, suggestion, reason, confidence))))
    return output


def classification_csv(rows):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=FIELDS, extrasaction='ignore')
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


# Only strong, reproducible sources are enabled by default. Suggestions based on
# loose name matches or unverified user preferences require a separate opt-in.
TRUSTED_CONFIDENCES = frozenset({'Onaylı', 'Sözlük', 'Biçim'})


def classification_proposal(channels, report, *, include_uncertain=False):
    """Preview category changes without mutating channels or user data.

    Report rows are positional; names and previous categories must still match
    the current buffer. This prevents applying stale proposals after edits or
    opening a different list. Returns (proposed_channels, changed_count,
    skipped_count), suitable for one undoable ChannelState.apply_proposal call.
    """
    from dataclasses import replace

    if len(channels) != len(report):
        raise ValueError('Kanal listesi değişmiş; sınıflandırma raporunu yenileyin.')
    proposed = []
    changed = skipped = 0
    for channel, row in zip(channels, report):
        if (channel.name != row.get('Kanal') or
                channel.group != row.get('Mevcut kategori')):
            raise ValueError('Kanal listesi değişmiş; sınıflandırma raporunu yenileyin.')
        target = row.get('Önerilen kategori')
        if not isinstance(target, str) or not target.strip() or target == channel.group:
            proposed.append(replace(channel, attrs=dict(channel.attrs)))
            continue
        if include_uncertain or row.get('Güven düzeyi') in TRUSTED_CONFIDENCES:
            proposed.append(replace(channel, group=target, attrs=dict(channel.attrs)))
            changed += 1
        else:
            proposed.append(replace(channel, attrs=dict(channel.attrs)))
            skipped += 1
    return proposed, changed, skipped
