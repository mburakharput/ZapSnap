"""Read-only, cross-checked ChannelMap 30 backup; no database or device writes."""
from decimal import Decimal, InvalidOperation
import hashlib
import struct
from src.devices import philips_binary, philips_legacy_binary

FAMILY = 'Philips ChannelMap 30 binary backup'
ANCHOR = 'chanLst.bin'
CABLE = 'channellib/CableDb.bin'
TERR = 'channellib/TerrestrialDb.bin'
SAT = 's2channellib/SatelliteDb.bin'
CABLE_MAP = 'channellib/CableChannelMaps.db'
TERR_MAP = 'channellib/TerrestrialChannelMaps.db'
SAT_MAP = 's2channellib/SatelliteChannelMaps.db'
TV = 'tv.db'
LIST = 'list.db'
REQUIRED = (CABLE,TERR,SAT,CABLE_MAP,TERR_MAP,SAT_MAP,TV,LIST)
MAGIC = b'\x01\0\x1e\0'


def manifest(blob):
    if len(blob)<22 or len(blob)>65536 or not blob.startswith(MAGIC):
        raise ValueError('Philips ChannelMap 30 manifest sürümü doğrulanmadı.')
    offset=22+struct.unpack_from('<I',blob,18)[0]
    if not 22<offset<=len(blob):
        raise ValueError('Philips ChannelMap 30 manifest başlığı geçersiz.')
    checks={};folder='channellib'
    while offset<len(blob):
        if len(blob)-offset<4:raise ValueError('Eksik Philips manifesti.')
        length=struct.unpack_from('<I',blob,offset)[0];offset+=4
        if not 1<=length<=128 or offset+length>len(blob):raise ValueError('Philips manifest adı geçersiz.')
        name=blob[offset:offset+length].rstrip(b'\0').decode('ascii');offset+=length
        if name in ('/channellib/','/s2channellib/'):
            folder=name.strip('/');continue
        if not name or name in ('.','..') or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.' for c in name) or offset+2>len(blob):
            raise ValueError('Güvensiz Philips manifest adı.')
        key=name if name in (TV,LIST) else folder+'/'+name
        if key in checks:raise ValueError('Yinelenen Philips manifest kaydı.')
        checks[key]=struct.unpack_from('<H',blob,offset)[0];offset+=2
    return checks


def read_zip(members,anchor):
    prefix=anchor[:-len(ANCHOR)]
    return read_bundle({k:members[prefix+k] for k in (ANCHOR,*REQUIRED) if prefix+k in members})


def read_directory(path,blob):
    from src.devices.device_import import LIMIT
    root=path.parent;files={ANCHOR:blob};total=len(blob)
    for key in REQUIRED:
        p=root.joinpath(*key.split('/'))
        if any(part.is_symlink() for part in (p,*p.parents)) or not p.is_file():
            raise ValueError('Philips yedek dosyası eksik veya bağlantı içeriyor.')
        if any(p.with_name(p.name+suffix).exists() or p.with_name(p.name+suffix).is_symlink() for suffix in ('-wal','-shm')):
            raise ValueError('Philips WAL/SHM yan dosyası desteklenmiyor.')
        with p.open('rb') as stream:data=stream.read(LIMIT-total+1)
        total+=len(data)
        if total>LIMIT:raise ValueError('Philips yedek boyut sınırı aşıldı.')
        files[key]=data
    return read_bundle(files)


def map_rows(blob):
    from src.devices.device_import import memory_db,tables,plain,MAX_ROWS
    with memory_db(blob) as conn:
        names=tables(conn)
        if 'DigSrvTable' not in names:raise ValueError('Philips DigSrvTable eksik.')
        if 'AnalogTable' in names and conn.execute('SELECT 1 FROM AnalogTable LIMIT 1').fetchone():
            raise ValueError('Philips 30 analog kanal şeması doğrulanmadı.')
        try:
            rows=conn.execute('SELECT DbIndex,Frequency,OriginalNetworkId,Tsid,ServiceId,ChannelName,PresetNumber FROM DigSrvTable').fetchmany(MAX_ROWS+1)
        except Exception as exc:
            raise ValueError('Philips kanal haritası şeması geçersiz.') from exc
        if len(rows)>MAX_ROWS:raise ValueError('Philips kanal haritası boyut sınırı.')
        out={};ids=set()
        for index,freq,onid,tsid,sid,name,pos in rows:
            identity=(onid,tsid,sid)
            if any(type(v) is not int for v in (index,freq,onid,tsid,sid,pos)) or index<0 or index in ids or identity in out:
                raise ValueError('Philips kanal haritası kimlikleri belirsiz.')
            ids.add(index);out[identity]=(freq,pos,plain(name))
        return out


