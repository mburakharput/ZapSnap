"""Bounded, read-only Dreamstar/Enigma lamedb v4 and DVB-S/S2 v5 import. No device writer."""
import hashlib
import csv
import io
import re
import tarfile
from pathlib import Path, PurePosixPath

MAX_ARCHIVE = 32 * 1024 * 1024
MAX_MEMBER = 8 * 1024 * 1024
MAX_TOTAL = 32 * 1024 * 1024
MAX_LAMEDB = 16 * 1024 * 1024
MAX_SERVICES = 50000
MAX_TRANSPONDERS = 30000
MAX_BOUQUETS = 256
MAX_BOUQUET_ENTRIES = 50000
MAX_LINE_LENGTH = 8192


class UnsupportedV5Variant(ValueError):
    """Recognized v5 format outside the verified DVB-S/S2 reader scope."""



def read_backup(path):
    with Path(path).open('rb') as source:
        blob = source.read(MAX_ARCHIVE + 1)
    if len(blob) > MAX_ARCHIVE:
        raise ValueError('Yedek boyut sınırını aşıyor.')
    files, inventory, total = {}, [], 0
    # Only uncompressed TAR, matching the inspected sample. Never extract to disk.
    with tarfile.open(fileobj=io.BytesIO(blob), mode='r:') as archive:
        for index, member in enumerate(archive):
            if index >= 512:
                raise ValueError('Arşivde çok fazla kayıt var.')
            name = member.name
            if '\\' in name or ':' in name or name.startswith('/') or '..' in PurePosixPath(name).parts:
                raise ValueError('Güvensiz arşiv yolu.')
            name = str(PurePosixPath(name))
            if not (member.isfile() or member.isdir()):
                raise ValueError('Bağlantı veya özel arşiv kaydı desteklenmiyor.')
            if member.isdir():
                inventory.append({'name': name, 'size': member.size, 'type': 'directory'})
                continue
            total += member.size
            if member.size > MAX_MEMBER or total > MAX_TOTAL or name in files:
                raise ValueError('Arşiv boyutu veya yinelenen dosya hatası.')
            data = archive.extractfile(member).read(MAX_MEMBER + 1)
            if len(data) != member.size:
                raise ValueError('Eksik arşiv üyesi.')
            files[name] = data
            inventory.append({'name': name, 'size': len(data), 'type': 'file',
                              'sha256': hashlib.sha256(data).hexdigest()})
    return files, inventory, hashlib.sha256(blob).hexdigest()


