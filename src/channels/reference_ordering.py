"""Safe, deterministic channel ordering from a reference list.

Supports plain text reference lists (ChanSort-style lines with optional number
and channel name), ZapSnap JSON/CSV lists, and M3U lists. Ambiguous matches
are skipped rather than guessed; caller applies the returned list via undoable
editor state. Source files are never modified.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import csv
import json
import re

MAX_REFERENCE_BYTES = 8 * 1024 * 1024
MAX_REFERENCE_ENTRIES = 50_000


@dataclass(frozen=True)
class ReferenceEntry:
    position: int
    name: str
    service_key: str = ''


@dataclass(frozen=True)
class OrderingResult:
    ordered: tuple
    matched_count: int
    unmatched_count: int
    ambiguous_count: int
    reference_count: int


def _norm_name(value: str) -> str:
    return ' '.join(str(value or '').casefold().split())


def _service_key(attrs: dict | None) -> str:
    if not isinstance(attrs, dict):
        return ''
    sid = attrs.get('service_id')
    tsid = attrs.get('transport_stream_id')
    onid = attrs.get('original_network_id')
    if all(isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in (sid, tsid, onid)) and (sid or tsid or onid):
        return f'{onid}:{tsid}:{sid}'
    return ''


def parse_reference_text(text: str) -> tuple[ReferenceEntry, ...]:
    """Parse line-based reference lists: '1,TRT 1', '1;TRT 1', '1\\tTRT 1', or 'TRT 1'."""
    entries: list[ReferenceEntry] = []
    for line_no, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith(('#', ';', '//')):
            continue
        match = re.match(r'^([0-9]{1,5})\s*[,;\t]\s*(.+)$', line)
        if match:
            pos = int(match.group(1))
            name = match.group(2).strip()
        else:
            pos = len(entries) + 1
            name = line
        if not name:
            continue
        entries.append(ReferenceEntry(position=pos, name=name))
        if len(entries) > MAX_REFERENCE_ENTRIES:
            raise ValueError('Referans liste kayıt sınırı aşıldı.')
    if not entries:
        raise ValueError('Referans listesinde kullanılabilir kanal satırı bulunamadı.')
    return tuple(entries)


def load_reference_list(path: str | Path) -> tuple[ReferenceEntry, ...]:
    """Load a local reference list safely (bounded size, no symlinks)."""
    target = Path(path)
    if target.is_symlink() or not target.is_file():
        raise ValueError('Düzenli ve bağlantı olmayan bir referans dosyası seçin.')
    if target.stat().st_size > MAX_REFERENCE_BYTES:
        raise ValueError('Referans dosyası 8 MiB sınırını aşıyor.')
    suffix = target.suffix.lower()
    raw = target.read_text(encoding='utf-8-sig')
    if suffix == '.json':
        data = json.loads(raw)
        if not isinstance(data, list):
            raise ValueError('Referans JSON bir kanal dizisi olmalıdır.')
        out = []
        for idx, row in enumerate(data, 1):
            if not isinstance(row, dict) or not str(row.get('name', '')).strip():
                continue
            attrs = row.get('attrs') if isinstance(row.get('attrs'), dict) else {}
            out.append(ReferenceEntry(idx, str(row['name']).strip(), _service_key(attrs)))
        if not out:
            raise ValueError('Referans JSON içinde kanal bulunamadı.')
        return tuple(out)
    if suffix == '.csv':
        reader = csv.DictReader(raw.splitlines())
        out = []
        for idx, row in enumerate(reader, 1):
            name = (row.get('name') or row.get('channel name') or '').strip()
            if not name:
                continue
            out.append(ReferenceEntry(idx, name))
        if not out:
            raise ValueError('Referans CSV içinde kanal bulunamadı.')
        return tuple(out)
    if suffix in ('.m3u', '.m3u8'):
        out = []
        for line in raw.splitlines():
            line = line.strip()
            if line.startswith('#EXTINF:') and ',' in line:
                name = line.split(',', 1)[1].strip()
                if name:
                    out.append(ReferenceEntry(len(out) + 1, name))
        if not out:
            raise ValueError('Referans M3U içinde kanal bulunamadı.')
        return tuple(out)
    return parse_reference_text(raw)


def _channel_name(channel) -> str:
    return channel['name'] if isinstance(channel, dict) else getattr(channel, 'name', '')


def _channel_attrs(channel) -> dict:
    return (channel.get('attrs') if isinstance(channel, dict) else getattr(channel, 'attrs', None)) or {}


def apply_reference_order(channels, reference: tuple[ReferenceEntry, ...]) -> OrderingResult:
    """Return a newly ordered tuple without mutating input channels.

    Priority: unique ONID:TSID:SID match first, then unique normalized name.
    Ambiguous entries remain in their original relative order after matched items.
    """
    items = list(channels)
    by_key: dict[str, list[int]] = {}
    by_name: dict[str, list[int]] = {}
    for idx, ch in enumerate(items):
        key = _service_key(_channel_attrs(ch))
        if key:
            by_key.setdefault(key, []).append(idx)
        norm = _norm_name(_channel_name(ch))
        if norm:
            by_name.setdefault(norm, []).append(idx)

    ref_name_counts = Counter(_norm_name(e.name) for e in reference)
    sorted_ref = sorted(reference, key=lambda e: (e.position, _norm_name(e.name)))
    used: set[int] = set()
    ordered = []
    ambiguous = 0

    for entry in sorted_ref:
        norm = _norm_name(entry.name)
        chosen = None
        if entry.service_key:
            candidates = [i for i in by_key.get(entry.service_key, ()) if i not in used]
            if len(candidates) == 1:
                chosen = candidates[0]
            elif len(candidates) > 1:
                ambiguous += 1
                continue
        if chosen is None and norm:
            if ref_name_counts[norm] > 1:
                ambiguous += 1
                continue
            candidates = [i for i in by_name.get(norm, ()) if i not in used]
            if len(candidates) == 1:
                chosen = candidates[0]
            elif len(candidates) > 1:
                ambiguous += 1
                continue
        if chosen is not None:
            used.add(chosen)
            ordered.append(items[chosen])

    matched = len(ordered)
    unmatched = [ch for idx, ch in enumerate(items) if idx not in used]
    ordered.extend(unmatched)
    return OrderingResult(
        ordered=tuple(ordered),
        matched_count=matched,
        unmatched_count=len(unmatched),
        ambiguous_count=ambiguous,
        reference_count=len(reference),
    )