def read_bundle(files):
    from src.devices.device_import import _read_philips_android,memory_db,tables
    from src.devices.zapsnap_philips_readers import attach_android_favorites
    if any(k not in files for k in (ANCHOR,*REQUIRED)):
        raise ValueError('Philips ChannelMap 30 yedeği eksik.')
    checks=manifest(files[ANCHOR])
    # The real 30 export has a stale tv.db CRC; validate all active identifiers,
    # numbers and service types against the independent binary tables instead.
    crc_mismatch=False
    for key in (CABLE_MAP,TERR_MAP,SAT_MAP,TV,LIST):
        if key not in checks or not checks[key]:raise ValueError('Philips manifest CRC kaydı eksik.')
        if philips_legacy_binary.modbus(files[key])!=checks[key]:
            if key!=TV:raise ValueError('Philips eşlikçi dosya CRC uyuşmuyor.')
            crc_mismatch=True
    if files[TERR]!=struct.pack('<III',2000,0,0) or map_rows(files[TERR_MAP]) or map_rows(files[SAT_MAP]):
        raise ValueError('Philips 30 dolu karasal veya uydu eşlikçi tablo şeması doğrulanmadı.')
    rows=philips_binary.read_binary(files[CABLE],'CableDb.bin')+philips_binary.read_binary(files[SAT],'SatelliteDb.bin')
    tvrows=_read_philips_android(files[TV])
    tv={int(r['attrs']['source_record_id']):r for r in tvrows}
    if len(tv)!=len(tvrows) or len(tv)!=len(rows):
        raise ValueError('Philips ikili/Android kanal sayısı uyuşmuyor.')
    with memory_db(files[LIST]) as conn:
        attach_android_favorites(tvrows,conn,tables)
    # Favorite source and ranks must be valid, rather than trusting list.db
    # membership alone. Preserve the original device rank (zero-based).
    ranks=set();matched=set();name_diffs=0;binary_map={}
    for row in rows:
        a=row['attrs'];identifier=int(a['source_record_id'].rsplit(':',1)[1])
        if identifier in matched or identifier not in tv:
            raise ValueError('Philips ikili/Android kayıt eşleşmesi belirsiz.')
        matched.add(identifier);other=tv[identifier];b=other['attrs']
        source=a['source_list'];valid_types={'DVB-C':('TYPE_DVB_C',),'DVB-S':('TYPE_DVB_S','TYPE_DVB_S2')}[source]
        raw_type=b['source_raw']['service_type']
        if isinstance(raw_type,dict):raw_type=bytes.fromhex(raw_type['hex']).decode('utf-8')
        if (raw_type!={1:'SERVICE_TYPE_AUDIO_VIDEO',2:'SERVICE_TYPE_AUDIO',3:'SERVICE_TYPE_OTHER'}[a['service_type']]
                or b['source_list'] not in valid_types or any(a[k]!=b[k] for k in ('device_program_number','original_network_id','transport_stream_id','service_id'))
                or b['service_type']!=({1:1,2:2,3:None}[a['service_type']])):
            raise ValueError('Philips ikili/Android servis kimliği veya sırası uyuşmuyor.')
        # Do not reveal unreliable data-channel payloads as names.
        if a['service_type']!=3 and row['name']!=other['name']:name_diffs+=1
        a['android_record_id']=identifier
        a['android_name']=other['name']
        a['android_delivery_type']=b['source_list']
        if b['source_list']=='TYPE_DVB_S2':a['delivery_system']='DVB-S2'
        for fav in b['favorites']:
            lid=fav['source_list_id']
            if not (5<=lid<=8 if source=='DVB-C' else 9<=lid<=12):
                raise ValueError('Philips favori listesi yayın türü uyuşmuyor.')
            try:rank=Decimal(fav['position'])
            except (InvalidOperation,ValueError):raise ValueError('Philips favori sırası geçersiz.') from None
            if not rank.is_finite() or rank<0 or (lid,rank) in ranks:
                raise ValueError('Philips favori sırası belirsiz.')
            ranks.add((lid,rank))
        a['favorites']=b['favorites'];a['favorite_state']='known';row['favorite']=bool(b['favorites'])
        if source=='DVB-C':
            identity=tuple(a[k] for k in ('original_network_id','transport_stream_id','service_id'))
            if identity in binary_map:raise ValueError('Philips kablo servis kimliği belirsiz.')
            binary_map[identity]=row
    maps=map_rows(files[CABLE_MAP]);map_name_diffs=0
    for identity,row in binary_map.items():
        a=row['attrs'];entry=maps.get(identity)
        if entry is None or entry[:2]!=(round(a['frequency_mhz']*1000),a['device_program_number']):
            raise ValueError('Philips kablo haritası frekans/sıra uyuşmuyor.')
        if row['name']!=entry[2]:map_name_diffs+=1
    # Extra map-only entries are not active binary services; do not invent a row.
    extra=len(maps.keys()-binary_map.keys())
    bundle=hashlib.sha256()
    for key in (ANCHOR,*REQUIRED):
        bundle.update(key.encode('ascii')+b'\0'+hashlib.sha256(files[key]).digest())
    for row in rows:
        row['attrs'].update(source_bundle_sha256=bundle.hexdigest(),tv_manifest_crc_mismatch=crc_mismatch,
                            android_name_conflict_count=name_diffs,map_name_conflict_count=map_name_diffs,
                            map_only_record_count=extra)
    return rows