def parse_lamedb(data):
    if len(data) > MAX_LAMEDB:
        raise ValueError('lamedb boyut sınırını aşıyor.')
    lines = data.decode('utf-8', errors='strict').splitlines()
    if any(len(line) > MAX_LINE_LENGTH for line in lines):
        raise ValueError('lamedb satırı boyut sınırını aşıyor.')
    from src.devices.zapsnap_schema_probe import enigma_version
    version = enigma_version(data)
    if version is not None and version != '4':
        raise ValueError('Enigma2 lamedb v' + version + ' tanındı, ancak bu sürüm için doğrulanmış okuyucu bulunmuyor.')
    if lines[:2] != ['eDVB services /4/', 'transponders']:
        raise ValueError('Yalnızca lamedb v4 destekleniyor.')
    transponders, rows, seen = {}, [], set()
    i = 2
    while i < len(lines) and lines[i] != 'end':
        if len(transponders) >= MAX_TRANSPONDERS or i + 2 >= len(lines):
            raise ValueError('Transponder sınırı aşıldı veya kayıt eksik.')
        key = tuple(int(x, 16) for x in lines[i].split(':'))
        if len(key) != 3 or key in transponders:
            raise ValueError('Geçersiz veya yinelenen transponder.')
        raw = lines[i + 1].strip()
        if not raw.startswith('s ') or lines[i + 2] != '/':
            raise ValueError('Desteklenmeyen transponder kaydı.')
        values = [int(x) for x in raw[2:].split(':')]
        if len(values) < 7:
            raise ValueError('Eksik uydu alanları.')
        transponders[key] = values
        i += 3
    if lines[i:i + 2] != ['end', 'services']:
        raise ValueError('Kanal bölümü bulunamadı.')
    i += 2
    while i < len(lines) and lines[i] != 'end':
        if len(rows) >= MAX_SERVICES or i + 2 >= len(lines):
            raise ValueError('Servis sınırı aşıldı veya kayıt eksik.')
        raw, name, metadata = lines[i:i + 3]
        fields = raw.split(':')
        if len(fields) < 6:
            raise ValueError('Eksik servis alanları.')
        sid, namespace, tsid, onid = [int(x, 16) for x in fields[:4]]
        kind, number = [int(x) for x in fields[4:6]]
        identity = (namespace, tsid, onid, sid)
        if identity in seen:
            raise ValueError('Yinelenen servis kimliği.')
        seen.add(identity)
        tp = transponders.get((namespace, tsid, onid))
        if tp is None:
            raise ValueError('Servisin transponder kaydı yok.')
        position = tp[4] if tp[4] <= 1800 else tp[4] - 3600
        attrs = {'source_format': 'dreamstar-lamedb-v4', 'source_order': len(rows) + 1,
                 'service_id': sid, 'namespace': namespace, 'transport_stream_id': tsid,
                 'original_network_id': onid, 'service_type': kind,
                 'service_number': number, 'service_header_raw': raw,
                 'service_metadata_raw': metadata, 'transponder_raw': tp,
                 'frequency_mhz': tp[0] / 1000, 'symbol_rate': tp[1] / 1000,
                 'polarization': {0: 'H', 1: 'V', 2: 'L', 3: 'R'}.get(tp[2], ''),
                 'orbital_position_tenths': position,
                 'satellite': f'{abs(position) / 10:g}°' + ('E' if position >= 0 else 'W'),
                 'encryption': 'unknown', 'favorite_state': 'unknown', 'bouquets': []}
        if kind == 2:
            attrs['broadcast_format'] = 'RD'
        # Do not equate service type, codec or name with measured picture resolution.
        for item in metadata.split(','):
            if item.startswith('p:'):
                attrs['package'] = item[2:]
            elif re.fullmatch(r'c:00[0-9a-fA-F]{4}', item):
                attrs['video_pid'] = int(item[4:], 16)
            elif re.fullmatch(r'c:01[0-9a-fA-F]{4}', item):
                attrs['audio_pid'] = int(item[4:], 16)
        rows.append({'name': name, 'tvg_id': f'dvb:{namespace:08x}:{tsid:04x}:{onid:04x}:{sid:04x}',
                     'attrs': attrs})
        i += 3
    if i >= len(lines) or lines[i] != 'end':
        raise ValueError('Kanal bölümü tamamlanmamış.')
    if any(line.strip() for line in lines[i + 1:]):
        raise ValueError('lamedb sonunda beklenmeyen veri var.')
    return rows, transponders


