"""Independent Enigma2 RF catalog; no channel names are inferred from RF data."""
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener
import csv
import hashlib
import io
import json
import os
import re
import tempfile
import xml.etree.ElementTree as ET

from src.satellites.catalog import cache_path, CatalogError

SOURCE = 'https://raw.githubusercontent.com/OpenPLi/tuxbox-xml/master/xml/satellites.xml'
OE_ALLIANCE_SOURCE = 'https://raw.githubusercontent.com/oe-alliance/oe-alliance-tuxbox-common/master/src/satellites.xml'
SOURCES = {'openpli': SOURCE, 'oe-alliance': OE_ALLIANCE_SOURCE}
MAX_BYTES = 16 * 1024 * 1024
MAX_ROWS = 100_000
CHECK_INTERVAL = 24 * 60 * 60
SOURCE_LABELS = {'local': 'Yerel XML', 'openpli': 'OpenPLi/tuxbox-xml',
                 'oe-alliance': 'OE-Alliance/tuxbox-common', 'unknown': 'Kaynağı kaydedilmemiş XML'}


@dataclass(frozen=True)
class Transponder:
    satellite: str
    position: int
    frequency_khz: int
    symbol_rate: int
    polarization: str
    system: str
    fec_code: str
    modulation_code: str
    attributes: tuple


@dataclass(frozen=True)
class TransponderCatalog:
    rows: tuple
    checksum: str
    declared_date: str = ''
    source: str = 'unknown'
    checked_at: str = ''


def declared_date(xml):
    # Upstream timestamp is a declaration in an XML comment, not a signed
    # creation time or timezone-qualified broadcast measurement.
    head = xml.split('<satellites', 1)[0][:8192]
    match = re.search(r'File created on (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?=\s|-->)', head)
    if match:
        try:
            return datetime.fromisoformat(match.group(1)).isoformat(timespec='seconds')
        except ValueError:
            pass
    return ''


def parse_transponders_ini(raw: bytes) -> TransponderCatalog:
    """Read a locally supplied KingOfSat/DVB transponder .ini file (no network)."""
    if len(raw) > MAX_BYTES:
        raise CatalogError('INI katalog çok büyük.')
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeError:
        try:
            text = raw.decode('cp1252')
        except UnicodeError as exc:
            raise CatalogError('INI kodlaması okunamadı.') from exc
    section = ''
    sat_code = ''
    sat_name = ''
    rows = []
    pol_map = {'H': 'H', 'V': 'V', 'L': 'L', 'R': 'R'}
    fec_map = {'12': '1', '23': '2', '34': '3', '56': '4', '78': '5', '89': '6',
               '35': '7', '45': '8', '910': '9', '67': '10', 'AUTO': '0'}
    mod_map = {'AUTO': '0', 'QPSK': '1', '8PSK': '2', 'QAM16': '3', '16APSK': '4', '32APSK': '5'}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith((';', '#')):
            continue
        if stripped.startswith('[') and stripped.endswith(']'):
            section = stripped[1:-1].strip().upper()
            continue
        if '=' not in stripped:
            continue
        key, value = stripped.split('=', 1)
        key, value = key.strip(), value.strip()
        if section == 'SATTYPE':
            if key == '1':
                sat_code = value
            elif key == '2':
                sat_name = value
        elif section == 'DVB' and key != '0':
            parts = [p.strip() for p in value.split(',')]
            if len(parts) < 3:
                raise CatalogError('Geçersiz INI transponder satırı.')
            try:
                freq_mhz = float(parts[0])
                rate_ksym = float(parts[2])
            except ValueError as exc:
                raise CatalogError('Geçersiz INI frekans veya sembol hızı.') from exc
            freq_khz = int(round(freq_mhz * 1000))
            rate = int(round(rate_ksym * 1000))
            pol = pol_map.get(parts[1].upper())
            if pol is None or not 100_000 <= freq_khz <= 100_000_000 or not 1 <= rate <= 200_000_000:
                raise CatalogError('Geçersiz INI transponder parametresi.')
            fec_raw = parts[3].upper() if len(parts) > 3 else ''
            sys_raw = parts[4].upper() if len(parts) > 4 else 'DVB-S'
            mod_raw = parts[5].upper() if len(parts) > 5 else ''
            system = 'DVB-S2X' if 'S2X' in sys_raw else 'DVB-S2' if 'S2' in sys_raw or 'S2' in fec_raw else 'DVB-S'
            fec_code = fec_map.get(fec_raw, '')
            mod_code = mod_map.get(mod_raw, '')
            pos = 0
            if re.fullmatch(r'[0-9]{4}', sat_code):
                raw_pos = int(sat_code)
                pos = raw_pos if raw_pos <= 1800 else raw_pos - 3600
            name = sat_name or (f'{abs(pos)/10:.1f}' + ('W' if pos < 0 else 'E'))
            attrs = (('frequency', str(freq_khz)), ('symbol_rate', str(rate)),
                     ('polarization', str(('H', 'V', 'L', 'R').index(pol))),
                     ('source_format', 'ini'))
            rows.append(Transponder(name, pos, freq_khz, rate, pol, system, fec_code, mod_code, attrs))
            if len(rows) > MAX_ROWS:
                raise CatalogError('Transponder kayıt sınırı aşıldı.')
    if not rows:
        raise CatalogError('INI dosyasında transponder kaydı bulunamadı.')
    return TransponderCatalog(tuple(rows), hashlib.sha256(raw).hexdigest(), source='local')


