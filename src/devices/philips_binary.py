"""Read-only Philips ChannelMap 30 digital binary profiles (156/212 bytes).

Only the two observed layouts are accepted. Companion databases, favorites,
analog records and other firmware revisions are deliberately not inferred.
"""
import re
import struct

FAMILY = 'Philips ChannelMap 30 binary'
PROFILES = {'cabledb.bin': ('DVB-C', 156, 88),
            'satellitedb.bin': ('DVB-S', 212, 80)}


def matches(filename):
    return filename.casefold() in PROFILES


def read_binary(blob, filename):
    from src.devices.device_import import channel, MAX_ROWS

    source, stride, name_offset = PROFILES[filename.casefold()]
    if len(blob) < 12:
        raise ValueError('Philips ikili başlık eksik.')
    marker, stored_stride, count = struct.unpack_from('<III', blob)
    if (marker != 2000 or stored_stride != 0 or not 1 <= count <= MAX_ROWS
            or len(blob) != 12 + count * stride):
        raise ValueError('Philips ikili şema veya kayıt boyutu doğrulanmadı.')
    rows, ids, positions = [], set(), set()
    for index in range(count):
        record = blob[12+index*stride:12+(index+1)*stride]
        fields = struct.unpack_from('<14I', record)
        identifier, freq, pos, digital, onid, tsid, sid, rate = fields[:8]
        encrypted, locked, kind = fields[9], fields[10], fields[13]
        freq_range = (1000000, 30000000) if source == 'DVB-S' else (30000, 1000000)
        if (not 1 <= identifier <= 65534 or identifier in ids
                or not 1 <= pos <= 50000 or pos in positions or digital != 1
                or not freq_range[0] <= freq <= freq_range[1]
                or any(value > 65534 for value in (onid, tsid, sid))
                or kind not in (1, 2, 3) or encrypted not in (0, 1)
                or locked not in (0, 1) or rate > 100000000
                or (kind != 3 and rate < 100000)):
            raise ValueError('Philips ikili servis alanları geçersiz.')
        ids.add(identifier)
        positions.add(pos)
        attrs = dict(source_list=source, delivery_system=source,
                     device_program_number=pos, frequency_mhz=freq/1000,
                     service_type=kind, original_network_id=onid,
                     transport_stream_id=tsid, service_id=sid,
                     locked=bool(locked), encryption='scrambled' if encrypted else 'FTA')
        if rate:
            attrs['symbol_rate'] = rate/1000
        if source == 'DVB-S':
            polarity = struct.unpack_from('<I', record, 72)[0]
            if polarity not in (0, 1):
                raise ValueError('Philips uydu polarizasyonu geçersiz.')
            attrs['polarization'] = ('H', 'V')[polarity]
            satellite = record[146:210].decode('utf-16-le').split('\0', 1)[0].strip()
            if not satellite or not satellite.isprintable():
                raise ValueError('Philips uydu adı geçersiz.')
            attrs['satellite'] = satellite
            orbital = re.search(r'(\d{1,3}(?:\.\d)?)([EW])$', satellite, re.I)
            if orbital and float(orbital[1]) <= 180:
                attrs['orbital_position'] = f'{float(orbital[1]):.1f}'+orbital[2].upper()
        # Type 3 payloads in the reference export are not reliable text names.
        # Keep the original bytes but never display them as a known channel name.
        name = '' if kind == 3 else record[name_offset:name_offset+64].decode(
            'utf-16-le').split('\0', 1)[0].strip()
        if not name or not name.isprintable():
            name = f'(Adsız servis #{pos})'
            attrs['name_missing'] = True
        rows.append(channel(name, 'philips-map30-binary', f'{source}:{identifier}',
                            {'record': record}, **attrs))
    return rows
