"""Philips Repair/ChannelList 1.1, verified digital backup subset, read only."""
import hashlib
from pathlib import Path
import struct
import zlib

FAMILY = 'Philips ChannelMap 1.1 binary backup'
ANCHOR = 'chanLst.bin'
CABLE = 'channellib/CableDigSrvTable'
PRESET = 'channellib/CablePresetTable'
ANALOG = 'channellib/CableAnalogTable'
ANTENNA = 'channellib/AntennaDigSrvTable'
ANTENNA_ANALOG = 'channellib/AntennaAnalogTable'
SERVICE = 's2channellib/service.dat'
TUNE = 's2channellib/tuneinfo.dat'
SAT = 's2channellib/satellite.dat'
FAVORITE = 's2channellib/favorite.dat'
REQUIRED = (CABLE, PRESET, ANALOG, ANTENNA, ANTENNA_ANALOG, SERVICE, TUNE, SAT, FAVORITE)


def u16(data, offset=0):
    return struct.unpack_from('<H', data, offset)[0]


def modbus(data):
    value = 0xffff
    for byte in data:
        value ^= byte
        for _ in range(8):
            value = (value >> 1) ^ (0xa001 if value & 1 else 0)
    return value


def record_crc(data):
    # This profile tests the shifted register's high bit, not the old high bit.
    value = 0xffffffff
    for byte in data:
        for bit in range(7, -1, -1):
            value = (value << 1) & 0xffffffff
            if ((byte >> bit) ^ (value >> 31)) & 1:
                value ^= 0x04c11db7
    return value ^ 0xffffffff


def manifest(blob):
    if len(blob) < 22 or len(blob) > 65536 or blob[:4] != b'\x01\0\x01\0':
        raise ValueError('Philips ChannelMap 1.1 manifesti doğrulanmadı.')
    offset = 22 + struct.unpack_from('<I', blob, 18)[0]
    if not 22 < offset <= len(blob):
        raise ValueError('Philips manifest başlığı geçersiz.')
    folder, checks = 'channellib', {}
    while offset < len(blob):
        if len(blob)-offset < 4:
            raise ValueError('Eksik Philips manifesti.')
        length = struct.unpack_from('<I', blob, offset)[0]
        offset += 4
        if not 1 <= length <= 128 or offset+length > len(blob):
            raise ValueError('Philips manifest dosya adı geçersiz.')
        name = blob[offset:offset+length].rstrip(b'\0').decode('ascii')
        offset += length
        if name in ('/channellib/', '/s2channellib/'):
            folder = name.strip('/')
            continue
        if not name or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.' for c in name) or name in ('.','..') or offset+2 > len(blob):
            raise ValueError('Güvensiz Philips manifest adı.')
        key = folder+'/'+name
        if key in checks:
            raise ValueError('Yinelenen Philips manifest kaydı.')
        checks[key] = u16(blob, offset)
        offset += 2
    return checks


def zip_anchor(members):
    anchors = [name for name in members if name == ANCHOR or name.endswith('/'+ANCHOR)]
    if len(anchors) > 1:
        raise ValueError('Birden fazla Philips yedek manifesti.')
    return anchors[0] if anchors else None


def read_zip(members, anchor):
    prefix = anchor[:-len(ANCHOR)]
    return read_backup({key: members[prefix+key] for key in (ANCHOR, *REQUIRED)
                        if prefix+key in members})


def read_directory(anchor, blob):
    from src.devices.device_import import LIMIT
    root = anchor.parent
    files = {ANCHOR: blob}
    total = len(blob)
    for key in REQUIRED:
        p = root.joinpath(*key.split('/'))
        if any(part.is_symlink() for part in (p, p.parent, root, *root.parents)) or not p.is_file():
            raise ValueError('Philips yedek dosyası eksik veya bağlantı içeriyor.')
        with p.open('rb') as stream:
            data = stream.read(LIMIT-total+1)
        total += len(data)
        if total > LIMIT:
            raise ValueError('Philips yedek boyut sınırı aşıldı.')
        files[key] = data
    return read_backup(files)


