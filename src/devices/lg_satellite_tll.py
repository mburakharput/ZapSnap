"""Read-only CRC-validated LG combined ACT and DVB-S TLL layouts.

Layout reference: pinned public ChanSort format descriptions and real samples
(commit 8f9bb206). No third-party implementation code or data is included.
"""
import struct
import zlib

FAMILY='LG binary TLL (ACT/DVB-S)'
# DVB-S bytes: transponder record, channel record, satellite record,
# channel capacity, linked-list alignment, LNB record, TP reference field.
LAYOUTS={687880:(40,68,44,7520,0,44,5),717960:(40,72,44,7520,0,44,6),
         629932:(44,76,44,6000,2,48,5),907336:(56,92,48,7520,0,52,6)}
# Verified firmware block length + DVB-S layout; firmware markers exclude
# the first four bytes (optional firmware checksum, not verified here).
PROFILES={(16024,687880):(188,'LM340/611',8,(b'UED\0',b'TUA\0')),
          (36864,717960):(192,'LM620',4,(b'\x01\0\0\0\x05\0\0\0',)),
          (17136,629932):(224,'LN5406',8,(b'UED\0',)),
          (39592,907336):(260,'LA691',4,(b'\0'*8,))}
# name / length / flags / service type / service id / network id / transport
# id / frequency / video PID. ACT record lengths are not interchangeable.
ACT={188:(30,70,134,138,72,102,104,96,26),
     192:(30,70,134,138,72,102,104,96,26),
     224:(44,84,162,166,86,130,132,120,36),
     260:(40,80,182,186,82,138,140,128,36)}


def u16(data,off):
    return struct.unpack_from('<H',data,off)[0]


def u32(data,off):
    return struct.unpack_from('<I',data,off)[0]


def split(blob):
    if blob[:4]!=b'ZZZZ':
        raise ValueError('LG TLL başlığı doğrulanamadı.')
    parts=[];offset=4
    while offset<len(blob) and len(parts)<5:
        if offset+4>len(blob):raise ValueError('LG TLL blok başlığı eksik.')
        size=u32(blob,offset);offset+=4
        if size>len(blob)-offset:raise ValueError('LG TLL blok boyutu geçersiz.')
        parts.append(blob[offset:offset+size]);offset+=size
    if offset!=len(blob) or len(parts)!=5 or len(parts[-1]) not in (1,8):
        raise ValueError('LG TLL blok düzeni doğrulanmadı.')
    return parts


def profile(blob):
    p=split(blob)
    item=PROFILES.get((len(p[1]),len(p[3])))
    if not item or p[3][4:12]!=b'DVBS-S2\0':
        raise ValueError('LG DVB-S firmware/blok şeması doğrulanmadı.')
    size,variant,offset,markers=item
    if not any(p[1][offset:offset+len(m)]==m for m in markers):
        raise ValueError('LG DVB-S firmware işareti geçersiz.')
    return p,size,variant


def matches(blob):
    try:
        profile(blob)
        return True
    except ValueError:
        return False


def name_attrs(raw,pos):
    from src.devices.device_import import dvb_name
    if not raw.startswith((b'\x15',b'\x11')):
        try:
            raw.decode('utf-8')
        except UnicodeError:
            raw=raw.replace(b'\x86',b'').replace(b'\x87',b'')
    name=dvb_name(raw).strip('\0 \t')
    return (name,False) if name else (f'(Adsız servis #{pos})',True)


def common(r,pos,flag,source,system):
    return dict(device_program_number=pos,source_list=source,delivery_system=system,
                favorites=[f'FAV{i+1}' for i in range(4) if r[flag]&(4<<i)],
                favorite_state='known',locked=bool(r[flag+1]&1),
                skipped=bool(r[flag+1]&2),hidden=bool(r[flag+1]&4))


def read_act(part,size,variant,digital):
    from src.devices.device_import import channel
    if len(part)<4:raise ValueError('LG ACT kanal sayısı eksik.')
    count=u32(part,0)
    if count>50000 or len(part)!=4+count*size:raise ValueError('LG ACT kayıt boyutu geçersiz.')
    no,nl,fl,typ,sid,onid,tsid,freq,video=ACT[size]
    rows=[]
    for i in range(count):
        r=part[4+i*size:4+(i+1)*size];nr=u16(r,12);pos=nr&0x3fff
        if not pos or r[fl]&0x42:continue
        if r[nl]>40:raise ValueError('LG ACT ad uzunluğu geçersiz.')
        src=r[8]
        if src not in (0,1,2,3):raise ValueError('LG ACT yayın kaynağı geçersiz.')
        delivery=('DVB-T' if src in (0,1) else 'DVB-C') if digital else ('analog-antenna' if src in (0,1) else 'analog-cable')
        raw=r[no:no+r[nl]];name,missing=name_attrs(raw,pos)
        attrs=common(r,pos,fl,f'{variant}:{delivery}',delivery)
        if missing:attrs['name_missing']=True
        if digital:
            attrs.update(service_type=2 if nr&0x4000 else r[typ],service_id=u16(r,sid),
                         original_network_id=u16(r,onid),transport_stream_id=u16(r,tsid),video_pid=u16(r,video))
            f=u32(r,freq)
            if 30_000<=f<=1_000_000:attrs['frequency_mhz']=f/1000
        rows.append(channel(name,'lg-binary-tll-sat',f'act:{int(digital)}:{i}',{'encoded_name':raw,'signal_source':src},**attrs))
    return rows


