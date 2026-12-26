"""Read-only Panasonic SVL DVB-S/C reader for the verified encrypted SQLite family.

Format facts checked against the two pinned Panasonic test exports and the
public format reference listed in docs/PANASONIC-SVL.md. No write-back,
temporary plaintext file, index repair, or vendor code is used.
"""
from __future__ import annotations

import sqlite3

MAGIC = bytes.fromhex('50cb7da0')
SQLITE_MAGIC = b'SQLite format 3\x00'
MAX_SVL_BYTES = 8 * 1024 * 1024
FAMILY = 'Panasonic SVL DVB-S/C'
_SVL_FIELDS = frozenset(('ntype', 'major_channel', 'physical_ch', 'sname', 'stype',
                         'onid', 'tsid', 'svcid', 'free_CA_mode', 'child_lock',
                         'skip', 'profile1index', 'profile2index', 'profile3index',
                         'profile4index', 'ya_svcid'))
_TSL_FIELDS = frozenset(('ntype', 'physical_ch', 'tsid', 'onid', 'freq'))


def _crc_table():
    result = []
    for n in range(256):
        value = n << 24
        for _ in range(8):
            value = ((value << 1) ^ (0x04C11DB7 if value & 0x80000000 else 0)) & 0xffffffff
        result.append(value)
    return tuple(result)


_CRC = _crc_table()


class SvlChecksumError(ValueError):
    """The enclosing SVL checksum does not match the file bytes."""


def crc32_mpeg2(data):
    """Non-reflected CRC-32/MPEG-2 (initial FFFFFFFF, xor-out zero)."""
    value = 0xffffffff
    for byte in data:
        value = ((value << 8) & 0xffffffff) ^ _CRC[(value >> 24) ^ byte]
    return value


def unwrap_svl(blob):
    """Validate the envelope before decoding a private in-memory SQLite image."""
    if not blob.startswith(MAGIC) or not 512 + 4 <= len(blob) <= MAX_SVL_BYTES:
        raise ValueError('Panasonic SVL: zarf başlığı veya boyutu geçersiz.')
    if crc32_mpeg2(blob) != 0:
        raise SvlChecksumError('Panasonic SVL: CRC-32 doğrulaması başarısız.')
    body = memoryview(blob)[:-4]
    output = bytearray(len(body))
    for start in range(0, len(body), 256):
        # Each block starts with the same additive state. The next state
        # depends on the original ciphertext byte, not the decoded byte.
        state = 0x0388
        for offset, byte in enumerate(body[start:start + 256]):
            output[start + offset] = byte ^ (state >> 8)
            state = (state + byte + 0x96A3) & 0xffff
    image = bytes(output)
    validate_image(image)
    return image


def validate_image(image):
    if not image.startswith(SQLITE_MAGIC) or not 512 <= len(image) <= MAX_SVL_BYTES:
        raise ValueError('Panasonic SVL: SQLite görüntüsü geçersiz.')
    size = int.from_bytes(image[16:18], 'big')
    if size == 1:
        size = 65536
    pages = int.from_bytes(image[28:32], 'big')
    if (size < 512 or size > 65536 or size & (size - 1)
            or not pages or pages * size != len(image)):
        raise ValueError('Panasonic SVL: SQLite sayfa boyutu/sayısı uyuşmuyor.')


def _int(row, key):
    value = row.get(key)
    if type(value) is not int:
        raise ValueError('Panasonic SVL: zorunlu sayısal alan geçersiz.')
    return value


def _key(row):
    return tuple(_int(row, key) for key in ('ntype', 'physical_ch', 'onid', 'tsid'))


def _columns(conn, name):
    # names are fixed internal constants, never supplied by the device.
    return {row[1].decode('ascii', errors='replace') if isinstance(row[1], bytes)
            else row[1] for row in conn.execute('PRAGMA table_info("' + name + '")')}


def _scan(conn, name, max_rows, *, service=False):
    query = ('SELECT rowid AS zapsnap_rowid, *' if service else 'SELECT *') + ' FROM "' + name + '" NOT INDEXED'
    rows = conn.execute(query).fetchmany(max_rows + 1)
    if len(rows) > max_rows:
        raise ValueError('Panasonic SVL: kayıt sınırı aşıldı.')
    return [dict(row) for row in rows]