def parse_lamedb_v5(data):
    """Read the documented v5 *satellite-only* subset; refuse other tuner types.

    Lines are bounded before parsing, and service records are CSV-like because
    the quoted name may contain commas. Unsupported constructs fail closed.
    """
    if len(data) > MAX_LAMEDB:
        raise ValueError('lamedb boyut sınırını aşıyor.')
    lines = data.decode('utf-8', errors='strict').splitlines()
    if any(len(line) > MAX_LINE_LENGTH for line in lines):
        raise ValueError('lamedb satırı boyut sınırını aşıyor.')
    if not lines or lines[0] != 'eDVB services /5/':
        raise ValueError('Geçerli lamedb v5 başlığı bulunamadı.')
    transponders, rows, seen = {}, [], set()
    for line in lines[1:]:
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('t:'):
            if len(transponders) >= MAX_TRANSPONDERS:
                raise ValueError('Transponder sınırı aşıldı.')
            identity, sep, front_end = line[2:].partition(',')
            parts = identity.split(':')
            if not sep or len(parts) != 3 or any(not re.fullmatch(r'[0-9a-fA-F]{1,8}', x) for x in parts):
                raise ValueError('Geçersiz v5 transponder kimliği.')
            key = tuple(int(x, 16) for x in parts)
            if key in transponders:
                raise ValueError('Yinelenen v5 transponder.')
            if not front_end.startswith('s:'):
                raise UnsupportedV5Variant('Yalnızca lamedb v5 uydu (DVB-S/S2) transponderı destekleniyor.')
            values = front_end[2:].split(':')
            if len(values) < 7 or len(values) > 15 or any(not x.isdecimal() for x in values):
                raise ValueError('Geçersiz v5 uydu parametreleri.')
            nums = [int(x) for x in values]
            if nums[0] <= 0 or nums[1] <= 0 or nums[2] > 3 or nums[4] > 3600:
                raise ValueError('V5 uydu parametresi sınır dışı.')
            transponders[key] = nums
        elif line.startswith('s:'):
            if len(rows) >= MAX_SERVICES:
                raise ValueError('Servis sınırı aşıldı.')
            try:
                fields = next(csv.reader([line], strict=True))
            except csv.Error as exc:
                raise ValueError('Geçersiz v5 kanal adı kaydı.') from exc
            if len(fields) < 2 or len(fields) > 64:
                raise ValueError('Eksik veya çok uzun v5 servis kaydı.')
            header = fields[0].split(':')
            if len(header) != 8 or header[0] != 's' or any(not re.fullmatch(r'[0-9a-fA-F]{1,8}', x) for x in header[1:5]):
                raise ValueError('Geçersiz v5 servis kimliği.')
            if any(not x.isdecimal() for x in header[5:]):
                raise ValueError('Geçersiz v5 servis alanları.')
            sid, namespace, tsid, onid = [int(x, 16) for x in header[1:5]]
            kind, number, source_id = [int(x) for x in header[5:]]
            if sid > 0xffff or tsid > 0xffff or onid > 0xffff or namespace > 0xffffffff:
                raise ValueError('V5 servis kimliği sınır dışı.')
            identity = (namespace, tsid, onid, sid)
            if identity in seen:
                raise ValueError('Yinelenen v5 servis kimliği.')
            seen.add(identity)
            tp = transponders.get((namespace, tsid, onid))
            if tp is None:
                raise ValueError('V5 servisinin transponderı bulunamadı veya sonra tanımlandı.')
            name = fields[1]
            if not name or len(name) > 1024:
                raise ValueError('Eksik veya aşırı uzun v5 kanal adı.')
            if any(not re.fullmatch(r'(?:p:|c:|C:|f:).{0,1024}', x) for x in fields[2:]):
                raise ValueError('Desteklenmeyen v5 servis uzantısı.')
            position = tp[4] if tp[4] <= 1800 else tp[4] - 3600
            attrs = {'source_format': 'dreamstar-lamedb-v5-satellite',
                     'source_order': len(rows) + 1, 'service_id': sid,
                     'namespace': namespace, 'transport_stream_id': tsid,
                     'original_network_id': onid, 'service_type': kind,
                     'service_number': number, 'source_id': source_id,
                     'frequency_mhz': tp[0] / 1000, 'symbol_rate': tp[1] / 1000,
                     'polarization': {0: 'H', 1: 'V', 2: 'L', 3: 'R'}[tp[2]],
                     'orbital_position_tenths': position,
                     'satellite': f'{abs(position)/10:g}°' + ('E' if position >= 0 else 'W'),
                     'encryption': 'unknown', 'favorite_state': 'unknown', 'bouquets': []}
            if kind == 2:
                attrs['broadcast_format'] = 'RD'
            for ext in fields[2:]:
                if ext.startswith('p:'):
                    attrs['package'] = ext[2:]
                elif re.fullmatch(r'c:00[0-9a-fA-F]{1,5}', ext):
                    attrs['video_pid'] = int(ext[4:], 16)
                elif re.fullmatch(r'c:01[0-9a-fA-F]{1,5}', ext):
                    attrs['audio_pid'] = int(ext[4:], 16)
            rows.append({'name': name,
                         'tvg_id': f'dvb:{namespace:08x}:{tsid:04x}:{onid:04x}:{sid:04x}',
                         'attrs': attrs})
        else:
            raise ValueError('Desteklenmeyen lamedb v5 kayıt türü.')
    if not rows or not transponders:
        raise ValueError('V5 uydu kanalı bulunamadı.')
    return rows, transponders


def parse_enigma_lamedb(data):
    from src.devices.zapsnap_schema_probe import enigma_version
    version = enigma_version(data)
    if version == '4':
        return parse_lamedb(data)
    if version == '5':
        return parse_lamedb_v5(data)
    raise ValueError('Doğrulanmamış Enigma2 lamedb sürümü.')