def parse_transponders(raw: bytes) -> TransponderCatalog:
    if len(raw) > MAX_BYTES:
        raise CatalogError('XML katalog çok büyük.')
    try:
        xml = raw.decode('utf-8-sig')
        if '<!DOCTYPE' in xml or '<!ENTITY' in xml:
            raise CatalogError('DTD ve XML entity tanımları kabul edilmez.')
        root = ET.fromstring(xml)
        if root.tag != 'satellites':
            raise CatalogError('Enigma2 satellites.xml bekleniyor.')
        rows = []
        for sat in root:
            name = sat.attrib['name'].strip()
            position = int(sat.attrib['position'])
            # Source may use adjacent band slots, e.g. 1801.
            if sat.tag != 'sat' or not name or len(name) > 250 or not -1801 <= position <= 1801:
                raise CatalogError('Geçersiz uydu kaydı.')
            for tp in sat:
                if tp.tag != 'transponder' or len(tp):
                    raise CatalogError('Geçersiz transponder elemanı.')
                freq = int(tp.attrib['frequency'])
                rate = int(tp.attrib['symbol_rate'])
                pol = int(tp.attrib['polarization'])
                system = int(tp.attrib.get('system', '0'))
                if not 100_000 <= freq <= 100_000_000 or not 1 <= rate <= 200_000_000 or pol not in range(4) or system not in range(3):
                    raise CatalogError('Geçersiz transponder parametresi.')
                if len(tp.attrib) > 64 or any(len(k)>80 or len(v)>300 for k,v in tp.attrib.items()):
                    raise CatalogError('Transponder öznitelik sınırı aşıldı.')
                rows.append(Transponder(name, position, freq, rate, ('H','V','L','R')[pol],
                                        ('DVB-S','DVB-S2','DVB-S2X')[system],
                                        tp.attrib.get('fec_inner', ''), tp.attrib.get('modulation', ''),
                                        tuple(sorted(tp.attrib.items()))))
                if len(rows) > MAX_ROWS:
                    raise CatalogError('Transponder kayıt sınırı aşıldı.')
        if not rows:
            raise CatalogError('XML kataloğunda transponder bulunamadı.')
        return TransponderCatalog(tuple(rows), hashlib.sha256(raw).hexdigest(), declared_date(xml))
    except (ET.ParseError, UnicodeError, KeyError, ValueError) as exc:
        if isinstance(exc, CatalogError):
            raise
        raise CatalogError('Transponder XML şeması okunamadı.') from exc


def transponder_path():
    return cache_path().with_name('transponders.xml')


def read_file(path):
    with Path(path).open('rb') as file:
        return file.read(MAX_BYTES + 1)


def metadata_path(dest):
    return Path(dest).with_name(Path(dest).name + '.meta.json')


def atomic_write(dest, data):
    dest.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as file:
            temp = Path(file.name)
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp, dest)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def load_transponders(dest=None):
    dest = Path(dest) if dest is not None else transponder_path()
    result = parse_transponders(read_file(dest))
    # Ignore missing, stale, corrupt or mismatched metadata. XML remains usable.
    try:
        with metadata_path(dest).open('rb') as stream:
            meta = json.loads(stream.read(4097))
        if not isinstance(meta, dict) or meta.get('sha256') != result.checksum:
            return result
        source, checked = meta.get('source'), meta.get('checked_at')
        moment = datetime.fromisoformat(checked)
        if source not in ('local', *SOURCES) or moment.tzinfo is None or moment > datetime.now(timezone.utc):
            return result
        return replace(result, source=source, checked_at=checked)
    except (OSError, ValueError, TypeError, OverflowError):
        return result