def cable_records(blob, stride):
    if len(blob) < 20:
        raise ValueError('Eksik Philips kablo tablosu.')
    major, tag, size, count = struct.unpack_from('<4I', blob)
    if (major, tag, size) != (1, 4, stride) or count > 50000 or len(blob) != 20+count*stride:
        raise ValueError('Philips kablo tablosu şeması geçersiz.')
    rows = [blob[20+i*stride:20+(i+1)*stride] for i in range(count)]
    if any(record_crc(b'\0'*4+r[4:]) != struct.unpack_from('<I',r)[0] for r in rows):
        raise ValueError('Philips kablo kaydı CRC geçersiz.')
    return rows


def sat_records(blob, stride, count):
    if len(blob) != 16+count*(stride+4) or struct.unpack_from('<II',blob,4) != (stride,count):
        raise ValueError('Philips uydu tablo boyutu geçersiz.')
    if zlib.crc32(blob[:-4]) != struct.unpack_from('<I',blob,len(blob)-4)[0]:
        raise ValueError('Philips uydu tablo CRC geçersiz.')
    offset = 12+count*4
    return [blob[offset+i*stride:offset+(i+1)*stride] for i in range(count)]


def favorite_positions(blob, active):
    count = 5000
    if len(blob) != 12+4*count or struct.unpack_from('<I',blob)[0] != 4+4*count or zlib.crc32(blob[:-4]) != struct.unpack_from('<I',blob,len(blob)-4)[0]:
        raise ValueError('Philips favori tablosu geçersiz.')
    first, length = struct.unpack_from('<HH',blob,4)
    if not length:
        if first != 65535:
            raise ValueError('Boş Philips favori başlangıcı geçersiz.')
        return {}
    if length > len(active):
        raise ValueError('Philips favori sayısı geçersiz.')
    positions = {}
    current = first
    for index in range(length):
        if current not in active or current in positions:
            raise ValueError('Philips favori referansı geçersiz.')
        positions[current] = index+1
        following = u16(blob,8+current*4+2)
        if following not in active or u16(blob,8+following*4) != current:
            raise ValueError('Philips favori bağlantısı geçersiz.')
        current = following
    if current != first:
        raise ValueError('Philips favori zinciri kapanmıyor.')
    return positions


