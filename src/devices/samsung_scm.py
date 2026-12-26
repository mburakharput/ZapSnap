"""Read-only Samsung SCM 1201 records, validated against seven real exports.

Layout reference: public ChanSort SCM format description/configuration at
8f9bb2069b3a08f9f3ee09c3d09421fe22b8e987. No upstream code is incorporated.
"""
import math
import struct

FAMILY = 'Samsung SCM 1201'
MAPS = {'map-AirA': (64, 'analog-antenna'), 'map-CableA': (64, 'analog-cable'),
        'map-AirD': (320, 'DVB-T'), 'map-CableD': (320, 'DVB-C'),
        'map-SateD': (168, 'DVB-S')}


def matches(members):
    return 'CloneInfo' in members and any(name in members for name in MAPS)


def u16(row, offset):
    return struct.unpack_from('<H', row, offset)[0]


def u32(row, offset):
    return struct.unpack_from('<I', row, offset)[0]


def name16(data, endian):
    return data.decode('utf-16-'+endian, errors='strict').split('\0', 1)[0].strip()


def chunks(data, size, header=0):
    if len(data) < header or (len(data)-header) % size:
        raise ValueError('SCM kayıt uzunluğu geçersiz.')
    if (len(data)-header)//size > 50_000:
        raise ValueError('SCM kayıt sınırı aşıldı.')
    return (data[i:i+size] for i in range(header, len(data), size))


def satellite_index(members):
    sats = {}
    for r in chunks(members.get('SatDataBase.dat', b''), 145, 4):
        if r[0] == 69:
            continue
        if r[0] != 85:
            raise ValueError('SCM uydu tablosu imzası geçersiz.')
        key = u32(r, 1)
        longitude = u32(r, 141)
        direction = u32(r, 137)
        if key in sats or longitude > 1800 or direction not in (0, 1, 2):
            raise ValueError('SCM uydu tanımı geçersiz.')
        sats[key] = (name16(r[9:137], 'le'), (f'{longitude/10:.1f}'+('E' if direction else 'W')) if direction != 2 else '')
    result = {}
    for table in ('TransponderDataBase.dat', 'UserTransponderDataBase.dat'):
        if table not in members:
            continue
        local = {}
        for r in chunks(members[table], 45, 4):
            if r[0] in (0, 69) or not u32(r, 1):
                continue
            key, sat = u32(r, 1), u32(r, 5)
            if r[0] != 85 or key in local or r[17] not in (0, 1):
                raise ValueError('SCM transponder tablosu geçersiz.')
            if sat not in sats:
                raise ValueError('SCM transponder uydu referansı eksik.')
            freq, rate = u32(r, 9), u32(r, 13)
            local[key] = (sat, freq, rate, r[17])
        result.update(local)
    return sats, result


def read_scm(members):
    from src.devices.device_import import channel
    # Don't silently accept a mixed/unknown SCM or a different archive path.
    info = members.get('CloneInfo', b'')
    if not 12 <= len(info) <= 256 or info[3:4] != b'\0':
        raise ValueError('SCM CloneInfo doğrulanamadı.')
    if any(k.startswith('map-') and k not in MAPS and k != 'map-ChKey' and v
           for k,v in members.items()):
        raise ValueError('SCM paketinde doğrulanmamış kanal tablosu var.')
    # The 1201 exports use 45-byte transponders, 145-byte satellites and fixed
    # 64/320/168-byte channel slots. CloneInfo's model name alone is not decisive.
    if len(members.get('TransponderDataBase.dat', b'')) <= 4:
        raise ValueError('SCM 1201 transponder yapısı bulunamadı.')
    sats, tps = satellite_index(members)
    ptc_tables={}
    for source, member in (('DVB-C','PTCCABLE'), ('DVB-T','PTCAIR')):
        data=members.get(member)
        frequencies={}
        if data is not None:
            for entry in chunks(data,12):
                key=u16(entry,8)
                f=struct.unpack_from('<f',entry,4)[0]
                if math.isfinite(f) and 30<=f<=1000:
                    if key in frequencies and frequencies[key]!=f:
                        frequencies[key]=None
                    else:
                        frequencies[key]=f
        ptc_tables[source]=frequencies
    rows = []
    for table, (size, delivery) in MAPS.items():
        if table not in members:
            continue
        for i, r in enumerate(chunks(members[table], size)):
            analog, sat = size == 64, size == 168
            pos = u16(r, 9 if analog else 0)
            if analog:
                if not r[1]&1 or r[2]&1 or pos == 0:
                    continue
            elif sat:
                if not r[7]&1:
                    continue
            elif pos == 0 or r[8]&1:
                continue
            if not 0 < pos < 32768 or sum(r[:-1])%256 != r[-1]:
                raise ValueError('SCM etkin kanal numarası veya kontrol toplamı geçersiz.')
            attrs=dict(device_program_number=pos, source_list=table, delivery_system=delivery)
            if analog:
                name=name16(r[20:30],'be')
                freq=struct.unpack_from('<f',r,32)[0]
                if math.isfinite(freq) and 30 <= freq <= 1000:
                    attrs['frequency_mhz']=freq
            else:
                name=name16(r[36:136] if sat else r[64:164], 'be')
                attrs.update(service_id=u16(r,16 if sat else 6),
                             service_type=r[14 if sat else 15],
                             original_network_id=u16(r,28 if sat else 32),
                             transport_stream_id=u16(r,24 if sat else 48),
                             video_pid=u16(r,2), pcr_pid=u16(r,4),
                             encryption='scrambled' if r[136 if sat else 24]&1 else 'FTA')
                offset=140 if sat else 292
                fav=struct.unpack_from('<5i',r,offset)
                if all(val == -1 or 1 <= val <= 32767 for val in fav):
                    attrs.update(favorites=[dict(list=f'FAV{j+1}',position=val) for j,val in enumerate(fav) if val>0],
                                 favorite_state='known')
                if sat:
                    key=u16(r,18)
                    if key not in tps or u16(r,20)!=tps[key][0]:
                        raise ValueError('SCM etkin kanal transponder referansı geçersiz.')
                    sat_id, freq, rate, pol=tps[key]
                    if not 1_000_000 <= freq <= 30_000_000 or not 0 < rate <= 100_000_000:
                        raise ValueError('SCM uydu frekansı/sembol hızı geçersiz.')
                    attrs.update(satellite=sats[sat_id][0],orbital_position=sats[sat_id][1],
                                 frequency_mhz=freq/1000,symbol_rate=rate/1000,
                                 polarization='HV'[pol])
                else:
                    attrs.update(symbol_rate=u16(r,28),channel_or_transponder=r[42])
                    # Only explicitly exported PTC data; never estimate frequencies.
                    f=ptc_tables[delivery].get(r[42])
                    if f is not None:
                        attrs['frequency_mhz']=f
            if not name:
                attrs['name_missing']=True
                name=f'(Adsız servis #{pos})'
            if len(rows)>=50_000:
                raise ValueError('SCM kanal sayısı sınırı aşıldı.')
            rows.append(channel(name,'samsung-scm-1201',f'{table}:{i}',
                                {'record_checksum':r[-1], 'program_number':pos}, **attrs))
    return rows