def _placeholder(row):
    """Only empty analogue antenna placeholders known from both real exports."""
    name = row.get('sname')
    blank = isinstance(name, (bytes, str)) and not name.rstrip(b'\0' if isinstance(name, bytes) else '\0')
    return (row.get('ntype') == 10 and row.get('stype') == 0
            and blank
            and row.get('svcid') == 0 and row.get('tsid') == 0)


def read_svl(blob, *, encrypted=False):
    from src.devices.device_import import MAX_ROWS, memory_db, channel, dvb_name
    image = unwrap_svl(blob) if encrypted else blob
    validate_image(image)
    try:
        with memory_db(image) as conn:
            definitions = {row[0]: row[1] for row in conn.execute(
                "SELECT name, sql FROM sqlite_master WHERE type = 'table' AND name IN ('SVL','TSL')")}
            if (set(definitions) != {b'SVL', b'TSL'}
                    or any(not isinstance(sql, bytes) or sql.lstrip().upper().startswith(b'CREATE VIRTUAL')
                           for sql in definitions.values())
                    or 'zapsnap_rowid' in _columns(conn, 'SVL')
                    or not (_SVL_FIELDS <= _columns(conn, 'SVL') and _TSL_FIELDS <= _columns(conn, 'TSL'))):
                raise ValueError('Panasonic SVL: doğrulanmış SVL/TSL sütunları bulunamadı.')
            tuning = {}
            for row in _scan(conn, 'TSL', MAX_ROWS):
                if _int(row, 'ntype') not in (1, 3):
                    continue
                key = _key(row)
                if key in tuning:
                    raise ValueError('Panasonic SVL: yinelenen transponder kimliği.')
                tuning[key] = row
            result = []
            seen = set()
            for row in _scan(conn, 'SVL', MAX_ROWS, service=True):
                if _placeholder(row):
                    continue
                kind = _int(row, 'ntype')
                if kind not in (1, 3) or _int(row, 'ya_svcid') >= 0:
                    raise ValueError('Panasonic SVL: yalnızca doğrulanmış DVB-S/C alt kümesi destekleniyor.')
                transponder = tuning.get(_key(row))
                if transponder is None:
                    raise ValueError('Panasonic SVL: transponder referansı eksik.')
                record_id = _int(row, 'zapsnap_rowid')
                if record_id in seen:
                    raise ValueError('Panasonic SVL: yinelenen servis kaydı.')
                seen.add(record_id)
                program = _int(row, 'major_channel')
                service_type = _int(row, 'stype')
                service_id = _int(row, 'svcid')
                if program <= 0 or not 0 <= service_id <= 65535 or not 0 <= service_type <= 255:
                    raise ValueError('Panasonic SVL: servis kimliği/numarası geçersiz.')
                frequency = _int(transponder, 'freq') / (10 if kind == 1 else 1000)
                if not (1000 <= frequency <= 15000 if kind == 1 else 30 <= frequency <= 1000):
                    raise ValueError('Panasonic SVL: doğrulanmış frekans birimiyle uyuşmayan kayıt.')
                flag = _int(row, 'free_CA_mode')
                if flag not in (0, 1):
                    raise ValueError('Panasonic SVL: şifreleme alanı geçersiz.')
                name = row['sname']
                if not isinstance(name, (bytes, str)):
                    raise ValueError('Panasonic SVL: kanal adı alanı geçersiz.')
                favorites = []
                for index in range(1, 5):
                    position = _int(row, f'profile{index}index')
                    if position > 0:
                        favorites.append({'list': chr(64 + index), 'position': position})
                result.append(channel(
                    dvb_name(name), 'panasonic-svl', record_id,
                    {'service': row, 'transponder': transponder},
                    source_list='DVB-S' if kind == 1 else 'DVB-C',
                    device_program_number=program, service_id=service_id,
                    service_type=service_type, physical_channel=_int(row, 'physical_ch'),
                    original_network_id=_int(row, 'onid'), transport_stream_id=_int(row, 'tsid'),
                    frequency_mhz=frequency, encryption='scrambled' if flag else 'FTA',
                    favorites=favorites, favorite_state='known',
                    skip=bool(_int(row, 'skip')), locked=bool(_int(row, 'child_lock')),
                    svl_envelope='crc32-mpeg2' if encrypted else 'sqlite'))
            result.sort(key=lambda row: (row['attrs']['source_list'],
                                         row['attrs']['device_program_number'],
                                         row['attrs']['source_record_id']))
            return result
    except sqlite3.DatabaseError as exc:
        raise ValueError('Panasonic SVL: SQLite şeması/verisi okunamadı.') from exc
