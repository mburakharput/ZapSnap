"""Read-only satellite frequency catalog snapshots and safe, optional updates.

A satellite *TV* catalog is not SatNOGS's amateur radio transmitter database.
The source format is documented and deliberately does not assume a global source
or claim the bundled Türksat data is live. Device files are never modified.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

SCHEMA = 'zapsnap-satellite-catalog-v1'
MAX_BYTES = 32 * 1024 * 1024
MAX_RECORDS = 150_000
# Only an explicitly configured HTTPS feed is read. No executable content.
ALLOWED_SOURCES = ('raw.githubusercontent.com',)
FIELDS = ('name', 'satellite', 'orbital_position', 'frequency_mhz', 'polarization',
          'symbol_rate', 'fec', 'broadcast_format', 'encryption', 'sid', 'tsid',
          'onid', 'language', 'country', 'source', 'checked_at')


class CatalogError(ValueError):
    """A catalog source or snapshot cannot be accepted safely."""


@dataclass(frozen=True)
class Snapshot:
    records: tuple[dict, ...]
    generated_at: str
    source: str
    checksum: str


def cache_path() -> Path:
    """Use per-user application data, not the installed program folder."""
    local = os.environ.get('LOCALAPPDATA') if os.name == 'nt' else None
    base = Path(local) if local else Path.home() / '.local' / 'share'
    return base / 'ZapSnap' / 'catalog' / 'snapshot.json'


def _validate_time(value: str) -> str:
    if not isinstance(value, str) or not value or len(value) > 40:
        raise CatalogError('Geçersiz katalog tarihi')
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError as exc:
        raise CatalogError('Geçersiz ISO 8601 katalog tarihi') from exc
    if dt.tzinfo is None:
        raise CatalogError('Katalog tarihi saat dilimi içermeli')
    if dt > datetime.now(timezone.utc).astimezone(dt.tzinfo).replace(microsecond=0):
        raise CatalogError('Katalog tarihi gelecekte olamaz')
    return value


def parse_snapshot(raw: bytes) -> Snapshot:
    if len(raw) > MAX_BYTES:
        raise CatalogError('Katalog çok büyük')
    try:
        doc = json.loads(raw.decode('utf-8-sig'))
    except (UnicodeError, ValueError) as exc:
        raise CatalogError('Katalog JSON olarak okunamadı') from exc
    if not isinstance(doc, dict) or doc.get('schema') != SCHEMA:
        raise CatalogError('Desteklenmeyen katalog şeması')
    generated_at = _validate_time(doc.get('generated_at'))
    source = doc.get('source')
    if not isinstance(source, str) or not source.strip() or len(source) > 300:
        raise CatalogError('Katalog kaynak bilgisi eksik')
    rows = doc.get('records')
    if not isinstance(rows, list) or len(rows) > MAX_RECORDS:
        raise CatalogError('Geçersiz katalog kayıt listesi')
    normalized = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            raise CatalogError(f'{i+1}. kayıt geçersiz')
        if not isinstance(row.get('name'), str) or not row['name'].strip():
            raise CatalogError(f'{i+1}. kaydın adı eksik')
        if not isinstance(row.get('satellite'), str) or not row['satellite'].strip():
            raise CatalogError(f'{i+1}. kaydın uydusu eksik')
        if not isinstance(row.get('frequency_mhz'), (int, float, str)):
            raise CatalogError(f'{i+1}. kaydın frekansı eksik')
        try:
            frequency = float(row['frequency_mhz'])
        except (ValueError, TypeError, OverflowError) as exc:
            raise CatalogError(f'{i+1}. kaydın frekansı geçersiz') from exc
        if not 100 <= frequency <= 100_000 or not frequency < float('inf'):
            raise CatalogError(f'{i+1}. kaydın frekansı aralık dışında')
        clean = {}
        for field in FIELDS:
            value = row.get(field, '')
            if value is None:
                value = ''
            if not isinstance(value, (str, int, float, bool)):
                raise CatalogError(f'{i+1}. kayıtta karmaşık alan')
            value = str(value).strip()
            if len(value) > 300:
                raise CatalogError(f'{i+1}. kayıt alanı çok uzun')
            clean[field] = value
        normalized.append(clean)
    return Snapshot(tuple(normalized), generated_at, source, hashlib.sha256(raw).hexdigest())


def load_cached(path: Path | None = None) -> Snapshot | None:
    path = path or cache_path()
    if not path.is_file():
        return None
    return parse_snapshot(path.read_bytes())


def install_snapshot(raw: bytes, path: Path | None = None) -> Snapshot:
    """Validate the entire candidate first; atomic replace preserves old snapshot."""
    result = parse_snapshot(raw)
    dest = path or cache_path()
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(prefix='.catalog-', suffix='.tmp',
                                         dir=dest.parent, delete=False) as out:
            tmp = Path(out.name)
            out.write(raw)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, dest)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
    return result


def validate_feed_url(url: str) -> str:
    if not isinstance(url, str) or len(url) > 2048:
        raise CatalogError('Geçersiz katalog bağlantısı')
    try:
        p = urlsplit(url)
        port = p.port
    except ValueError as exc:
        raise CatalogError('Geçersiz veri adresi') from exc
    if p.scheme != 'https' or p.hostname not in ALLOWED_SOURCES or p.username or p.password or port not in (None, 443) or p.fragment:
        raise CatalogError('Yalnızca izin verilen HTTPS veri bağlantıları kullanılabilir')
    if not p.path.lower().endswith('.json') or not p.path.startswith('/mburakharput/') or p.query:
        raise CatalogError('Kaynak, proje hesabındaki JSON veri dosyası olmalı')
    return url


def fetch_snapshot(url: str, opener=None) -> bytes:
    """Download data only, with bounded response size and no automatic install."""
    validate_feed_url(url)
    request = Request(url, headers={'User-Agent': 'ZapSnap-Catalog/1',
                                    'Accept': 'application/json'})
    if opener is None:
        from urllib.request import HTTPRedirectHandler, build_opener
        class StrictRedirect(HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                raise CatalogError('Katalog yönlendirmesine izin verilmiyor')
        opener = build_opener(StrictRedirect()).open
    with opener(request, timeout=20) as response:
        data = response.read(MAX_BYTES + 1)
    parse_snapshot(data)
    return data


def catalog_statistics(records):
    """Summarize a validated multi-satellite catalog; no file I/O."""
    rows = tuple(records)
    satellites = Counter(str(r.get('satellite', '')).strip() for r in rows
                         if str(r.get('satellite', '')).strip())
    transponders = {
        (str(r.get('satellite', '')).strip().casefold(),
         _frequency_key(r.get('frequency_mhz', '')),
         str(r.get('polarization', '')).strip().upper(),
         str(r.get('symbol_rate', '')).strip())
        for r in rows if r.get('frequency_mhz')
    }
    return {'channels': len(rows), 'satellites': len(satellites),
            'transponders': len(transponders),
            'per_satellite': dict(sorted(satellites.items(), key=lambda x: x[0].casefold()))}


def _frequency_key(value):
    """Compare frequencies numerically (11747 and 11747.0 are equivalent)."""
    try:
        from decimal import Decimal, InvalidOperation
        return Decimal(str(value).strip().replace(',', '.')).normalize()
    except (InvalidOperation, ValueError):
        return None


def _compatible_identifiers(attrs, record):
    """Reject conflicting service, polarisation or transponder identities."""
    for key in ('sid', 'tsid', 'onid', 'polarization', 'symbol_rate', 'orbital_position'):
        a, b = str(attrs.get(key, '') or '').strip(), str(record.get(key, '') or '').strip()
        if a and b and a.casefold() != b.casefold():
            return False
    return True


def compare_catalog(channels, records):
    """Preview probable changes, never silently rewrite imported channel lists."""
    # A channel name alone is not a reliable identity. Require the same satellite,
    # then match service identifiers when present. Ambiguous candidates are skipped.
    index = {}
    for row in records:
        key = (str(row.get('name', '')).casefold().strip(),
               str(row.get('satellite', '')).casefold().strip())
        index.setdefault(key, []).append(row)
    changes = []
    for channel in channels:
        attrs = getattr(channel, 'attrs', {}) or {}
        satellite = str(attrs.get('satellite', '') or '').strip()
        if not satellite:
            continue
        key = (str(channel.name).casefold().strip(), satellite.casefold())
        candidates = [row for row in index.get(key, [])
                      if _compatible_identifiers(attrs, row)]
        if len(candidates) != 1:
            continue
        row = candidates[0]
        before = str(attrs.get('frequency_mhz', '') or '').strip()
        after = str(row['frequency_mhz']).strip()
        if before and _frequency_key(before) != _frequency_key(after):
            changes.append({'name': channel.name, 'old': before, 'new': after,
                            'satellite': row['satellite'], 'kind': 'frekans önerisi'})
    return changes


def export_csv(records) -> str:
    """Spreadsheet-safe UTF-8 CSV from an in-memory catalog, no device writes."""
    import csv
    import io
    output = io.StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow(FIELDS)
    for record in records:
        values = []
        for field in FIELDS:
            value = str(record.get(field, ''))
            # Prevent spreadsheet applications executing untrusted formula cells.
            if value and value.lstrip().startswith(('=', '+', '-', '@', '\t', '\r')):
                value = "'" + value
            values.append(value)
        writer.writerow(values)
    return output.getvalue()
