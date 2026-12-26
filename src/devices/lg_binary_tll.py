"""Read-only pre-GlobalClone LG TLL: verified non-satellite layouts.

Layout reference: public ChanSort LG configuration (pinned 8f9bb206); this
independent parser deliberately refuses unverified firmware blocks and DVB-S.
"""
import struct

FAMILY = 'LG binary TLL (ACT)'
# (header magic, firmware size, signature offset, signature) -> confirmed layout
SCHEMAS = {
    (b'', 6936, 4, b'UEZC'): (164, 109, 160, 'LH3000'),
    (b'', 6944, 4, b'UEIF'): (164, 113, 115, 'LH5000'),
    (b'', 11008, 4, b'UEIF'): (164, 113, 115, 'DM'),
    (b'ZZZZ', 23096, 8, b'UED\0'): (176, 122, 126, 'LD'),
    (b'ZZZZ', 23096, 8, b'SUR\0'): (176, 122, 126, 'LE'),
    (b'ZZZZ', 23088, 8, b'UED\0'): (176, 122, 126, 'LK450'),
    (b'ZZZZ', 15960, 8, b'UED\0'): (176, 122, 126, 'LW4500'),
    (b'ZZZZ', 23144, 8, b'UED\0'): (176, 122, 126, 'LX9500'),
    (b'ZZZZ', 16232, 8, b'UED\0'): (212, 154, 158, 'LT380H'),
    (b'ZZZZ', 17240, 8, b'LOP\0'): (212, 150, 154, 'PN6500'),
    (b'ZZZZ', 15936, 8, b'EZC\0'): (180, 126, 130, 'PT353'),
}


def uint(data, offset, size=4):
    return int.from_bytes(data[offset:offset+size], 'little')


def blocks(blob):
    magic = blob[:4] if blob[:4] in (b'ZZZZ', b'\xa5'*4) else b''
    offset=len(magic)
    result=[]
    while offset<len(blob) and len(result)<5:
        if len(blob)-offset<4:
            raise ValueError('TLL blok başlığı eksik.')
        size=uint(blob,offset)
        offset+=4
        if size>len(blob)-offset:
            raise ValueError('TLL blok uzunluğu geçersiz.')
        result.append(blob[offset:offset+size])
        offset+=size
    if offset!=len(blob) or len(result) not in (3,4,5):
        raise ValueError('TLL bilinmeyen blok düzeni.')
    return magic,result


def schema(blob):
    magic, parts=blocks(blob)
    fw=parts[1]
    candidates=[v for (m,length,offset,sig),v in SCHEMAS.items()
                if m==magic and len(fw)==length and fw[offset:offset+len(sig)]==sig]
    if len(candidates)!=1:
        raise ValueError('TLL doğrulanmamış firmware/şema.')
    profile=candidates[0]
    variant=profile[3]
    if variant=='LT380H':
        if len(parts)!=5 or parts[-1]!=b'\0':
            raise ValueError('TLL LT otel TV blok düzeni geçersiz.')
        hotel=parts[2]
        if len(hotel)<4 or uint(hotel,0)>50000 or len(hotel)!=4+uint(hotel,0)*72:
            raise ValueError('TLL LT otel TV ek blok boyutu geçersiz.')
        # The 72-byte hospitality entries are opaque, not channel records.
        parts=[parts[0],parts[1],parts[3],parts[4]]
    elif variant in ('LK450','LW4500','LX9500','PN6500','PT353'):
        footer=b'\x01' if variant in ('LK450','PT353') else b'\0'
        if len(parts)!=4 or parts[-1]!=footer:
            raise ValueError('TLL doğrulanmamış model ek blok düzeni.')
    elif len(parts) not in (3,4) or (len(parts)==4 and parts[3]!=b'\0'):
        raise ValueError('TLL doğrulanmamış ek blok.')
    return parts,profile


def matches(blob):
    try:
        schema(blob)
        return True
    except ValueError:
        return False


def read_tll(blob):
    from src.devices.device_import import channel, dvb_name
    parts,(size,flag,typ,variant)=schema(blob)
    rows=[]
    for index in (0,2):
        block=parts[index]
        if len(block)<4:
            raise ValueError('TLL kanal sayısı eksik.')
        count=uint(block,0)
        if count>50_000 or len(block)!=4+count*size:
            raise ValueError('TLL kanal kayıt uzunluğu veya sayısı geçersiz.')
        for i in range(count):
            r=block[4+i*size:4+(i+1)*size]
            nr=uint(r,10 if size==164 else 12,2)
            pos=nr&0x3fff
            if not pos or r[flag]&0x42:
                continue
            no, length = {'LT380H':(32,72),'PN6500':(44,84)}.get(
                variant,(28,68) if size==164 else (30,70))
            n=r[length]
            if n>40:
                raise ValueError('TLL etkin kanal adı uzunluğu geçersiz.')
            raw=r[no:no+n]
            # DVB emphasis controls are not part of a station name. Preserve
            # UTF-8 multibyte continuations; strip only for non-UTF8 strings.
            if not raw.startswith((b'\x15',b'\x11')):
                try:
                    raw.decode('utf-8')
                except UnicodeError:
                    raw=raw.replace(b'\x86',b'').replace(b'\x87',b'')
            name=dvb_name(raw).strip('\0 \t')
            src=r[2 if size==164 else 8]
            if variant=='DM':
                delivery='analog' if index==0 else 'DVB-C/T'
            elif src in (2,3):
                delivery='analog-cable' if index==0 else 'DVB-C'
            elif src in (0,1):
                delivery='analog-antenna' if index==0 else 'DVB-T'
            else:
                raise ValueError('TLL bilinmeyen yayın kaynağı.')
            attrs=dict(device_program_number=pos, source_list=f'{variant}:{delivery}',
                       delivery_system=delivery,
                       favorites=[f'FAV{j+1}' for j in range(4) if r[flag]&(4<<j)],
                       favorite_state='known')
            if variant in ('LK450','LW4500','LX9500','LT380H','PN6500','PT353'):
                attrs.update(locked=bool(r[flag+1]&1),skipped=bool(r[flag+1]&2),
                             hidden=bool(r[flag+1]&4))
            if not name:
                attrs['name_missing']=True
                name=f'(Adsız servis #{pos})'
            if index==2:
                sid,onid,tsid,frequency,video={
                    'LT380H':(74,114,116,108,26),
                    'PN6500':(86,118,120,112,None),
                    'PT353':(72,98,100,92,26),
                }.get(variant,(70,86,88,96,24) if size==164 else (72,94,96,88,26))
                attrs.update(service_type=2 if nr&0x4000 else r[typ],
                             service_id=uint(r,sid,2),
                             original_network_id=uint(r,onid,2),
                             transport_stream_id=uint(r,tsid,2),
                             channel_or_transponder=r[9 if size==164 else 10])
                if video is not None:attrs['video_pid']=uint(r,video,2)
                freq=uint(r,frequency)
                if 30_000<=freq<=1_000_000:
                    attrs['frequency_mhz']=freq/1000
            if len(rows)>=50_000:
                raise ValueError('TLL kanal sayısı sınırı aşıldı.')
            rows.append(channel(name,'lg-binary-tll',f'{index}:{i}',
                                {'encoded_name':r[no:no+n], 'signal_source':src,
                                 'raw_program_number':nr,'flags':r[flag]},**attrs))
    return rows