def _bouquet_identity(service_line):
    """Read standard Enigma2 DVB bouquet service references, without guessing."""
    parts = service_line.split(':')
    if len(parts) < 11 or parts[0] != '1' or parts[1] != '0':
        raise ValueError('Desteklenmeyen favori servis referansı.')
    try:
        service_type, sid, tsid, onid, namespace = (int(part, 16) for part in parts[2:7])
    except ValueError as exc:
        raise ValueError('Geçersiz favori servis referansı.') from exc
    if not (0 <= sid <= 0xffff and 0 <= tsid <= 0xffff and 0 <= onid <= 0xffff and 0 <= namespace <= 0xffffffff):
        raise ValueError('Favori servis kimliği alan sınırını aşıyor.')
    return namespace, tsid, onid, sid


def _bouquet_index(data, extension):
    """Validate explicitly indexed user bouquets; never silently omit missing ones."""
    if len(data) > MAX_MEMBER:
        raise ValueError('Bouquet dizini boyut sınırını aşıyor.')
    names = []
    for line in data.decode('utf-8', errors='strict').splitlines():
        if len(line) > MAX_LINE_LENGTH:
            raise ValueError('Bouquet dizini satırı fazla uzun.')
        if not line.startswith('#SERVICE '):
            continue
        ref = line[9:].strip()
        match = re.fullmatch(r'1:7:[0-9a-fA-F]+:0:0:0:0:0:0:0:FROM BOUQUET \"(userbouquet\.[A-Za-z0-9_-]+\.' + extension + r')\" ORDER BY bouquet', ref)
        if not match:
            raise ValueError('Desteklenmeyen bouquet dizini referansı.')
        name = 'enigma_db/' + match.group(1)
        if name in names:
            raise ValueError('Bouquet dizininde yinelenen referans.')
        names.append(name)
        if len(names) > MAX_BOUQUETS:
            raise ValueError('Bouquet sayısı sınırını aşıyor.')
    return names


def inspect_backup(path):
    files, inventory, digest = read_backup(path)
    db_names = [name for name in ('enigma_db/lamedb', 'enigma_db/lamedb5') if name in files]
    if len(db_names) != 1:
        raise ValueError('Arşivde tam olarak bir lamedb veya lamedb5 dosyası bulunmalı.')
    db_version = __import__('src.devices.zapsnap_schema_probe', fromlist=['x']).enigma_version(files[db_names[0]])
    try:
        rows, transponders = parse_enigma_lamedb(files[db_names[0]])
    except (IndexError, UnicodeError) as exc:
        raise ValueError('Bozuk veya desteklenmeyen lamedb.') from exc
    bouquets = []
    index = {(row['attrs']['namespace'], row['attrs']['transport_stream_id'],
              row['attrs']['original_network_id'], row['attrs']['service_id']): row
             for row in rows}
    matched = set()
    indexed_names = set()
    index_present = False
    for extension in ('tv', 'radio'):
        index_name = 'enigma_db/bouquets.' + extension
        if index_name in files:
            index_present = True
            indexed = _bouquet_index(files[index_name], extension)
            for name in indexed:
                if name not in files:
                    raise ValueError('Bouquet dizinindeki dosya yedekte bulunamadı.')
                indexed_names.add(name)
    # An index may be incomplete or entirely absent. Never infer *negative*
    # favorite state from a missing bouquet index or an unmatched service.
    candidates = [(name, data) for name, data in files.items()
                  if re.fullmatch(r'enigma_db/userbouquet\.[A-Za-z0-9_-]+\.(tv|radio)', name)]
    if len(candidates) > MAX_BOUQUETS:
        raise ValueError('Bouquet sayısı sınırını aşıyor.')
    for name, data in candidates:
        text = data.decode('utf-8', errors='strict')
        lines = text.splitlines()
        if any(len(line) > MAX_LINE_LENGTH for line in lines):
            raise ValueError('Bouquet satırı fazla uzun.')
        labels = [line[6:].strip() for line in lines if line.startswith('#NAME ')]
        if len(labels) > 1:
            raise ValueError('Bir bouquet için birden çok ad bulunuyor.')
        label = labels[0] if labels else ''
        refs = [line[9:].strip() for line in lines if line.startswith('#SERVICE ')]
        if len(refs) > MAX_BOUQUET_ENTRIES:
            raise ValueError('Bouquet servis sayısı sınırını aşıyor.')
        identities = set()
        for ref in refs:
            identity = _bouquet_identity(ref)
            row = index.get(identity)
            if row is None:
                raise ValueError('Favori grubundaki servis lamedb içinde bulunamadı.')
            if identity in identities:
                continue
            identities.add(identity)
            matched.add(identity)
            chosen_label = label or name.rsplit('/', 1)[-1]
            if chosen_label not in row['attrs']['bouquets']:
                row['attrs']['bouquets'].append(chosen_label)
        bouquets.append({'file': name, 'name': label, 'service_entries': len(refs),
                         'matched_channels': len(identities),
                         'listed_in_index': name in indexed_names if index_present else None})
    # Mark absence as known only when a bouquet was actually parsed.
    if bouquets:
        # A radio-only bouquet cannot establish whether TV channels are favorites.
        # Without a complete index of bouquets, unmatched services remain unknown.
        for identity in matched:
            index[identity]['attrs']['favorite_state'] = 'yes'
            index[identity]['favorite'] = True
    return rows, {'sha256': digest, 'inventory': inventory, 'bouquets': bouquets,
                  'transponder_count': len(transponders), 'channel_count': len(rows),
                  'bouquet_index_present': index_present,
                  'bouquet_indexed_count': len(indexed_names),
                  'schema_version': db_version, 'scope': 'lamedb DVB satellite and standard DVB bouquets; live_prog not decoded'}


