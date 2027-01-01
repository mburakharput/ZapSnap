"""Transponder change tracking and multi-source RF comparison.

Compares two TransponderCatalog snapshots (e.g. previous vs current snapshot
for change history, or OpenPLi vs OE-Alliance for cross-source verification).
All operations are pure and read-only; no channel list or cache is modified.
"""
from __future__ import annotations

from dataclasses import dataclass
import csv
import io

from src.satellites.rf_audit import rf_orbit
from src.satellites.transponders import Transponder, TransponderCatalog, csv_value


@dataclass(frozen=True)
class TransponderChange:
    kind: str  # 'added', 'removed', 'changed'
    key: tuple
    previous: Transponder | None
    current: Transponder | None
    changed_fields: tuple[str, ...] = ()


@dataclass(frozen=True)
class TransponderDiff:
    added: tuple[Transponder, ...]
    removed: tuple[Transponder, ...]
    changed: tuple[TransponderChange, ...]
    unchanged_count: int
    source_a: str
    source_b: str

    @property
    def has_changes(self) -> bool:
        return bool(self.added or self.removed or self.changed)


def _carrier_key(row: Transponder) -> tuple:
    """Stable RF identity using physical orbit when stated, else position code."""
    orbit = rf_orbit(row)
    loc = f'O:{orbit}' if orbit is not None else f'P:{row.position}'
    return (loc, row.frequency_khz, row.polarization)


def _index_catalog(catalog: TransponderCatalog) -> dict[tuple, Transponder]:
    """Index by carrier key; if duplicates share a key, keep deterministic order via symbol_rate."""
    counts: dict[tuple, int] = {}
    indexed: dict[tuple, Transponder] = {}
    for row in sorted(catalog.rows, key=lambda r: (
        _carrier_key(r), r.symbol_rate, r.system, r.fec_code, r.modulation_code, r.attributes
    )):
        base = _carrier_key(row)
        idx = counts.get(base, 0)
        counts[base] = idx + 1
        indexed[(*base, row.symbol_rate if idx > 0 else 0)] = row
    return indexed


def _changed_fields(old: Transponder, new: Transponder) -> tuple[str, ...]:
    fields = []
    if old.symbol_rate != new.symbol_rate:
        fields.append('symbol_rate')
    if old.system != new.system:
        fields.append('system')
    if old.fec_code != new.fec_code:
        fields.append('fec_code')
    if old.modulation_code != new.modulation_code:
        fields.append('modulation_code')
    if old.attributes != new.attributes and not fields:
        fields.append('attributes')
    return tuple(fields)


def diff_transponders(previous: TransponderCatalog, current: TransponderCatalog) -> TransponderDiff:
    """Compute added, removed, and parameter-changed carriers between two snapshots."""
    old_map = _index_catalog(previous)
    new_map = _index_catalog(current)

    added: list[Transponder] = []
    removed: list[Transponder] = []
    changed: list[TransponderChange] = []
    unchanged = 0

    for key, old_row in old_map.items():
        if key not in new_map:
            removed.append(old_row)
            continue
        new_row = new_map[key]
        diff_fields = _changed_fields(old_row, new_row)
        if diff_fields:
            changed.append(TransponderChange('changed', key, old_row, new_row, diff_fields))
        else:
            unchanged += 1

    for key, new_row in new_map.items():
        if key not in old_map:
            added.append(new_row)

    return TransponderDiff(
        added=tuple(added),
        removed=tuple(removed),
        changed=tuple(changed),
        unchanged_count=unchanged,
        source_a=previous.source,
        source_b=current.source,
    )


def compare_sources(catalog_a: TransponderCatalog, catalog_b: TransponderCatalog) -> TransponderDiff:
    """Alias emphasizing symmetric cross-source comparison (e.g. OpenPLi vs OE-Alliance)."""
    return diff_transponders(catalog_a, catalog_b)


def export_diff_csv(diff: TransponderDiff) -> str:
    """Export transponder differences to spreadsheet-safe CSV."""
    output = io.StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow((
        'status', 'satellite', 'position_code', 'frequency_khz', 'polarization',
        'old_symbol_rate', 'new_symbol_rate', 'old_system', 'new_system',
        'old_fec', 'new_fec', 'old_mod', 'new_mod', 'changed_fields',
    ))
    for row in diff.added:
        writer.writerow((
            'added', csv_value(row.satellite), row.position, row.frequency_khz, row.polarization,
            '', row.symbol_rate, '', row.system, '', csv_value(row.fec_code), '', csv_value(row.modulation_code), '',
        ))
    for row in diff.removed:
        writer.writerow((
            'removed', csv_value(row.satellite), row.position, row.frequency_khz, row.polarization,
            row.symbol_rate, '', row.system, '', csv_value(row.fec_code), '', csv_value(row.modulation_code), '', '',
        ))
    for item in diff.changed:
        old, new = item.previous, item.current
        writer.writerow((
            'changed', csv_value(new.satellite), new.position, new.frequency_khz, new.polarization,
            old.symbol_rate, new.symbol_rate, old.system, new.system,
            csv_value(old.fec_code), csv_value(new.fec_code),
            csv_value(old.modulation_code), csv_value(new.modulation_code),
            ','.join(item.changed_fields),
        ))
    return output.getvalue()