def guard_online_update(previous, candidate, *, source='openpli'):
    """Prevent silent online rollback/large partial responses; local import is explicit."""
    if previous is None or previous.source not in SOURCES:
        return
    if previous.source == source:
        if previous.declared_date and not candidate.declared_date:
            raise CatalogError('Çevrimiçi kaynak üretim tarihi kayboldu.')
        if previous.declared_date and candidate.declared_date < previous.declared_date:
            raise CatalogError('Çevrimiçi kaynak önceki katalogdan daha eski.')
    # A structurally valid but drastically reduced worldwide feed may be partial.
    if len(previous.rows) >= 100 and len(candidate.rows) * 10 < len(previous.rows) * 7:
        raise CatalogError('Çevrimiçi katalog kayıt sayısı olağan dışı azaldı; önceki katalog korundu.')
    old_slots = {(r.satellite, r.position) for r in previous.rows}
    new_slots = {(r.satellite, r.position) for r in candidate.rows}
    if len(old_slots) >= 20 and len(new_slots) * 10 < len(old_slots) * 7:
        raise CatalogError('Çevrimiçi katalog uydu/bant kapsamı olağan dışı azaldı.')


def install_transponders(raw, dest=None, *, source='local'):
    if source not in ('local', *SOURCES):
        raise ValueError('Bilinmeyen katalog kaynağı.')
    result = parse_transponders(raw)
    dest = Path(dest) if dest is not None else transponder_path()
    if source in SOURCES:
        try:
            previous = load_transponders(dest)
        except (OSError, CatalogError):
            previous = None
        guard_online_update(previous, result, source=source)
    checked = datetime.now(timezone.utc).isoformat(timespec='seconds')
    atomic_write(dest, raw)
    meta = dict(source=source, checked_at=checked, sha256=result.checksum)
    try:
        atomic_write(metadata_path(dest), json.dumps(meta, ensure_ascii=True).encode('utf-8'))
    except OSError:
        # The catalog was already committed; do not claim durable provenance.
        try:
            metadata_path(dest).unlink(missing_ok=True)
        except OSError:
            pass
        return result
    return replace(result, source=source, checked_at=checked)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def download_transponders(dest=None, *, source='openpli', opener=None):
    # Fixed HTTPS destinations only; no arbitrary URLs or redirects.
    if source not in SOURCES:
        raise ValueError('Bilinmeyen katalog kaynağı.')
    if opener is None:
        opener = build_opener(NoRedirect()).open
    with opener(Request(SOURCES[source], headers={'User-Agent': 'ZapSnap', 'Accept': 'application/xml,text/xml'}), timeout=20) as response:
        return install_transponders(response.read(MAX_BYTES + 1), dest, source=source)


def check_due(last_attempt, now):
    """Persist an attempt time so closing/reopening doesn't hammer the source."""
    try:
        last = int(last_attempt)
    except (TypeError, ValueError, OverflowError):
        return True
    return last > now or now - last >= CHECK_INTERVAL


def satellite_options(rows):
    return sorted({(r.satellite, r.position) for r in rows}, key=lambda item:(item[1],item[0].casefold()))


def matching_rows(rows, *, satellite=None, system='', polarization='', search=''):
    """AND filters; free text matches RF attributes, not invented service names."""
    from src.satellites.rf_audit import FEC, MODULATION, code_label, orbit_label, rf_orbit, stream_label
    words = search.casefold().strip().split()
    for row in rows:
        if satellite is not None and (row.satellite,row.position) != satellite:
            continue
        if system and row.system != system:
            continue
        if polarization and row.polarization != polarization:
            continue
        haystack = f'{row.satellite} {row.position} {row.frequency_khz/1000:g} {row.frequency_khz} {row.symbol_rate/1000:g} {row.symbol_rate} {row.system} {row.polarization} {row.fec_code} {row.modulation_code} {code_label(row.fec_code,FEC)} {code_label(row.modulation_code,MODULATION)} {orbit_label(rf_orbit(row))} {stream_label(row)}'.casefold()
        if all(word in haystack for word in words):
            yield row


def csv_value(value):
    text = str(value)
    return "'" + text if text.lstrip().startswith(('=', '+', '-', '@', '\t', '\r')) else text


def export_transponders_csv(rows):
    """Preserve raw RF values and extra XML fields in a spreadsheet-safe file."""
    output = io.StringIO(newline='')
    writer = csv.writer(output)
    writer.writerow(('satellite','position_code','frequency_khz','symbol_rate','polarization','system','fec_code','modulation_code','xml_attributes_json'))
    for r in rows:
        writer.writerow((csv_value(r.satellite),r.position,r.frequency_khz,r.symbol_rate,r.polarization,r.system,
                         csv_value(r.fec_code),csv_value(r.modulation_code),json.dumps(dict(r.attributes),ensure_ascii=False,sort_keys=True)))
    return output.getvalue()