def load_dreamstar(path):
    return inspect_backup(path)[0]


def export_lamedb_v4(rows) -> bytes:
    """Serialize parsed lamedb v4 DVB-S/S2 records back to UTF-8 bytes.

    Experimental offline helper: preserves raw header, metadata and transponder
    fields. Caller must never overwrite an original device backup in-place.
    """
    transponders = {}
    service_blocks = []
    seen = set()
    for row in rows:
        attrs = row.get('attrs') if isinstance(row, dict) else getattr(row, 'attrs', None)
        if not isinstance(attrs, dict) or attrs.get('source_format') != 'dreamstar-lamedb-v4':
            raise ValueError('Yalnızca dreamstar-lamedb-v4 kayıtları dışa aktarılabilir.')
        for req in ('namespace', 'transport_stream_id', 'original_network_id', 'service_id',
                    'service_header_raw', 'service_metadata_raw', 'transponder_raw'):
            if req not in attrs:
                raise ValueError(f'lamedb v4 dışa aktarma için zorunlu alan eksik: {req}')
        tp_key = (int(attrs['namespace']), int(attrs['transport_stream_id']), int(attrs['original_network_id']))
        identity = (*tp_key, int(attrs['service_id']))
        if identity in seen:
            raise ValueError('Yinelenen lamedb v4 servis kimliği.')
        seen.add(identity)
        tp_values = [int(v) for v in attrs['transponder_raw']]
        if len(tp_values) < 7:
            raise ValueError('lamedb v4 transponder alanı eksik.')
        if tp_key in transponders and transponders[tp_key] != tp_values:
            raise ValueError('Aynı transponder için çelişkili RF parametreleri.')
        transponders[tp_key] = tp_values
        name = str(row.get('name') if isinstance(row, dict) else getattr(row, 'name', '')).replace('\r', ' ').replace('\n', ' ')
        header = str(attrs['service_header_raw']).strip()
        metadata = str(attrs['service_metadata_raw']).replace('\r', ' ').replace('\n', ' ')
        service_blocks.append(f'{header}\n{name}\n{metadata}')
    if not service_blocks:
        raise ValueError('Dışa aktarılacak lamedb v4 kaydı bulunamadı.')
    lines = ['eDVB services /4/', 'transponders']
    for (ns, tsid, onid), values in transponders.items():
        lines.append(f'{ns:08x}:{tsid:04x}:{onid:04x}')
        lines.append('\ts ' + ':'.join(str(v) for v in values))
        lines.append('/')
    lines.extend(('end', 'services'))
    lines.extend(service_blocks)
    lines.extend(('end', ''))
    payload = '\n'.join(lines).encode('utf-8')
    if len(payload) > MAX_LAMEDB:
        raise ValueError('Üretilen lamedb boyut sınırını aşıyor.')
    return payload


def write_lamedb_v4(destination, rows) -> bytes:
    """Write lamedb v4 strictly to a *new* file path (refuses existing files)."""
    target = Path(destination)
    if target.is_symlink() or target.exists():
        raise ValueError('Mevcut dosyanın üzerine yazılmaz; yeni bir hedef dosya seçin.')
    payload = export_lamedb_v4(rows)
    with target.open('xb') as out:
        out.write(payload)
    return payload