def read_sat(block,variant):
    from src.devices.device_import import channel
    if len(block) not in LAYOUTS or block[4:12]!=b'DVBS-S2\0':
        raise ValueError('LG DVB-S blok imzası doğrulanmadı.')
    tl,cl,sl,capacity,extra,lnb,ref=LAYOUTS[len(block)]
    tp_header=14+300+2400*6+2
    lengths=(12,16+64+64*sl,tp_header-4+2400*tl,12+capacity//8+capacity*8+extra+capacity*cl,8+40*lnb)
    offsets=[];offset=0
    for length in lengths:
        offsets.append(offset)
        if offset+4+length>len(block) or u32(block,offset)!=(zlib.crc32(block[offset+4:offset+4+length])^0xffffffff):
            raise ValueError('LG DVB-S alt blok CRC-32 uyuşmuyor.')
        offset+=4+length
    if offset!=len(block):raise ValueError('LG DVB-S alt blok boyutu geçersiz.')
    satstart=offsets[1]+84;tpstart=offsets[2]+tp_header
    h=offsets[3];count=u16(block,h+14);idx=u16(block,h+8)
    if count>capacity:raise ValueError('LG DVB-S kanal sayısı geçersiz.')
    bitmap=block[h+16:h+16+capacity//8]
    allocated={i for i in range(capacity) if bitmap[i//8]&(1<<(i%8))}
    if len(allocated)!=count:raise ValueError('LG DVB-S tahsis bitmap sayısı geçersiz.')
    chain=h+16+capacity//8;records=chain+capacity*8+extra
    visited=set();rows=[];last=None
    for _ in range(count):
        if idx not in allocated or idx in visited:raise ValueError('LG DVB-S kanal zinciri geçersiz/döngülü.')
        visited.add(idx);last=idx
        r=block[records+idx*cl:records+(idx+1)*cl]
        i=idx;idx=u16(block,chain+idx*8+2);nr=u16(r,8);pos=nr&0x3fff
        if u16(r,0)==65535 or not pos or r[14]&0x42:continue
        tpindex=u16(r,ref)
        if tpindex>=2400 or tpindex!=u16(r,12):raise ValueError('LG DVB-S transponder referansı geçersiz.')
        tp=block[tpstart+tpindex*tl:tpstart+(tpindex+1)*tl]
        satcode=tp[36 if tl==40 else 40]
        if satcode>=128:raise ValueError('LG DVB-S uydu referansı geçersiz.')
        si=satcode//2
        sat=block[satstart+si*sl:satstart+(si+1)*sl]
        name_sat=sat[:32].split(b'\0',1)[0].decode('ascii',errors='strict').strip()
        degree,orient=sat[32],sat[33]
        if not name_sat or degree>180 or orient not in (*range(10),*range(16,26)):
            raise ValueError('LG DVB-S uydu verisi geçersiz.')
        freq=u16(tp,12);raw_rate=u16(tp,25 if tl==40 else 29)
        if not 1000<=freq<=30000:raise ValueError('LG DVB-S frekans alanı geçersiz.')
        # The verified LN layout stores half-rate units differently: actual
        # 22000/27500/29700 are stored as 44000/55000/59400.
        rate=raw_rate/2 if tl==44 else raw_rate
        if r[19]>40:raise ValueError('LG DVB-S kanal adı uzunluğu geçersiz.')
        raw=r[20:20+r[19]];name,missing=name_attrs(raw,pos)
        attrs=common(r,pos,14,f'{variant}:DVB-S','DVB-S')
        attrs.update(satellite=name_sat,orbital_position=f'{degree}.{orient&15}'+('E' if orient>=16 else 'W'),
                     frequency_mhz=freq,service_id=u16(r,16),service_type=2 if nr&0x4000 else r[18],
                     original_network_id=u16(tp,18 if tl==40 else 22),transport_stream_id=u16(tp,20 if tl==40 else 24),
                     video_pid=u16(r,72 if cl==92 else 60),audio_pid=u16(r,74 if cl==92 else 62),
                     encryption='scrambled' if r[14]&0x80 else 'FTA')
        if rate:attrs['symbol_rate']=rate
        if missing:attrs['name_missing']=True
        rows.append(channel(name,'lg-binary-tll-sat',f'sat:{i}',{'encoded_name':raw,'transponder_index':tpindex,'raw_symbol_rate':raw_rate},**attrs))
    if count and (idx!=65535 or last!=u16(block,h+10) or last!=u16(block,h+12)):
        raise ValueError('LG DVB-S kanal zinciri sonu uyuşmuyor.')
    if visited!=allocated:raise ValueError('LG DVB-S kanal zinciri/bitmap uyuşmuyor.')
    return rows


def read_tll(blob):
    p,size,variant=profile(blob)
    rows=read_act(p[0],size,variant,False)+read_act(p[2],size,variant,True)+read_sat(p[3],variant)
    if len(rows)>50000:raise ValueError('LG TLL kanal sayısı sınırı aşıldı.')
    return rows
