"""Bounded, read-only Dreamstar/Enigma lamedb v4 import. No device writer."""
import hashlib
import io
import re
import tarfile
from pathlib import Path, PurePosixPath

MAX_ARCHIVE = 32 * 1024 * 1024
MAX_MEMBER = 8 * 1024 * 1024
MAX_TOTAL = 32 * 1024 * 1024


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
    lines = data.decode('utf-8', errors='strict').splitlines()
    if lines[:2] != ['eDVB services /4/', 'transponders']:
        raise ValueError('Yalnızca lamedb v4 destekleniyor.')
    transponders, rows, seen = {}, [], set()
    i = 2
    while i < len(lines) and lines[i] != 'end':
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
    return rows, transponders


def inspect_backup(path):
    files, inventory, digest = read_backup(path)
    if 'enigma_db/lamedb' not in files:
        raise ValueError('Arşivde enigma_db/lamedb bulunamadı.')
    try:
        rows, transponders = parse_lamedb(files['enigma_db/lamedb'])
    except (IndexError, UnicodeError) as exc:
        raise ValueError('Bozuk veya desteklenmeyen lamedb.') from exc
    bouquets = []
    # Empty groups in this sample: do not invent favorites from labels or .simple files.
    for name, data in files.items():
        if re.fullmatch(r'enigma_db/userbouquet\.[^.]+\.(tv|radio)', name):
            text = data.decode('utf-8')
            label = next((line[6:] for line in text.splitlines() if line.startswith('#NAME ')), '')
            refs = [line for line in text.splitlines() if line.startswith('#SERVICE ')]
            bouquets.append({'file': name, 'name': label, 'service_entries': len(refs)})
            if refs:
                raise ValueError('Dolu favori grupları bu ilk sürümde desteklenmiyor; üyelik eşlemesi gerekli.')
    return rows, {'sha256': digest, 'inventory': inventory, 'bouquets': bouquets,
                  'transponder_count': len(transponders), 'channel_count': len(rows),
                  'scope': 'lamedb only; live_prog not decoded; favorite state unknown'}


def load_dreamstar(path):
    return inspect_backup(path)[0]