def read_backup(files):
    from src.devices.device_import import channel, dvb_name
    checks = manifest(files[ANCHOR])
    if any(k not in files or k not in checks or not checks[k] or modbus(files[k][:0x6000]) != checks[k] for k in REQUIRED):
        raise ValueError('Philips yedek bütünlüğü veya gerekli dosyalar doğrulanmadı.')
    # The manifest checksum covers only the first 24 KiB; full satellite CRCs
    # and per-record cable CRCs provide the additional checks.
    cables = cable_records(files[CABLE],416)
    presets = cable_records(files[PRESET],24)
    analog = cable_records(files[ANALOG],192)
    antenna = cable_records(files[ANTENNA],416)
    antenna_analog = cable_records(files[ANTENNA_ANALOG],192)
    preset = {}
    for rec in presets:
        key = tuple(u16(rec,o) for o in (14,16,18))
        if cables:
            if key in preset:
                raise ValueError('Yinelenen Philips kablo preset kimliği.')
            preset[key] = u16(rec,8)
    rows = []
    seen, positions = set(), set()
    for rec in cables:
        onid,tsid,sid = key = tuple(u16(rec,o) for o in (50,54,52))
        position = u16(rec,122)
        if key not in preset or preset[key]!=position or key in seen or position in positions or not 1<=position<=50000:
            raise ValueError('Philips kablo preset eşlemesi geçersiz.')
        seen.add(key);positions.add(position)
        frequency, rate = u16(rec,48)/16, struct.unpack_from('<I',rec,24)[0]/1000
        if not 30<=frequency<=1000 or not 100<=rate<=100000 or rec[146] not in (0,1) or rec[147] not in (0,1):
            raise ValueError('Philips kablo servis alanları geçersiz.')
        name = rec[216:280].decode('utf-16-le').split('\0',1)[0].strip()
        attrs = dict(source_list='DVB-C',delivery_system='DVB-C',device_program_number=position,
                     frequency_mhz=frequency,symbol_rate=rate,original_network_id=onid,
                     transport_stream_id=tsid,service_id=sid,locked=bool(rec[146]),
                     favorite_state='known',favorites=['FAV1'] if rec[147] else [])
        if not name or not name.isprintable():
            name=f'(Adsız servis #{position})';attrs['name_missing']=True
        rows.append(channel(name,'philips-legacy-binary',f'C:{onid}:{tsid}:{sid}',{'record':rec},**attrs))
    if cables and set(preset)!=seen:
        raise ValueError('Philips kablo preset kaydı eşleşmedi.')
    satellites = sat_records(files[SAT],36,250)
    transponders = sat_records(files[TUNE],56,3000)
    services = sat_records(files[SERVICE],132,5000)
    active = {i:r for i,r in enumerate(services) if all(u16(r,o)!=65535 for o in (8,10,20))}
    fav = favorite_positions(files[FAVORITE],active)
    if {i for i,r in active.items() if r[17]&128} != set(fav):
        raise ValueError('Philips favori bayrakları listeyle uyuşmuyor.')
    positions = set()
    for index, rec in active.items():
        sid, tp_index, pos = u16(rec,8),u16(rec,10),u16(rec,20)
        if tp_index>=len(transponders) or not 1<=pos<=50000 or pos in positions:
            raise ValueError('Philips uydu servis referansı geçersiz.')
        positions.add(pos)
        tp = transponders[tp_index]
        rate, encoded_freq = struct.unpack_from('<HH',tp)
        freq, sat_index = encoded_freq&0x3fff, tp[6]>>4
        if not 1<=rate<65535 or not 1000<=freq<=16383 or sat_index>=len(satellites) or not satellites[sat_index][0]:
            raise ValueError('Philips uydu transponder referansı geçersiz.')
        sat = satellites[sat_index]
        sat_name = sat[16:32].split(b'\0',1)[0].decode('latin-1').strip()
        if not sat_name or not sat_name.isprintable():
            raise ValueError('Philips uydu adı geçersiz.')
        raw_pos = struct.unpack_from('<b',sat,8)[0]
        attrs = dict(source_list='DVB-S',delivery_system='DVB-S',device_program_number=pos,
                     frequency_mhz=freq,symbol_rate=rate,polarization='V' if encoded_freq&0x4000 else 'H',
                     satellite=sat_name,orbital_position_raw_degrees=raw_pos,service_id=sid,
                     original_network_id=u16(tp,18) or u16(rec,4),transport_stream_id=u16(tp,16) or u16(rec,6),
                     service_original_network_id=u16(rec,4),service_transport_stream_id=u16(rec,6),
                     pcr_pid=u16(rec)&0x1fff,video_pid=u16(rec,16)&0x1fff,
                     locked=bool(rec[3]&16),encryption='scrambled' if rec[3]&32 else 'FTA',
                     favorite_state='known',favorites=[dict(list='FAV1',position=fav[index])] if index in fav else [])
        name=dvb_name(rec[28:60]).strip()
        provider=dvb_name(rec[60:92]).strip()
        if provider.isprintable():attrs['provider']=provider
        if not name or not name.isprintable():
            name=f'(Adsız servis #{pos})';attrs['name_missing']=True
        rows.append(channel(name,'philips-legacy-binary',f'S:{index}',{'record':rec,'transponder':tp,'satellite':sat},**attrs))
    bundle = hashlib.sha256()
    for key in (ANCHOR,*REQUIRED):
        bundle.update(key.encode('ascii')+b'\0'+hashlib.sha256(files[key]).digest())
    skipped = len(analog)+len(antenna)+len(antenna_analog)
    for row in rows:
        row['attrs'].update(source_bundle_sha256=bundle.hexdigest(),unsupported_record_count=skipped)
    return rows
